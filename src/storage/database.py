"""DuckDB connection management.

Provides a singleton connection, a close helper, and a transaction
context manager.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Optional

import duckdb

from config.settings import DB_PATH

logger = logging.getLogger(__name__)

_CONNECTION: Optional[duckdb.DuckDBPyConnection] = None


def get_connection(db_path: Optional[Path] = None) -> duckdb.DuckDBPyConnection:
    """Return a singleton DuckDB connection (creates the DB file if needed)."""
    global _CONNECTION
    if _CONNECTION is not None:
        return _CONNECTION
    path = db_path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Opening DuckDB: %s", path)
    _CONNECTION = duckdb.connect(str(path))
    return _CONNECTION


def close() -> None:
    """Close the singleton connection."""
    global _CONNECTION
    if _CONNECTION is not None:
        _CONNECTION.close()
        _CONNECTION = None
        logger.info("DuckDB connection closed")


@contextmanager
def transaction() -> Generator[duckdb.DuckDBPyConnection, None, None]:
    """Wrap work in a DuckDB transaction with automatic rollback on error."""
    conn = get_connection()
    conn.begin()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
