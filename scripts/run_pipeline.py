"""End-to-end ETL pipeline: read → deduplicate → validate → normalise → store → aggregate.

Improvements over the previous version (driven by dataset analysis):
  - Explicit deduplication step on event_id (dataset has 0 dupes today,
    but the pipeline should be safe for incremental runs).
  - Rejection log written to ``logs/rejected_rows.csv`` with per-field
    reasons — actionable for data-quality triage.
  - Normalisation failures are captured alongside validation rejections.
  - Per-step counters printed at the end for auditability.
  - ``total_tokens`` is recomputed — the raw column is untrusted.
  - ``role`` is loaded only from ``users.json``, never from events.

Usage:
    python scripts/run_pipeline.py          # incremental
    python scripts/run_pipeline.py --fresh  # drop + recreate
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import DATA_DIR, LOG_DIR, LOG_FORMAT, LOG_LEVEL
from src.ingestion.reader import read_all_telemetry, read_users
from src.ingestion.validator import validate_batch
from src.ingestion.normalizer import normalize_batch
from src.storage.database import get_connection, close
from src.storage.schema import create_tables, drop_tables


# ── Logging setup ─────────────────────────────────────────────────────────


def _setup_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL),
        format=LOG_FORMAT,
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOG_DIR / "pipeline.log"),
        ],
    )


# ── Deduplication ─────────────────────────────────────────────────────────


def _deduplicate(
    records: List[Tuple[str, Dict[str, Any]]],
) -> Tuple[List[Tuple[str, Dict[str, Any]]], int]:
    """Remove records with duplicate ``event_id`` (keep first seen).

    Returns ``(unique_records, n_duplicates_dropped)``.
    """
    seen: set = set()
    unique: List[Tuple[str, Dict[str, Any]]] = []
    for source, rec in records:
        eid = rec.get("event_id")
        if eid in seen:
            continue
        seen.add(eid)
        unique.append((source, rec))
    n_dropped = len(records) - len(unique)
    if n_dropped:
        logging.getLogger(__name__).warning(
            "Dedup: dropped %d duplicate event_ids", n_dropped
        )
    return unique, n_dropped


# ── Rejection log ─────────────────────────────────────────────────────────


def _write_rejection_log(
    invalid: List[Tuple[str, Dict[str, Any], List[str]]],
    path: Path,
) -> None:
    """Write a CSV log of rejected rows with actionable reasons."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow([
            "event_id", "source_file", "rejection_reasons", "raw_snippet",
        ])
        for source, raw, reasons in invalid:
            writer.writerow([
                raw.get("event_id", "<missing>"),
                source,
                " | ".join(reasons),
                json.dumps(raw, default=str)[:500],
            ])
    logging.getLogger(__name__).info(
        "Rejection log: %d rows -> %s", len(invalid), path
    )


# ── Batch inserts via DataFrames ──────────────────────────────────────────


def _insert_raw_events(
    conn: Any,
    valid: List[Tuple[str, Dict[str, Any], Dict[str, Any]]],
    invalid: List[Tuple[str, Dict[str, Any], List[str]]],
) -> None:
    now = datetime.now(tz=timezone.utc)
    rows: List[Dict[str, Any]] = []
    for source, raw, _coerced in valid:
        rows.append({
            "event_id": raw.get("event_id", f"unknown_{id(raw)}"),
            "raw_data": json.dumps(raw, default=str),
            "source_file": source,
            "ingested_at": now,
            "is_valid": True,
            "validation_errors": None,
        })
    for source, raw, reasons in invalid:
        rows.append({
            "event_id": raw.get("event_id", f"invalid_{id(raw)}"),
            "raw_data": json.dumps(raw, default=str),
            "source_file": source,
            "ingested_at": now,
            "is_valid": False,
            "validation_errors": " | ".join(reasons),
        })
    if rows:
        df = pd.DataFrame(rows)
        conn.execute("INSERT OR REPLACE INTO raw_events SELECT * FROM df")


def _insert_cleaned_events(
    conn: Any,
    normalised: List[Tuple[str, Dict[str, Any], Dict[str, Any]]],
) -> None:
    rows = []
    for _src, _raw, clean in normalised:
        rows.append({
            **{k: v for k, v in clean.items() if k != "metadata"},
            "metadata": json.dumps(clean["metadata"]) if clean["metadata"] else None,
        })
    if rows:
        df = pd.DataFrame(rows)
        conn.execute("INSERT OR REPLACE INTO cleaned_events SELECT * FROM df")


# ── Derived tables (pure SQL) ────────────────────────────────────────────


def _compute_sessions(conn: Any) -> int:
    conn.execute("DELETE FROM sessions")
    conn.execute("""
        INSERT INTO sessions
        SELECT
            session_id,
            FIRST(user_id)                                           AS user_id,
            MIN(timestamp)                                           AS start_time,
            MAX(timestamp)                                           AS end_time,
            ROUND(EXTRACT(EPOCH FROM MAX(timestamp) - MIN(timestamp))
                  / 60.0, 2)                                         AS duration_minutes,
            COUNT(*)                                                 AS event_count,
            SUM(total_tokens)::BIGINT                                AS total_tokens,
            MODE(project_type)                                       AS primary_project_type
        FROM cleaned_events
        GROUP BY session_id
    """)
    return conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]


