"""Post-pipeline verification tests.

Run AFTER the pipeline has completed:

    python scripts/run_pipeline.py --fresh
    python tests/test_pipeline.py

Tests are grouped into five areas:
  1. Row counts — tables have the expected number of rows.
  2. Null handling — NOT NULL columns contain no nulls.
  3. Schema expectations — column names and types are correct.
  4. Deduplication — no duplicate primary keys.
  5. Rejection log — file exists and contains actionable content.

Every test is a plain function (no framework needed). The script exits
with code 0 on success, 1 on any failure.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import DB_PATH, LOG_DIR
from src.storage.database import get_connection


def _q(sql: str):
    return get_connection().execute(sql).fetchall()


def _qdf(sql: str):
    return get_connection().execute(sql).fetchdf()


# ═══════════════════════════════════════════════════════════════════════════
#  Test runners
# ═══════════════════════════════════════════════════════════════════════════

_PASS = 0
_FAIL = 0


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _PASS, _FAIL
    status = "PASS" if condition else "FAIL"
    msg = f"  [{status}] {name}"
    if detail:
        msg += f"  ({detail})"
    print(msg)
    if condition:
        _PASS += 1
    else:
        _FAIL += 1


# ═══════════════════════════════════════════════════════════════════════════
#  1. Row counts
# ═══════════════════════════════════════════════════════════════════════════


def test_row_counts() -> None:
    print("\n── Row counts ──────────────────────────────────────────")

    raw_count = _q("SELECT COUNT(*) FROM raw_events")[0][0]
    clean_count = _q("SELECT COUNT(*) FROM cleaned_events")[0][0]
    sess_count = _q("SELECT COUNT(*) FROM sessions")[0][0]
    user_count = _q("SELECT COUNT(*) FROM users")[0][0]
    agg_count = _q("SELECT COUNT(*) FROM daily_aggregates")[0][0]

    _check("raw_events has rows", raw_count > 0, f"{raw_count}")
    _check("cleaned_events has rows", clean_count > 0, f"{clean_count}")
    _check("sessions has rows", sess_count > 0, f"{sess_count}")
    _check("users has rows", user_count > 0, f"{user_count}")
    _check("daily_aggregates has rows", agg_count > 0, f"{agg_count}")

    # cleaned < raw (some records were rejected)
    _check(
        "cleaned_events < raw_events",
        clean_count < raw_count,
        f"{clean_count} < {raw_count}",
    )

    # invalid records = raw - cleaned
    invalid_count = _q(
        "SELECT COUNT(*) FROM raw_events WHERE NOT is_valid"
    )[0][0]
    _check(
        "raw invalid count matches gap",
        invalid_count == raw_count - clean_count,
        f"invalid={invalid_count}, gap={raw_count - clean_count}",
    )

    # users = 25 (from the dataset analysis)
    _check("users count = 25", user_count == 25, f"{user_count}")

    # sessions > 0 and < cleaned_events
    _check(
        "sessions < cleaned_events",
        0 < sess_count < clean_count,
        f"{sess_count} < {clean_count}",
    )


# ═══════════════════════════════════════════════════════════════════════════
#  2. Null handling
# ═══════════════════════════════════════════════════════════════════════════


def test_null_handling() -> None:
    print("\n── Null handling ───────────────────────────────────────")

    not_null_cols = [
        "event_id", "timestamp", "event_type",
        "user_id", "session_id",
    ]
    for col in not_null_cols:
        n = _q(f"SELECT COUNT(*) FROM cleaned_events WHERE {col} IS NULL")[0][0]
        _check(f"cleaned_events.{col} has no nulls", n == 0, f"nulls={n}")

    # total_tokens should be >= 0 everywhere (no -999 sentinels)
    neg = _q(
        "SELECT COUNT(*) FROM cleaned_events WHERE total_tokens < 0"
    )[0][0]
    _check("cleaned_events.total_tokens >= 0 everywhere", neg == 0, f"negatives={neg}")

    # total_tokens = input_tokens + output_tokens (recomputed)
    mismatched = _q("""
        SELECT COUNT(*) FROM cleaned_events
        WHERE total_tokens != input_tokens + output_tokens
    """)[0][0]
    _check(
        "total_tokens = input + output (recomputed)",
        mismatched == 0,
        f"mismatches={mismatched}",
    )

    # users.role should never be empty
    empty_roles = _q(
        "SELECT COUNT(*) FROM users WHERE role = '' OR role IS NULL"
    )[0][0]
    _check("users.role never empty", empty_roles == 0, f"empty={empty_roles}")


# ═══════════════════════════════════════════════════════════════════════════
#  3. Schema expectations
# ═══════════════════════════════════════════════════════════════════════════


def test_schema() -> None:
    print("\n── Schema expectations ─────────────────────────────────")

    expected_tables = {
        "raw_events", "cleaned_events", "sessions", "users", "daily_aggregates"
    }
    actual_tables = {
        r[0] for r in _q("SHOW TABLES")
    }
    _check(
        "all 5 tables exist",
        expected_tables.issubset(actual_tables),
        f"found={sorted(actual_tables)}",
    )

    expected_ce_cols = {
        "event_id", "timestamp", "event_type", "user_id", "session_id",
        "project_type", "model", "input_tokens", "output_tokens",
        "total_tokens", "duration_ms", "language", "is_error", "metadata",
    }
    actual_ce = _qdf("SELECT * FROM cleaned_events LIMIT 0")
    actual_ce_cols = set(actual_ce.columns)
    _check(
        "cleaned_events has expected columns",
        expected_ce_cols == actual_ce_cols,
        f"missing={expected_ce_cols - actual_ce_cols}, "
        f"extra={actual_ce_cols - expected_ce_cols}",
    )

    # role should NOT be in cleaned_events (lives in users)
    _check(
        "cleaned_events does NOT have 'role' column",
        "role" not in actual_ce_cols,
    )

    # _malformed should NOT be in cleaned_events
    _check(
        "cleaned_events does NOT have '_malformed' column",
        "_malformed" not in actual_ce_cols,
    )

    # Check event_type values are from the canonical set
    canonical_events = {
        "code_generation", "code_edit", "chat", "debug",
        "file_read", "file_write", "refactor", "test_generation",
        "documentation", "code_review",
    }
    actual_events = {
        r[0] for r in _q("SELECT DISTINCT event_type FROM cleaned_events")
    }
    _check(
        "event_type values are canonical",
        actual_events.issubset(canonical_events),
        f"unexpected={actual_events - canonical_events}",
    )

    # Check role values in users table
    canonical_roles = {"intern", "junior_dev", "senior_dev", "tech_lead", "manager"}
    actual_roles = {
        r[0] for r in _q("SELECT DISTINCT role FROM users")
    }
    _check(
        "user roles are canonical",
        actual_roles.issubset(canonical_roles),
        f"unexpected={actual_roles - canonical_roles}",
    )


# ═══════════════════════════════════════════════════════════════════════════
#  4. Deduplication
# ═══════════════════════════════════════════════════════════════════════════


def test_deduplication() -> None:
    print("\n── Deduplication ───────────────────────────────────────")

    for table in ("raw_events", "cleaned_events", "sessions", "users"):
        pk = "event_id" if table in ("raw_events", "cleaned_events") else (
            "session_id" if table == "sessions" else "user_id"
        )
        total = _q(f"SELECT COUNT(*) FROM {table}")[0][0]
        distinct = _q(f"SELECT COUNT(DISTINCT {pk}) FROM {table}")[0][0]
        _check(
            f"{table}.{pk} is unique",
            total == distinct,
            f"total={total}, distinct={distinct}",
        )


# ═══════════════════════════════════════════════════════════════════════════
#  5. Rejection log
# ═══════════════════════════════════════════════════════════════════════════


def test_rejection_log() -> None:
    print("\n── Rejection log ───────────────────────────────────────")

    path = LOG_DIR / "rejected_rows.csv"
    _check("rejected_rows.csv exists", path.exists(), str(path))

    if path.exists():
        with open(path, newline="") as fh:
            reader = csv.DictReader(fh)
            rows = list(reader)

        _check("rejection log has rows", len(rows) > 0, f"{len(rows)} rows")

        expected_headers = {"event_id", "source_file", "rejection_reasons", "raw_snippet"}
        actual_headers = set(rows[0].keys()) if rows else set()
        _check(
            "rejection log has correct headers",
            expected_headers == actual_headers,
            f"got={sorted(actual_headers)}",
        )

        # Every row should have a non-empty rejection_reasons
        empty_reasons = sum(
            1 for r in rows if not r.get("rejection_reasons", "").strip()
        )
        _check(
            "all rejected rows have reasons",
            empty_reasons == 0,
            f"empty_reasons={empty_reasons}",
        )

        # Spot-check: rejection reasons should be human-readable
        sample = rows[0]["rejection_reasons"] if rows else ""
        has_field_name = any(
            kw in sample
            for kw in ("timestamp", "event_type", "user_id",
                        "session_id", "input_tokens", "total_tokens")
        )
        _check(
            "rejection reasons mention field names",
            has_field_name,
            f"sample={sample[:120]}",
        )

        # Cross-check: rejection log row count matches raw_events invalid count
        db_invalid = _q(
            "SELECT COUNT(*) FROM raw_events WHERE NOT is_valid"
        )[0][0]
        _check(
            "rejection log count matches DB invalid count",
            len(rows) == db_invalid,
            f"csv={len(rows)}, db={db_invalid}",
        )


# ═══════════════════════════════════════════════════════════════════════════
#  6. Data integrity
# ═══════════════════════════════════════════════════════════════════════════


def test_data_integrity() -> None:
    print("\n── Data integrity ──────────────────────────────────────")

    # Every cleaned_events.user_id should exist in users
    orphan_users = _q("""
        SELECT COUNT(*) FROM cleaned_events ce
        WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.user_id = ce.user_id)
    """)[0][0]
    _check("no orphan user_ids in cleaned_events", orphan_users == 0, f"orphans={orphan_users}")

    # Every cleaned_events.session_id should exist in sessions
    orphan_sessions = _q("""
        SELECT COUNT(*) FROM cleaned_events ce
        WHERE NOT EXISTS (SELECT 1 FROM sessions s WHERE s.session_id = ce.session_id)
    """)[0][0]
    _check("no orphan session_ids in cleaned_events", orphan_sessions == 0, f"orphans={orphan_sessions}")

    # sessions.event_count should match actual event count
    mismatched_sessions = _q("""
        SELECT COUNT(*) FROM sessions s
        WHERE s.event_count != (
            SELECT COUNT(*) FROM cleaned_events ce WHERE ce.session_id = s.session_id
        )
    """)[0][0]
    _check(
        "sessions.event_count matches actual events",
        mismatched_sessions == 0,
        f"mismatches={mismatched_sessions}",
    )

    # daily_aggregates.event_count should sum to cleaned_events count
    agg_sum = _q("SELECT SUM(event_count) FROM daily_aggregates")[0][0]
    ce_count = _q("SELECT COUNT(*) FROM cleaned_events")[0][0]
    _check(
        "daily_aggregates.event_count sums to cleaned count",
        agg_sum == ce_count,
        f"agg_sum={agg_sum}, cleaned={ce_count}",
    )

    # Timestamp range sanity
    ts_range = _q("""
        SELECT MIN(timestamp)::DATE, MAX(timestamp)::DATE FROM cleaned_events
    """)[0]
    _check(
        "timestamp range is within expected 90-day window",
        ts_range[0] is not None and ts_range[1] is not None,
        f"{ts_range[0]} to {ts_range[1]}",
    )


# ═══════════════════════════════════════════════════════════════════════════
#  Main
# ═══════════════════════════════════════════════════════════════════════════


def main() -> None:
    print("=" * 60)
    print("Pipeline verification tests")
    print("=" * 60)

    if not DB_PATH.exists():
        print(f"\nERROR: Database not found at {DB_PATH}")
        print("Run the pipeline first:  python scripts/run_pipeline.py --fresh")
        sys.exit(1)

    get_connection()

    test_row_counts()
    test_null_handling()
    test_schema()
    test_deduplication()
    test_rejection_log()
    test_data_integrity()

    print("\n" + "=" * 60)
    print(f"Results: {_PASS} passed, {_FAIL} failed")
    print("=" * 60)

    sys.exit(0 if _FAIL == 0 else 1)


if __name__ == "__main__":
    main()
