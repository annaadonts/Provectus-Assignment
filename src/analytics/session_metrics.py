"""Session analytics.

These metrics answer the question: **how are developers structuring
their work sessions with Claude Code?**

A *session* is a contiguous block of events from the same user grouped
by ``session_id``.  The ``sessions`` table is pre-computed by the ETL
pipeline (start_time, end_time, duration_minutes, event_count,
total_tokens).

Session analytics reveal engagement depth: short sessions with few
events suggest quick lookups; long sessions with many events indicate
deep coding workflows.

Metrics in this module
──────────────────────
``sessions_per_user``
    Number of sessions each user started.
    Use: identify power users vs occasional adopters.

``sessions_per_day``
    Session count per calendar day.
    Use: see adoption trends and workday patterns.

``session_duration_distribution``
    Raw duration_minutes values for histogram rendering.
    Use: understand typical session length and outliers.

``avg_tokens_per_session_by_role``
    Average token consumption per session, grouped by user role.
    Use: compare how intensively different roles use Claude Code.

``longest_sessions``
    Top N longest sessions with user details.
    Use: identify marathon coding sessions and potential misuse.

``session_summary_stats``
    Global statistical summary (mean, median, p95 duration & tokens).
    Use: single-row overview for executive summaries.
"""

from __future__ import annotations

from datetime import date
from typing import List, Optional

import pandas as pd

from src.analytics.helpers import _q, _where


# ── Helper: session-oriented WHERE builder ───────────────────────────────
#
#    The sessions table uses different column names than cleaned_events,
#    so we override the column references when calling _where.

_SESSION_WHERE_KWARGS = dict(
    ts_col="s.start_time",
    role_col="u.role",
    pt_col="s.primary_project_type",
    et_col="'_'",  # sessions don't have event_type; disable that filter
)


# ── 1. Sessions per user ─────────────────────────────────────────────────
#
#    How many sessions did each user start?  Joined with the users table
#    to include role.  High session counts indicate heavy adopters;
#    combine with token totals to distinguish "many small" vs "few heavy"
#    usage patterns.


def sessions_per_user(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Session count, total tokens, and average duration per user.

    Returns
    -------
    DataFrame with columns: ``user_id``, ``role``, ``session_count``,
    ``total_tokens``, ``avg_duration_min``.
    Sorted by session_count descending.
    """
    w, p = _where(date_from, date_to, roles, project_types,
                  **_SESSION_WHERE_KWARGS)
    return _q(f"""
        SELECT
            s.user_id,
            u.role,
            COUNT(*)                          AS session_count,
            SUM(s.total_tokens)::BIGINT       AS total_tokens,
            ROUND(AVG(s.duration_minutes), 1) AS avg_duration_min
        FROM sessions s
        LEFT JOIN users u ON s.user_id = u.user_id
        {w}
        GROUP BY s.user_id, u.role
        ORDER BY session_count DESC
    """, p)


# ── 2. Sessions per day ──────────────────────────────────────────────────
#
#    A daily time-series of session starts.  Useful for seeing if the
#    number of work sessions is growing or declining over time.


def sessions_per_day(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Number of sessions started per calendar day.

    Returns
    -------
    DataFrame with columns: ``date``, ``session_count``.
    """
    w, p = _where(date_from, date_to, roles, project_types,
                  **_SESSION_WHERE_KWARGS)
    return _q(f"""
        SELECT
            s.start_time::DATE AS date,
            COUNT(*)           AS session_count
        FROM sessions s
        LEFT JOIN users u ON s.user_id = u.user_id
        {w}
        GROUP BY date
        ORDER BY date
    """, p)


# ── 3. Session duration distribution ─────────────────────────────────────
#
#    Returns the raw duration_minutes column so the dashboard can build
#    a histogram.  No aggregation is done here — that's the chart's job.


def session_duration_distribution(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Raw session durations for histogram rendering.

    Returns
    -------
    DataFrame with a single column: ``duration_minutes``.
    """
    w, p = _where(date_from, date_to, roles, project_types,
                  **_SESSION_WHERE_KWARGS)
    return _q(f"""
        SELECT s.duration_minutes
        FROM sessions s
        LEFT JOIN users u ON s.user_id = u.user_id
        {w}
    """, p)


# ── 4. Average tokens per session by role ─────────────────────────────────
#
#    Compares how token-intensive each role's sessions are.
#    Interns may have shorter sessions but similar token counts if they
#    rely heavily on code generation.


def avg_tokens_per_session_by_role() -> pd.DataFrame:
    """Average total tokens per session, broken down by user role.

    Returns
    -------
    DataFrame with columns: ``role``, ``avg_tokens``, ``session_count``.
    """
    return _q("""
        SELECT
            u.role,
            ROUND(AVG(s.total_tokens)) AS avg_tokens,
            COUNT(*)                   AS session_count
        FROM sessions s
        LEFT JOIN users u ON s.user_id = u.user_id
        GROUP BY u.role
        ORDER BY avg_tokens DESC
    """)


# ── 5. Longest sessions ──────────────────────────────────────────────────
#
#    Returns the *limit* longest sessions with metadata.  Useful for
#    identifying marathon coding sessions or possible runaway sessions.


def longest_sessions(limit: int = 10) -> pd.DataFrame:
    """Top *limit* sessions by duration.

    Returns
    -------
    DataFrame with columns: ``session_id``, ``user_id``, ``role``,
    ``start_time``, ``duration_minutes``, ``event_count``,
    ``total_tokens``, ``primary_project_type``.
    """
    return _q(f"""
        SELECT
            s.session_id,
            s.user_id,
            u.role,
            s.start_time,
            s.duration_minutes,
            s.event_count,
            s.total_tokens,
            s.primary_project_type
        FROM sessions s
        LEFT JOIN users u ON s.user_id = u.user_id
        ORDER BY s.duration_minutes DESC
        LIMIT {limit}
    """)


# ── 6. Session summary statistics ─────────────────────────────────────────
#
#    A single row of descriptive statistics across all sessions.  Handy
#    for populating KPI cards or the executive summary without pulling
#    the entire distribution.


def session_summary_stats() -> pd.DataFrame:
    """Descriptive statistics for session duration and token usage.

    Returns
    -------
    Single-row DataFrame with columns:
    ``total_sessions``, ``avg_duration``, ``median_duration``,
    ``p95_duration``, ``avg_tokens``, ``median_tokens``, ``p95_tokens``.
    """
    return _q("""
        SELECT
            COUNT(*)                                      AS total_sessions,
            ROUND(AVG(duration_minutes), 1)               AS avg_duration,
            ROUND(MEDIAN(duration_minutes), 1)            AS median_duration,
            ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP
                  (ORDER BY duration_minutes), 1)         AS p95_duration,
            ROUND(AVG(total_tokens))                      AS avg_tokens,
            ROUND(MEDIAN(total_tokens))                   AS median_tokens,
            ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP
                  (ORDER BY total_tokens))                 AS p95_tokens
        FROM sessions
    """)
