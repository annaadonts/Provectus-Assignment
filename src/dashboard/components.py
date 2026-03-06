"""Reusable Streamlit UI components.

Provides three building blocks that the main ``app.py`` composes:

``render_kpi_cards``
    Two rows of metric cards for the dashboard header.

``render_sidebar_filters``
    Date-range picker + multi-select filters; returns a dict of values.

``render_key_insights``
    Auto-generates 3–5 data-driven findings from the processed data.
    Each insight is derived programmatically — not hard-coded — so the
    section stays accurate as the underlying data changes.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st

from config.settings import EventType, ProjectType, UserRole


# ═══════════════════════════════════════════════════════════════════════════
#  KPI cards
# ═══════════════════════════════════════════════════════════════════════════


def render_kpi_cards(kpis: Dict[str, Any]) -> None:
    """Render headline KPI metrics in two rows of cards."""
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Events",    f"{kpis['total_events']:,}")
    c2.metric("Unique Users",    str(kpis["unique_users"]))
    c3.metric("Total Tokens",    f"{kpis['total_tokens']:,}")
    c4.metric("Active Sessions", f"{kpis['total_sessions']:,}")

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Avg Tokens / Event",  f"{kpis['avg_tokens_per_event']:,.0f}")
    c6.metric("Avg Session (min)",   f"{kpis['avg_session_duration_min']:.1f}")
    c7.metric("Data Quality",        f"{kpis['data_quality_pct']}%")
    tokens_per_session = (
        round(kpis["total_tokens"] / max(kpis["total_sessions"], 1))
    )
    c8.metric("Avg Tokens / Session", f"{tokens_per_session:,}")


# ═══════════════════════════════════════════════════════════════════════════
#  Sidebar filters
# ═══════════════════════════════════════════════════════════════════════════


def render_sidebar_filters() -> Dict[str, Any]:
    """Render sidebar controls and return selected filter values.

    Returns dict with keys: ``date_from``, ``date_to``, ``roles``,
    ``project_types``, ``event_types``.
    """
    st.sidebar.markdown("### Filters")

    today = date.today()
    default_start = today - timedelta(days=90)

    date_range = st.sidebar.date_input(
        "Date range",
        value=(default_start, today),
        min_value=today - timedelta(days=365),
        max_value=today,
    )
    if isinstance(date_range, (list, tuple)) and len(date_range) == 2:
        d_from, d_to = date_range
    else:
        d_from, d_to = default_start, today

    st.sidebar.markdown("")
    roles = st.sidebar.multiselect(
        "User role",
        options=[r.value for r in UserRole],
        default=[],
        placeholder="All roles",
    )
    project_types = st.sidebar.multiselect(
        "Project type",
        options=[p.value for p in ProjectType],
        default=[],
        placeholder="All projects",
    )
    event_types = st.sidebar.multiselect(
        "Event type",
        options=[e.value for e in EventType],
        default=[],
        placeholder="All events",
    )

    st.sidebar.markdown("---")
    st.sidebar.caption(
        "Filters apply to Overview, Usage Patterns, and User Behavior tabs. "
        "Technical Drill-down and Data Quality use full dataset."
    )

    return {
        "date_from":     d_from,
        "date_to":       d_to,
        "roles":         roles or None,
        "project_types": project_types or None,
        "event_types":   event_types or None,
    }


# ═══════════════════════════════════════════════════════════════════════════
#  Key Insights — auto-generated from data
# ═══════════════════════════════════════════════════════════════════════════


def render_key_insights(
    kpis: Dict[str, Any],
    role_df: Optional[pd.DataFrame] = None,
    peak_df: Optional[pd.DataFrame] = None,
    event_df: Optional[pd.DataFrame] = None,
    anomaly_df: Optional[pd.DataFrame] = None,
    session_stats: Optional[pd.DataFrame] = None,
) -> None:
    """Generate 3–5 data-driven insights rendered as a styled callout.

    Each insight is computed from live query results, not hard-coded,
    so the section stays accurate across different data slices.
    """
    insights: List[str] = []

    # 1 — Scale & throughput
    insights.append(
        f"Processed **{kpis['total_events']:,}** events from "
        f"**{kpis['unique_users']}** users across "
        f"**{kpis['total_sessions']:,}** sessions, consuming "
        f"**{kpis['total_tokens']:,}** tokens in total."
    )

    # 2 — Dominant role
    if role_df is not None and not role_df.empty:
        top = role_df.iloc[0]
        total_tok = role_df["total_tokens"].sum()
        pct = round(100 * top["total_tokens"] / max(total_tok, 1), 1)
        insights.append(
            f"**{top['role'].replace('_', ' ').title()}** is the heaviest consumer, "
            f"accounting for **{pct}%** of all tokens "
            f"({int(top['total_tokens']):,} tokens from "
            f"{int(top['user_count'])} user{'s' if top['user_count'] > 1 else ''})."
        )

    # 3 — Peak hours
    if peak_df is not None and not peak_df.empty:
        top_hour = peak_df.iloc[0]
        h = int(top_hour["hour"])
        insights.append(
            f"Peak activity occurs at **{h:02d}:00–{h:02d}:59**, "
            f"accounting for **{top_hour['pct_of_total']}%** of all events. "
            f"The top 5 hours concentrate "
            f"**{peak_df['pct_of_total'].sum():.0f}%** of total usage."
        )

    # 4 — Most expensive event type
    if event_df is not None and not event_df.empty:
        top_evt = event_df.iloc[0]
        cheapest = event_df.iloc[-1]
        insights.append(
            f"**{top_evt['event_type'].replace('_', ' ').title()}** drives the most "
            f"token spend ({int(top_evt['total_tokens']):,} tokens, "
            f"avg {int(top_evt['avg_tokens']):,}/event), while "
            f"**{cheapest['event_type'].replace('_', ' ').title()}** is the "
            f"lightest ({int(cheapest['avg_tokens']):,} tokens/event)."
        )

    # 5 — Anomalies or stability
    if anomaly_df is not None and not anomaly_df.empty:
        n = int(anomaly_df["is_anomaly"].sum())
        if n > 0:
            insights.append(
                f"Detected **{n}** anomalous day{'s' if n > 1 else ''} "
                f"where token consumption deviated more than 2.5σ from the mean — "
                f"worth investigating for runaway prompts or batch jobs."
            )
        else:
            insights.append(
                "No anomalous usage spikes detected — "
                "token consumption has been stable across the observation period."
            )

    # 6 — Data quality (always shown)
    quality = kpis["data_quality_pct"]
    if quality >= 99:
        quality_note = "exceptional"
    elif quality >= 95:
        quality_note = "strong"
    elif quality >= 90:
        quality_note = "acceptable"
    else:
        quality_note = "below target"
    insights.append(
        f"Data pipeline achieved a **{quality}%** validation pass rate "
        f"({quality_note}) — "
        f"rejected records are logged with reasons for review."
    )

    # Render — limit to 5 most important
    st.markdown("### Key Insights")
    for insight in insights[:5]:
        st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;**\u2022**&ensp;{insight}")


# ═══════════════════════════════════════════════════════════════════════════
#  Session summary cards
# ═══════════════════════════════════════════════════════════════════════════


def render_session_kpis(stats: pd.DataFrame) -> None:
    """Render session-level KPI cards from session_summary_stats()."""
    if stats.empty:
        st.info("No session data available.")
        return
    r = stats.iloc[0]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Sessions",   f"{int(r['total_sessions']):,}")
    c2.metric("Avg Duration",     f"{r['avg_duration']:.1f} min")
    c3.metric("Median Duration",  f"{r['median_duration']:.1f} min")
    c4.metric("P95 Duration",     f"{r['p95_duration']:.1f} min")

    c5, c6, c7, _ = st.columns(4)
    c5.metric("Avg Tokens/Session",    f"{int(r['avg_tokens']):,}")
    c6.metric("Median Tokens/Session", f"{int(r['median_tokens']):,}")
    c7.metric("P95 Tokens/Session",    f"{int(r['p95_tokens']):,}")