def _compute_users(conn: Any, role_map: Dict[str, str]) -> int:
    conn.execute("DELETE FROM users")
    conn.execute("""
        INSERT INTO users
        SELECT
            user_id,
            'unknown'           AS role,
            MIN(timestamp)      AS first_seen,
            MAX(timestamp)      AS last_seen,
            COUNT(DISTINCT session_id)::INTEGER AS total_sessions,
            COUNT(*)::INTEGER                   AS total_events,
            SUM(total_tokens)::BIGINT           AS total_tokens
        FROM cleaned_events
        GROUP BY user_id
    """)
    for uid, role in role_map.items():
        conn.execute(
            "UPDATE users SET role = ? WHERE user_id = ?", [role, uid]
        )
    return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def _compute_daily_aggregates(conn: Any) -> int:
    conn.execute("DELETE FROM daily_aggregates")
    conn.execute("""
        INSERT INTO daily_aggregates
        SELECT
            ce.timestamp::DATE                     AS date,
            COALESCE(u.role, 'unknown')            AS user_role,
            ce.project_type,
            ce.event_type,
            COUNT(*)::INTEGER                      AS event_count,
            SUM(ce.total_tokens)::BIGINT           AS total_tokens,
            COUNT(DISTINCT ce.user_id)::INTEGER    AS unique_users,
            COUNT(DISTINCT ce.session_id)::INTEGER AS unique_sessions
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        GROUP BY date, user_role, ce.project_type, ce.event_type
    """)
    return conn.execute("SELECT COUNT(*) FROM daily_aggregates").fetchone()[0]


# ── Main ──────────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(description="Claude Code ETL pipeline")
    parser.add_argument(
        "--fresh", action="store_true",
        help="Drop and recreate all tables before loading",
    )
    args = parser.parse_args()

    _setup_logging()
    log = logging.getLogger(__name__)
    log.info("=" * 60)
    log.info("Pipeline starting")
    log.info("=" * 60)

    conn = get_connection()
    if args.fresh:
        log.info("--fresh: dropping existing tables")
        drop_tables(conn)
    create_tables(conn)

    # ── Step 1: Read ──────────────────────────────────────────────────
    log.info("Step 1/6  Read raw telemetry from %s", DATA_DIR)
    raw_records = read_all_telemetry(DATA_DIR)
    if not raw_records:
        log.error("No data found — run generate_sample_data.py first")
        sys.exit(1)
    n_read = len(raw_records)

    # ── Step 2: Deduplicate ───────────────────────────────────────────
    log.info("Step 2/6  Deduplicate by event_id")
    raw_records, n_dupes = _deduplicate(raw_records)
    n_after_dedup = len(raw_records)

    # ── Step 3: Validate ──────────────────────────────────────────────
    log.info("Step 3/6  Validate records")
    valid, invalid = validate_batch(raw_records)

    # ── Step 4: Normalise ─────────────────────────────────────────────
    log.info("Step 4/6  Normalise valid records")
    normalised, norm_failed = normalize_batch(valid)
    invalid.extend(norm_failed)

    # ── Step 5: Store ─────────────────────────────────────────────────
    log.info("Step 5/6  Store in DuckDB")
    _insert_raw_events(conn, valid, invalid)
    _insert_cleaned_events(conn, normalised)

    # Write rejection log
    rejection_path = LOG_DIR / "rejected_rows.csv"
    _write_rejection_log(invalid, rejection_path)

    # ── Step 6: Derived tables ────────────────────────────────────────
    log.info("Step 6/6  Compute derived tables")
    role_map = read_users(DATA_DIR)
    n_sess = _compute_sessions(conn)
    n_users = _compute_users(conn, role_map)
    n_agg = _compute_daily_aggregates(conn)

    # ── Summary ───────────────────────────────────────────────────────
    log.info("=" * 60)
    log.info("Pipeline complete")
    log.info("=" * 60)
    log.info("  %-25s %6d", "records read", n_read)
    log.info("  %-25s %6d", "duplicates dropped", n_dupes)
    log.info("  %-25s %6d", "after dedup", n_after_dedup)
    log.info("  %-25s %6d", "passed validation", len(valid))
    log.info("  %-25s %6d", "rejected (invalid)", len(invalid))
    log.info("  %-25s %6d", "normalised", len(normalised))
    log.info("  %-25s %6d", "norm failures", len(norm_failed))
    log.info("  %-25s", "--- DuckDB tables ---")
    log.info("  %-25s %6d rows", "raw_events", n_read - n_dupes)
    log.info("  %-25s %6d rows", "cleaned_events", len(normalised))
    log.info("  %-25s %6d rows", "sessions", n_sess)
    log.info("  %-25s %6d rows", "users", n_users)
    log.info("  %-25s %6d rows", "daily_aggregates", n_agg)
    log.info("  %-25s %s", "rejection log", rejection_path)

    close()


if __name__ == "__main__":
    main()
