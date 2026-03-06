"""Streamlit dashboard — Claude Code Usage Analytics Platform.

A polished, demo-ready dashboard for analysing Claude Code telemetry
data.  Five tabs cover the full analytical story: high-level KPIs,
usage patterns, user behaviour, technical drill-downs, and data quality.

Launch
------
    streamlit run src/dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from config.settings import DB_PATH
from src.analytics import metrics
from src.dashboard import charts, components
from src.storage.database import get_connection


# ═══════════════════════════════════════════════════════════════════════════
#  Page configuration & global CSS
# ═══════════════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="Claude Code Analytics",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    /* Tighter top padding for more visible content above the fold */
    .block-container { padding-top: 1rem; padding-bottom: 2rem; }

    /* KPI metric cards */
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, #f8f9fa 0%, #eef1f5 100%);
        border: 1px solid #dee2e6;
        border-radius: 10px;
        padding: 14px 18px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.8rem;
        color: #6c757d;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.35rem;
        font-weight: 600;
    }

    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] { gap: 4px; }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 10px 22px;
        font-weight: 500;
    }

    /* Subtle dividers */
    hr { border-color: #e9ecef; }
</style>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════
#  DB guard — fail early with a helpful message
# ═══════════════════════════════════════════════════════════════════════════

if not DB_PATH.exists():
    st.error(
        "**Database not found.**  Run the pipeline first:\n\n"
        "```bash\n"
        "python scripts/run_pipeline.py --fresh\n"
        "```"
    )
    st.stop()

get_connection()


# ═══════════════════════════════════════════════════════════════════════════
#  Cached data-fetching layer
#
#  Each function wraps a metrics call with @st.cache_data so repeated
#  renders (tab switches, filter no-ops) hit the cache.  TTL is 5 min;
#  the hash_funcs param for date objects is handled automatically.
# ═══════════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=300)
def _kpi_summary(d1, d2, roles, pts, ets):
    return metrics.kpi_summary(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _token_trend(d1, d2, roles, pts, ets):
    return metrics.token_trend_by_role(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _total_tokens(d1, d2, roles, pts, ets):
    return metrics.total_tokens_over_time(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _tokens_project(d1, d2, roles, pts, ets):
    return metrics.tokens_by_project_type(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _tokens_event(d1, d2, roles, pts, ets):
    return metrics.tokens_by_event_type(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _heatmap(d1, d2, roles, pts, ets):
    return metrics.hourly_weekday_heatmap(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _peak_hours(d1, d2, roles, pts, ets):
    return metrics.peak_usage_hours(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _event_dist(d1, d2, roles, pts, ets):
    return metrics.event_type_distribution(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _dau(d1, d2, roles, pts, ets):
    return metrics.daily_active_users(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _weekly(d1, d2, roles, pts, ets):
    return metrics.weekly_summary(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _sessions_day(d1, d2, roles, pts):
    return metrics.sessions_per_day(d1, d2, roles, pts)

@st.cache_data(ttl=300)
def _sessions_user(d1, d2, roles, pts):
    return metrics.sessions_per_user(d1, d2, roles, pts)

@st.cache_data(ttl=300)
def _session_dur(d1, d2, roles, pts):
    return metrics.session_duration_distribution(d1, d2, roles, pts)

@st.cache_data(ttl=300)
def _role_summary():
    return metrics.role_summary()

@st.cache_data(ttl=300)
def _session_stats():
    return metrics.session_summary_stats()

@st.cache_data(ttl=300)
def _tokens_per_session_role():
    return metrics.avg_tokens_per_session_by_role()

@st.cache_data(ttl=300)
def _longest():
    return metrics.longest_sessions()

@st.cache_data(ttl=300)
def _model_eff(d1, d2, roles, pts, ets):
    return metrics.token_efficiency_by_model(d1, d2, roles, pts, ets)

@st.cache_data(ttl=300)
def _anomalies():
    return metrics.daily_token_anomalies()

@st.cache_data(ttl=300)
def _anomalies_weekday():
    return metrics.daily_token_anomalies_weekday()

@st.cache_data(ttl=300)
def _consensus():
    return metrics.consensus_anomalies()

@st.cache_data(ttl=300)
def _quality():
    return metrics.data_quality_stats()

@st.cache_data(ttl=300)
def _top_users():
    return metrics.top_users_by_tokens()

def _raw_sample(limit, valid_only):
    return metrics.raw_event_sample(limit=limit, valid_only=valid_only)


# ═══════════════════════════════════════════════════════════════════════════
#  Sidebar
# ═══════════════════════════════════════════════════════════════════════════

st.sidebar.title("Claude Code Analytics")
st.sidebar.markdown("---")

f = components.render_sidebar_filters()
d1, d2 = f["date_from"], f["date_to"]
roles, pts, ets = f["roles"], f["project_types"], f["event_types"]


# ═══════════════════════════════════════════════════════════════════════════
#  Header
# ═══════════════════════════════════════════════════════════════════════════

st.title("Claude Code Usage Analytics")
st.markdown(
    "An end-to-end analytics platform that ingests raw telemetry data, "
    "validates and cleans it through a robust ETL pipeline, and presents "
    "interactive insights on token consumption, usage patterns, and "
    "developer behaviour — built for data-driven decision-making.",
)
st.markdown("")


# ═══════════════════════════════════════════════════════════════════════════
#  Tabs
# ═══════════════════════════════════════════════════════════════════════════

tab_over, tab_usage, tab_user, tab_tech, tab_qual = st.tabs([
    "Overview",
    "Usage Patterns",
    "User Behavior",
    "Technical Drill-Down",
    "Data Quality",
])


# ──────────────────────────────────────────────────────────────────────────
#  Tab 1 — Overview
# ──────────────────────────────────────────────────────────────────────────

with tab_over:
    kpis = _kpi_summary(d1, d2, roles, pts, ets)
    components.render_kpi_cards(kpis)
    st.markdown("---")

    role_df   = _role_summary()
    peak_df   = _peak_hours(d1, d2, roles, pts, ets)
    event_df  = _tokens_event(d1, d2, roles, pts, ets)
    anom_df   = _anomalies()
    sess_df   = _session_stats()

    components.render_key_insights(
        kpis,
        role_df=role_df,
        peak_df=peak_df,
        event_df=event_df,
        anomaly_df=anom_df,
        session_stats=sess_df,
    )

    st.markdown("---")
    st.markdown("##### Token Consumption Trend")
    trend = _token_trend(d1, d2, roles, pts, ets)
    st.plotly_chart(charts.token_trend(trend), use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("##### Role Summary")
        st.dataframe(
            role_df,
            use_container_width=True, hide_index=True,
            column_config={
                "total_tokens":        st.column_config.NumberColumn(format="%d"),
                "avg_tokens_per_user": st.column_config.NumberColumn(format="%d"),
            },
        )
    with c2:
        st.markdown("##### Top 10 Users by Token Consumption")
        st.dataframe(
            _top_users(),
            use_container_width=True, hide_index=True,
            column_config={
                "total_tokens": st.column_config.NumberColumn(format="%d"),
            },
        )


# ──────────────────────────────────────────────────────────────────────────
#  Tab 2 — Usage Patterns
# ──────────────────────────────────────────────────────────────────────────

with tab_usage:
    st.markdown("##### When & How Is Claude Code Used?")
    st.caption(
        "Temporal patterns reveal peak-load windows, weekend adoption, "
        "and which coding activities developers rely on most."
    )
    st.markdown("")

    st.plotly_chart(
        charts.heatmap(_heatmap(d1, d2, roles, pts, ets)),
        use_container_width=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            charts.peak_hours(_peak_hours(d1, d2, roles, pts, ets)),
            use_container_width=True,
        )
    with c2:
        st.plotly_chart(
            charts.event_distribution(_event_dist(d1, d2, roles, pts, ets)),
            use_container_width=True,
        )

    st.markdown("")
    c3, c4 = st.columns(2)
    with c3:
        st.plotly_chart(
            charts.daily_active_users(_dau(d1, d2, roles, pts, ets)),
            use_container_width=True,
        )
    with c4:
        st.plotly_chart(
            charts.weekly_trend(_weekly(d1, d2, roles, pts, ets)),
            use_container_width=True,
        )


# ──────────────────────────────────────────────────────────────────────────
#  Tab 3 — User Behavior
# ──────────────────────────────────────────────────────────────────────────

with tab_user:
    st.markdown("##### How Do Developers Structure Their Work Sessions?")
    st.caption(
        "Session analytics reveal engagement depth — short look-ups vs "
        "deep coding marathons — and how behaviour varies by role."
    )
    st.markdown("")

    components.render_session_kpis(_session_stats())
    st.markdown("---")

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            charts.sessions_per_day(_sessions_day(d1, d2, roles, pts)),
            use_container_width=True,
        )
    with c2:
        st.plotly_chart(
            charts.sessions_per_user_chart(_sessions_user(d1, d2, roles, pts)),
            use_container_width=True,
        )

    c3, c4 = st.columns(2)
    with c3:
        st.plotly_chart(
            charts.session_duration_hist(_session_dur(d1, d2, roles, pts)),
            use_container_width=True,
        )
    with c4:
        st.plotly_chart(
            charts.tokens_per_session_role(_tokens_per_session_role()),
            use_container_width=True,
        )

    st.markdown("##### Longest Sessions")
    st.caption("Sessions with the highest duration — potential deep-work blocks or runaway prompts.")
    longest = _longest()
    if not longest.empty:
        st.dataframe(
            longest,
            use_container_width=True, hide_index=True,
            column_config={
                "duration_minutes": st.column_config.NumberColumn("Duration (min)", format="%.1f"),
                "total_tokens":     st.column_config.NumberColumn(format="%d"),
            },
        )
    else:
        st.info("No session data available for the current filters.")


# ──────────────────────────────────────────────────────────────────────────
#  Tab 4 — Technical Drill-Down
# ──────────────────────────────────────────────────────────────────────────

with tab_tech:
    st.markdown("##### Token Consumption Deep-Dive")
    st.caption(
        "Detailed breakdowns by event type, project type, and model — "
        "plus anomaly detection to flag unusual days."
    )
    st.markdown("")

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            charts.tokens_by_event(_tokens_event(d1, d2, roles, pts, ets)),
            use_container_width=True,
        )
    with c2:
        st.plotly_chart(
            charts.tokens_by_project(_tokens_project(d1, d2, roles, pts, ets)),
            use_container_width=True,
        )

    st.plotly_chart(
        charts.token_efficiency(_model_eff(d1, d2, roles, pts, ets)),
        use_container_width=True,
    )

    st.markdown("---")
    st.markdown("##### Anomaly Detection")
    st.caption(
        "Three complementary methods identify unusual days: "
        "global Z-score (±2.5σ), IQR fences, and weekday-aware Z-score. "
        "Days flagged by multiple methods are highest confidence."
    )
    st.markdown("")

    anomaly_tab1, anomaly_tab2, anomaly_tab3 = st.tabs([
        "Z-Score", "Weekday-Aware", "Consensus",
    ])

    with anomaly_tab1:
        anom_z = _anomalies()
        st.plotly_chart(charts.anomaly(anom_z), use_container_width=True)
        if not anom_z.empty:
            flagged = anom_z[anom_z["is_anomaly"]]
            if not flagged.empty:
                st.markdown(f"**{len(flagged)} flagged day(s)**")
                st.dataframe(
                    flagged[["date", "daily_tokens", "z_score", "explanation"]],
                    use_container_width=True, hide_index=True,
                )
            else:
                st.success("No anomalous days detected (Z-score method).")

    with anomaly_tab2:
        anom_wd = _anomalies_weekday()
        st.plotly_chart(charts.anomaly_weekday(anom_wd), use_container_width=True)
        if not anom_wd.empty:
            flagged_wd = anom_wd[anom_wd["is_anomaly"]]
            if not flagged_wd.empty:
                st.markdown(f"**{len(flagged_wd)} flagged day(s)**")
                st.dataframe(
                    flagged_wd[["date", "weekday_name", "daily_tokens", "z_score", "explanation"]],
                    use_container_width=True, hide_index=True,
                )
            else:
                st.success("No anomalous days detected (weekday-aware method).")

    with anomaly_tab3:
        consensus = _consensus()
        if not consensus.empty:
            st.markdown(
                f"**{len(consensus)} day(s)** flagged by at least 2 of 3 methods "
                f"(high confidence)."
            )
            st.dataframe(
                consensus[["date", "daily_tokens", "methods", "vote_count", "explanations"]],
                use_container_width=True, hide_index=True,
            )
        else:
            st.success(
                "No days flagged by multiple methods — "
                "usage patterns are within expected ranges."
            )


# ──────────────────────────────────────────────────────────────────────────
#  Tab 5 — Data Quality
# ──────────────────────────────────────────────────────────────────────────

with tab_qual:
    st.markdown("##### Data Quality & Pipeline Health")
    st.caption(
        "The ETL pipeline validates every incoming record. "
        "This tab shows validation pass rates, rejection details, "
        "and lets you browse raw records."
    )
    st.markdown("")

    quality = _quality()

    if not quality.empty:
        total_records = int(quality["total"].sum())
        valid_records = int(quality["valid"].sum())
        invalid_records = int(quality["invalid"].sum())
        overall_rate = round(100 * valid_records / max(total_records, 1), 1)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Ingested",  f"{total_records:,}")
        c2.metric("Passed Validation", f"{valid_records:,}")
        c3.metric("Rejected",        f"{invalid_records:,}")
        c4.metric("Overall Pass Rate", f"{overall_rate}%")

        st.markdown("")
        c_left, c_right = st.columns([1.2, 1])
        with c_left:
            st.plotly_chart(
                charts.quality_bars(quality),
                use_container_width=True,
            )
        with c_right:
            st.markdown("##### Validation by Source File")
            st.dataframe(
                quality,
                use_container_width=True, hide_index=True,
                column_config={
                    "pass_rate": st.column_config.NumberColumn("Pass Rate %", format="%.1f"),
                },
            )
    else:
        st.info("No data quality information available.")

    st.markdown("---")
    st.markdown("##### Raw Events Browser")
    st.caption("Browse raw ingested records — filter by validation status.")
    validity = st.radio(
        "Show records", ["All", "Valid only", "Invalid only"],
        horizontal=True, label_visibility="collapsed",
    )
    flag = {"All": None, "Valid only": True, "Invalid only": False}[validity]
    raw = _raw_sample(200, flag)
    if not raw.empty:
        st.dataframe(raw, use_container_width=True, hide_index=True)
    else:
        st.info("No records match the selected filter.")

    st.markdown("---")
    st.markdown("##### Role Summary")
    st.dataframe(_role_summary(), use_container_width=True, hide_index=True)
