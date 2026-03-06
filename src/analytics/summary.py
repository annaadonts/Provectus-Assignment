"""Summary and data-quality metrics.

These metrics provide **roll-up views** for executive summaries, KPI
cards, and the data-explorer tab.  They are not about a single
dimension (tokens, sessions, usage) but about the platform as a whole.

Metrics in this module
──────────────────────
``kpi_summary``
    Single dict of top-level KPIs used by the dashboard header.

``role_summary``
    Aggregated stats per user role from the ``users`` dimension table.

``top_users_by_tokens``
    Leaderboard of the heaviest token consumers.

``data_quality_stats``
    Per-source-file valid/invalid counts from the ``raw_events`` table.

``raw_event_sample``
    Paginated browser of raw records for manual inspection.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

import pandas as pd

from src.analytics.helpers import _q, _where


# ── 1. KPI summary ───────────────────────────────────────────────────────
#
#    Returns a flat dict of seven headline numbers that the dashboard
#    renders as metric cards.  Combines data from cleaned_events,
#    sessions, and raw_events in a single call.


def kpi_summary(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Top-level KPI values for the executive-summary tab.

    Returns
    -------
    dict with keys: ``total_events``, ``unique_users``, ``total_tokens``,
    ``total_sessions``, ``avg_tokens_per_event``,
    ``avg_session_duration_min``, ``data_quality_pct``.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    row = _q(f"""
        SELECT
            COUNT(*)                       AS total_events,
            COUNT(DISTINCT ce.user_id)     AS unique_users,
            SUM(ce.total_tokens)           AS total_tokens,
            COUNT(DISTINCT ce.session_id)  AS total_sessions,
            ROUND(AVG(ce.total_tokens), 1) AS avg_tokens_per_event
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        {w}
    """, p).iloc[0]

    # Session duration uses the sessions table (different column names)
    w2, p2 = _where(
        date_from, date_to, roles, project_types,
        ts_col="s.start_time", role_col="u.role",
        pt_col="s.primary_project_type", et_col="'_'",
    )
    dur = _q(f"""
        SELECT ROUND(AVG(s.duration_minutes), 1) AS v
        FROM sessions s
        LEFT JOIN users u ON s.user_id = u.user_id
        {w2}
    """, p2).iloc[0]["v"]

    # Data quality from the unfiltered raw audit table
    qr = _q("""
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN is_valid THEN 1 ELSE 0 END) AS valid
        FROM raw_events
    """).iloc[0]
    quality = round(100 * qr["valid"] / max(qr["total"], 1), 1)

    return {
        "total_events":             int(row["total_events"]),
        "unique_users":             int(row["unique_users"]),
        "total_tokens":             int(row["total_tokens"] or 0),
        "total_sessions":           int(row["total_sessions"]),
        "avg_tokens_per_event":     float(row["avg_tokens_per_event"] or 0),
        "avg_session_duration_min": float(dur or 0),
        "data_quality_pct":         quality,
    }


# ── 2. Role summary ──────────────────────────────────────────────────────
#
#    One row per user role with aggregated counts.  Reads directly from
#    the users dimension table so it's fast even on large datasets.


def role_summary() -> pd.DataFrame:
    """Aggregated statistics per user role.

    Returns
    -------
    DataFrame with columns: ``role``, ``user_count``, ``total_events``,
    ``total_tokens``, ``avg_tokens_per_user``, ``total_sessions``.
    """
    return _q("""
        SELECT
            role,
            COUNT(*)                        AS user_count,
            SUM(total_events)::BIGINT       AS total_events,
            SUM(total_tokens)::BIGINT       AS total_tokens,
            ROUND(AVG(total_tokens))        AS avg_tokens_per_user,
            SUM(total_sessions)::BIGINT     AS total_sessions
        FROM users
        GROUP BY role
        ORDER BY total_tokens DESC
    """)


# ── 3. Top users by tokens ───────────────────────────────────────────────
#
#    A leaderboard for the heaviest consumers.  Useful for identifying
#    power users, validating quotas, or spotting misuse.


def top_users_by_tokens(limit: int = 10) -> pd.DataFrame:
    """Top *limit* users ranked by total token consumption.

    Returns
    -------
    DataFrame with columns: ``user_id``, ``role``, ``total_events``,
    ``total_sessions``, ``total_tokens``.
    """
    return _q(f"""
        SELECT user_id, role, total_events, total_sessions, total_tokens
        FROM users
        ORDER BY total_tokens DESC
        LIMIT {limit}
    """)


# ── 4. Data quality stats ────────────────────────────────────────────────
#
#    Per-source-file breakdown of valid vs invalid raw records.
#    The pass_rate column shows the percentage of records that
#    survived validation — a key data-quality indicator.


def data_quality_stats() -> pd.DataFrame:
    """Valid / invalid counts per source file.

    Returns
    -------
    DataFrame with columns: ``source_file``, ``total``, ``valid``,
    ``invalid``, ``pass_rate``.
    """
    return _q("""
        SELECT
            source_file,
            COUNT(*)                                         AS total,
            SUM(CASE WHEN is_valid THEN 1 ELSE 0 END)       AS valid,
            SUM(CASE WHEN NOT is_valid THEN 1 ELSE 0 END)   AS invalid,
            ROUND(100.0 * SUM(CASE WHEN is_valid THEN 1 ELSE 0 END)
                  / COUNT(*), 1)                             AS pass_rate
        FROM raw_events
        GROUP BY source_file
    """)


# ── 5. Raw event sample ──────────────────────────────────────────────────
#
#    Paginated access to the raw audit table.  The dashboard uses this
#    in the "Data Explorer" tab for manual record inspection.


def raw_event_sample(
    limit: int = 100,
    offset: int = 0,
    valid_only: Optional[bool] = None,
) -> pd.DataFrame:
    """Paginated sample of raw event records.

    Parameters
    ----------
    limit, offset : int
        Standard pagination.
    valid_only : bool or None
        ``True`` = only valid, ``False`` = only invalid, ``None`` = all.

    Returns
    -------
    DataFrame with columns: ``event_id``, ``source_file``,
    ``ingested_at``, ``is_valid``, ``validation_errors``.
    """
    where = ""
    if valid_only is True:
        where = "WHERE is_valid = true"
    elif valid_only is False:
        where = "WHERE is_valid = false"
    return _q(f"""
        SELECT event_id, source_file, ingested_at, is_valid, validation_errors
        FROM raw_events {where}
        ORDER BY ingested_at DESC
        LIMIT {limit} OFFSET {offset}
    """)
