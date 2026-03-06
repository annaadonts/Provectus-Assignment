"""Token-consumption analytics.

These metrics answer the question: **how many tokens are being consumed,
by whom, and on what?**

Token consumption is the primary cost driver for LLM-assisted development.
Understanding where tokens go enables budget planning, quota allocation,
and identification of high-cost workflows.

Metrics in this module
──────────────────────
``total_tokens_over_time``
    Daily total token consumption across all users.
    Use: spot macro trends, seasonal patterns, growth rate.

``token_trend_by_role``
    Daily tokens broken down by user role.
    Use: see which roles drive consumption (interns vs leads).

``tokens_by_project_type``
    Aggregate tokens per project type.
    Use: compare cost of web-app work vs ML work.

``tokens_by_event_type``
    Aggregate tokens per event type with per-event averages.
    Use: identify that code_generation costs 10× more than file_read.

``token_efficiency_by_model``
    Average tokens per event, split by LLM model.
    Use: compare Opus vs Sonnet vs Haiku efficiency.
"""

from __future__ import annotations

from datetime import date
from typing import List, Optional

import pandas as pd

from src.analytics.helpers import _q, _where


# ── 1. Total tokens over time ────────────────────────────────────────────
#
#    A single time series of daily token totals (no dimensional split).
#    This is the simplest "how much are we spending?" metric.


def total_tokens_over_time(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Daily total token consumption.

    Returns
    -------
    DataFrame with columns: ``date``, ``total_tokens``, ``event_count``.
    One row per calendar day.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        SELECT
            ce.timestamp::DATE           AS date,
            SUM(ce.total_tokens)::BIGINT AS total_tokens,
            COUNT(*)                     AS event_count
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        {w}
        GROUP BY date
        ORDER BY date
    """, p)


# ── 2. Token trend by role ───────────────────────────────────────────────
#
#    Breaks the daily total into stacked areas per user role.
#    Reveals whether interns (learning) or senior devs (complex tasks)
#    drive consumption.


def token_trend_by_role(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Daily token consumption broken down by user role.

    Returns
    -------
    DataFrame with columns: ``date``, ``role``, ``total_tokens``.
    One row per (date, role) combination.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        SELECT
            ce.timestamp::DATE           AS date,
            u.role,
            SUM(ce.total_tokens)::BIGINT AS total_tokens
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        {w}
        GROUP BY date, u.role
        ORDER BY date
    """, p)


# ── 3. Tokens by project type ────────────────────────────────────────────
#
#    Shows which project categories consume the most tokens in aggregate.
#    Useful for cost allocation across product lines.


def tokens_by_project_type(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Aggregate token consumption per project type.

    Returns
    -------
    DataFrame with columns: ``project_type``, ``total_tokens``,
    ``event_count``, ``avg_tokens_per_event``.
    Sorted by total_tokens descending.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        SELECT
            ce.project_type,
            SUM(ce.total_tokens)::BIGINT  AS total_tokens,
            COUNT(*)                      AS event_count,
            ROUND(AVG(ce.total_tokens))   AS avg_tokens_per_event
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        {w}
        GROUP BY ce.project_type
        ORDER BY total_tokens DESC
    """, p)


# ── 4. Tokens by event type ──────────────────────────────────────────────
#
#    Shows the cost profile of different coding activities.
#    code_generation and refactor are typically the heaviest;
#    file_read is nearly free.  The avg_tokens column helps compare
#    per-invocation cost across activities.


def tokens_by_event_type(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Aggregate token consumption per event (activity) type.

    Returns
    -------
    DataFrame with columns: ``event_type``, ``total_tokens``,
    ``event_count``, ``avg_tokens``.
    Sorted by total_tokens descending.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        SELECT
            ce.event_type,
            SUM(ce.total_tokens)::BIGINT AS total_tokens,
            COUNT(*)                     AS event_count,
            ROUND(AVG(ce.total_tokens))  AS avg_tokens
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        {w}
        GROUP BY ce.event_type
        ORDER BY total_tokens DESC
    """, p)


# ── 5. Token efficiency by model ─────────────────────────────────────────
#
#    Compares the average token footprint across Claude model tiers.
#    Haiku calls should be cheaper per-event; Opus calls heavier.
#    Useful for guiding model-selection policies.


def token_efficiency_by_model(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    roles: Optional[List[str]] = None,
    project_types: Optional[List[str]] = None,
    event_types: Optional[List[str]] = None,
) -> pd.DataFrame:
    """Average token usage per event, grouped by LLM model.

    Returns
    -------
    DataFrame with columns: ``model``, ``event_count``,
    ``avg_input_tokens``, ``avg_output_tokens``, ``avg_total_tokens``.
    Sorted by avg_total_tokens descending.
    """
    w, p = _where(date_from, date_to, roles, project_types, event_types)
    return _q(f"""
        SELECT
            ce.model,
            COUNT(*)                        AS event_count,
            ROUND(AVG(ce.input_tokens))     AS avg_input_tokens,
            ROUND(AVG(ce.output_tokens))    AS avg_output_tokens,
            ROUND(AVG(ce.total_tokens))     AS avg_total_tokens
        FROM cleaned_events ce
        LEFT JOIN users u ON ce.user_id = u.user_id
        {w}
        GROUP BY ce.model
        ORDER BY avg_total_tokens DESC
    """, p)
