"""Usage-pattern analytics.

These metrics answer the question: **when and how is Claude Code being
used?**

Understanding temporal patterns helps with capacity planning (when to
expect peak load), team management (are people working outside hours?),
and adoption tracking (is usage growing?).

Metrics in this module
──────────────────────
``hourly_weekday_heatmap``
    Event counts in a (day-of-week × hour-of-day) grid.
    Use: visualise work-hour concentration and weekend activity.

``peak_usage_hours``
    The top N hours (across all days) by event count.
    Use: quickly answer "when is our busiest time?"

``event_type_distribution``
    Count of events per activity type.
    Use: see which Claude features are used most (code gen vs chat).

``daily_active_users``
    Number of distinct users per calendar day.
    Use: adoption tracking and engagement monitoring.

``weekly_summary``
    Aggregated usage statistics per ISO week.
    Use: week-over-week comparisons for reporting.
"""

from __future__ import annotations

from datetime import date
from typing import List, Optional

import pandas as pd

from src.analytics.helpers import _q, _where


# ── 1. Hour × weekday heatmap ────────────────────────────────────────────
#
#    Returns the raw pivot data for an activity heatmap.  The dashboard
#    uses this to draw a colour-coded grid where the x-axis is hour
#    (0–23) and the y-axis is weekday (Sun–Sat).
#
#    DuckDB's EXTRACT(DOW …) returns 0=Sunday … 6=Saturday.
#    The dashboard maps these to day names for display.


def hourly_weekday_heatmap(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Event counts in a (weekday, hour) grid for heatmap rendering.

    Returns
    -------
    DataFrame with columns: ``weekday`` (0=Sun…6=Sat), ``hour`` (0–23),
    ``event_count``.  Not every cell is guaranteed to be present — the
    dashboard should fill missing combinations with zero.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        SELECT
            EXTRACT(DOW  FROM ce.timestamp)::INT AS weekday,
            EXTRACT(HOUR FROM ce.timestamp)::INT AS hour,
            COUNT(*)                             AS event_count
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        {w}
        GROUP BY weekday, hour
        ORDER BY weekday, hour
    """, p)


# ── 2. Peak usage hours ──────────────────────────────────────────────────
#
#    A quick summary view that ranks hours by total activity.
#    Useful for answering "our busiest time is 10–11 AM" in a
#    presentation without needing the full heatmap.


def peak_usage_hours(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
    limit: int = 5,
) -> pd.DataFrame:
    """Top *limit* hours of the day ranked by total event count.

    Returns
    -------
    DataFrame with columns: ``hour``, ``event_count``, ``pct_of_total``.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        WITH hourly AS (
            SELECT
                EXTRACT(HOUR FROM ce.timestamp)::INT AS hour,
                COUNT(*) AS event_count
            FROM cleaned_events ce
            LEFT JOIN users u ON ce.user_id = u.user_id
            {w}
            GROUP BY hour
        )
        SELECT
            hour,
            event_count,
            ROUND(100.0 * event_count / SUM(event_count) OVER (), 1)
                AS pct_of_total
        FROM hourly
        ORDER BY event_count DESC
        LIMIT {limit}
    """, p)


# ── 3. Event-type distribution ───────────────────────────────────────────
#
#    Shows how many times each Claude Code feature was invoked.
#    The percentage column makes pie/donut charts easy to build.


def event_type_distribution(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Event counts per activity type with share percentage.

    Returns
    -------
    DataFrame with columns: ``event_type``, ``count``, ``pct``.
    Sorted by count descending.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        WITH counts AS (
            SELECT ce.event_type, COUNT(*) AS count
            FROM cleaned_events ce
            LEFT JOIN users u ON ce.user_id = u.user_id
            {w}
            GROUP BY ce.event_type
        )
        SELECT
            event_type,
            count,
            ROUND(100.0 * count / SUM(count) OVER (), 1) AS pct
        FROM counts
        ORDER BY count DESC
    """, p)


# ── 4. Daily active users ────────────────────────────────────────────────
#
#    The number of distinct user_ids that generated at least one event
#    per calendar day.  A standard engagement metric.


def daily_active_users(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Distinct users per day.

    Returns
    -------
    DataFrame with columns: ``date``, ``active_users``.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        SELECT
            ce.timestamp::DATE            AS date,
            COUNT(DISTINCT ce.user_id)    AS active_users
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        {w}
        GROUP BY date
        ORDER BY date
    """, p)


# ── 5. Weekly summary ────────────────────────────────────────────────────
#
#    Aggregated stats per ISO week for week-over-week reporting.
#    Includes event count, token total, active users, and active sessions.


def weekly_summary(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Per-week aggregated usage statistics.

    Returns
    -------
    DataFrame with columns: ``week_start``, ``event_count``,
    ``total_tokens``, ``active_users``, ``active_sessions``.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        SELECT
            DATE_TRUNC('week', ce.timestamp)::DATE   AS week_start,
            COUNT(*)                                 AS event_count,
            SUM(ce.total_tokens)::BIGINT             AS total_tokens,
            COUNT(DISTINCT ce.user_id)::INT          AS active_users,
            COUNT(DISTINCT ce.session_id)::INT       AS active_sessions
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        {w}
        GROUP BY week_start
        ORDER BY week_start
    """, p)
