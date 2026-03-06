"""Shared helpers for the analytics layer.

Two building blocks used by every analytics module:

``_where``
    Dynamically builds a SQL WHERE clause from the optional filter
    parameters that the dashboard sidebar produces.  This keeps filter
    logic in one place instead of duplicating it in every query.

``_q``
    Thin wrapper around DuckDB's execute+fetchdf that returns a pandas
    DataFrame.  Every analytics function goes through this so we have
    a single point to add logging, caching, or profiling later.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, List, Optional, Tuple

import pandas as pd

from src.storage.database import get_connection


def _where(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
    *,
    ts_col: str = "ce.timestamp",
    role_col: str = "u.role",
    pt_col: str = "ce.project_type",
    et_col: str = "ce.event_type",
) -> Tuple[str, List[Any]]:
    """Build a ``WHERE`` clause + bind-parameter list from optional filters.

    Parameters
    ----------
    date_from, date_to : date, optional
        Inclusive date boundaries applied to *ts_col*.
    roles, project_types, event_types : list[str], optional
        Multi-select values (``IN (...)``).  ``None`` or empty = no filter.
    ts_col, role_col, pt_col, et_col : str
        Column references — overridable for queries that join sessions
        instead of cleaned_events.

    Returns
    -------
    (sql_fragment, params)
        ``sql_fragment`` is either an empty string (no filters) or
        ``" WHERE cond1 AND cond2 ..."``.  ``params`` is the flat list
        of bind values matching the ``?`` placeholders.
    """
    clauses: List[str] = []
    params: List[Any] = []

    if date_from:
        clauses.append(f"{ts_col} >= ?")
        params.append(datetime.combine(date_from, datetime.min.time()))
    if date_to:
        clauses.append(f"{ts_col} <= ?")
        params.append(datetime.combine(date_to, datetime.max.time()))
    if roles:
        clauses.append(f"{role_col} IN ({','.join('?' for _ in roles)})")
        params.extend(roles)
    if project_types:
        clauses.append(f"{pt_col} IN ({','.join('?' for _ in project_types)})")
        params.extend(project_types)
    if event_types:
        clauses.append(f"{et_col} IN ({','.join('?' for _ in event_types)})")
        params.extend(event_types)

    sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return sql, params


def _q(sql: str, params: Optional[List[Any]] = None) -> pd.DataFrame:
    """Execute *sql* against the singleton DuckDB connection and return a DataFrame."""
    return get_connection().execute(sql, params or []).fetchdf()
