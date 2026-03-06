"""DDL for the five analytics tables and their indexes.

Changes from the previous version, informed by dataset analysis:
  - ``cleaned_events`` now has NOT NULL on every field that passed
    validation (event_id, timestamp, event_type, user_id, session_id).
  - ``cleaned_events.total_tokens`` is documented as "recomputed" —
    never trust the raw value.
"""

from __future__ import annotations

import logging
from typing import Optional

import duckdb

from src.storage.database import get_connection

logger = logging.getLogger(__name__)

_TABLES = [
    # ── raw_events — audit table: every ingested record ──────────────
    """
    CREATE TABLE IF NOT EXISTS raw_events (
        event_id          VARCHAR  PRIMARY KEY,
        raw_data          JSON,
        source_file       VARCHAR  NOT NULL,
        ingested_at       TIMESTAMP NOT NULL DEFAULT current_timestamp,
        is_valid          BOOLEAN  NOT NULL,
        validation_errors VARCHAR
    )
    """,
    # ── cleaned_events — analytics-ready fact table ──────────────────
    """
    CREATE TABLE IF NOT EXISTS cleaned_events (
        event_id      VARCHAR    PRIMARY KEY,
        timestamp     TIMESTAMP  NOT NULL,
        event_type    VARCHAR    NOT NULL,
        user_id       VARCHAR    NOT NULL,
        session_id    VARCHAR    NOT NULL,
        project_type  VARCHAR    NOT NULL DEFAULT '',
        model         VARCHAR    NOT NULL DEFAULT '',
        input_tokens  INTEGER    NOT NULL DEFAULT 0,
        output_tokens INTEGER    NOT NULL DEFAULT 0,
        total_tokens  INTEGER    NOT NULL DEFAULT 0,
        duration_ms   DOUBLE     NOT NULL DEFAULT 0,
        language      VARCHAR    NOT NULL DEFAULT '',
        is_error      BOOLEAN    NOT NULL DEFAULT false,
        metadata      JSON
    )
    """,
    # ── sessions — derived dimension ─────────────────────────────────
    """
    CREATE TABLE IF NOT EXISTS sessions (
        session_id           VARCHAR  PRIMARY KEY,
        user_id              VARCHAR  NOT NULL,
        start_time           TIMESTAMP NOT NULL,
        end_time             TIMESTAMP NOT NULL,
        duration_minutes     DOUBLE   NOT NULL,
        event_count          INTEGER  NOT NULL,
        total_tokens         BIGINT   NOT NULL,
        primary_project_type VARCHAR  NOT NULL DEFAULT ''
    )
    """,
    # ── users — dimension (role from users.json) ─────────────────────
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id        VARCHAR  PRIMARY KEY,
        role           VARCHAR  NOT NULL DEFAULT 'unknown',
        first_seen     TIMESTAMP NOT NULL,
        last_seen      TIMESTAMP NOT NULL,
        total_sessions INTEGER  NOT NULL,
        total_events   INTEGER  NOT NULL,
        total_tokens   BIGINT   NOT NULL
    )
    """,
    # ── daily_aggregates — pre-computed rollups ──────────────────────
    """
    CREATE TABLE IF NOT EXISTS daily_aggregates (
        date            DATE     NOT NULL,
        user_role       VARCHAR  NOT NULL,
        project_type    VARCHAR  NOT NULL,
        event_type      VARCHAR  NOT NULL,
        event_count     INTEGER  NOT NULL,
        total_tokens    BIGINT   NOT NULL,
        unique_users    INTEGER  NOT NULL,
        unique_sessions INTEGER  NOT NULL,
        PRIMARY KEY (date, user_role, project_type, event_type)
    )
    """,
]

_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_ce_ts      ON cleaned_events(timestamp)",
    "CREATE INDEX IF NOT EXISTS idx_ce_user     ON cleaned_events(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_ce_etype    ON cleaned_events(event_type)",
    "CREATE INDEX IF NOT EXISTS idx_ce_ptype    ON cleaned_events(project_type)",
    "CREATE INDEX IF NOT EXISTS idx_ce_session  ON cleaned_events(session_id)",
    "CREATE INDEX IF NOT EXISTS idx_da_date     ON daily_aggregates(date)",
]


def create_tables(conn: Optional[duckdb.DuckDBPyConnection] = None) -> None:
    """Create all tables and indexes (idempotent)."""
    c = conn or get_connection()
    for ddl in _TABLES:
        c.execute(ddl)
    for idx in _INDEXES:
        c.execute(idx)
    logger.info("Schema ready (5 tables, %d indexes)", len(_INDEXES))


def drop_tables(conn: Optional[duckdb.DuckDBPyConnection] = None) -> None:
    """Drop all tables in reverse dependency order."""
    c = conn or get_connection()
    for t in ("daily_aggregates", "sessions", "users",
              "cleaned_events", "raw_events"):
        c.execute(f"DROP TABLE IF EXISTS {t}")
    logger.info("All tables dropped")
