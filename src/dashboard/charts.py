"""Plotly chart builders for the Streamlit dashboard.

Each public function takes a pandas DataFrame (from the analytics layer)
and returns a ``plotly.graph_objects.Figure`` ready for
``st.plotly_chart(fig, use_container_width=True)``.

Design principles:
  - Every function handles the empty-DataFrame case gracefully.
  - Colour palette, typography, and margins are consistent via ``_style``.
  - Hover templates give useful context without clutter.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Professional muted palette — accessible, print-friendly
PALETTE = [
    "#4C78A8", "#F58518", "#E45756", "#72B7B2",
    "#54A24B", "#EECA3B", "#B279A2", "#FF9DA6",
    "#9D755D", "#BAB0AC",
]

_FONT = "Inter, -apple-system, BlinkMacSystemFont, sans-serif"


def _empty_fig(message: str = "No data available for the current filters.") -> go.Figure:
    """Return a blank figure with a centred message."""
    fig = go.Figure()
    fig.add_annotation(
        text=message, xref="paper", yref="paper", x=0.5, y=0.5,
        showarrow=False, font=dict(size=14, color="#6c757d"),
    )
    fig.update_layout(
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        height=300, plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def _style(fig: go.Figure, height: int = 420, title: str = "") -> go.Figure:
    """Apply consistent layout defaults across all charts."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, family=_FONT)),
        height=height,
        margin=dict(l=48, r=24, t=52, b=48),
        font=dict(size=12, family=_FONT, color="#333"),
        legend=dict(
            orientation="h", yanchor="bottom", y=-0.22,
            xanchor="center", x=0.5, font_size=11,
        ),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor="white", font_size=12),
    )
    fig.update_xaxes(
        showgrid=True, gridwidth=1,
        gridcolor="rgba(0,0,0,0.06)", zeroline=False,
    )
    fig.update_yaxes(
        showgrid=True, gridwidth=1,
        gridcolor="rgba(0,0,0,0.06)", zeroline=False,
    )
    return fig


# ═══════════════════════════════════════════════════════════════════════════
#  Token charts
# ═══════════════════════════════════════════════════════════════════════════


def token_trend(df: pd.DataFrame) -> go.Figure:
    """Stacked area chart — daily token consumption coloured by role."""
    if df.empty:
        return _empty_fig()
    fig = px.area(
        df, x="date", y="total_tokens", color="role",
        labels={"total_tokens": "Tokens", "date": "", "role": "Role"},
        color_discrete_sequence=PALETTE,
    )
    fig.update_traces(hovertemplate="%{x|%b %d}: %{y:,.0f} tokens<extra>%{fullData.name}</extra>")
    return _style(fig, title="Daily Token Consumption by Role")


def total_tokens_line(df: pd.DataFrame) -> go.Figure:
    """Single-line chart — aggregate daily tokens with event count hover."""
    if df.empty:
        return _empty_fig()
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["total_tokens"],
        mode="lines", name="Tokens",
        line=dict(color=PALETTE[0], width=2.5),
        fill="tozeroy", fillcolor="rgba(76,120,168,0.10)",
        hovertemplate="%{x|%b %d}<br>%{y:,.0f} tokens<extra></extra>",
    ))
    return _style(fig, title="Total Token Consumption Over Time")


def tokens_by_project(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart — tokens per project type."""
    if df.empty:
        return _empty_fig()
    df = df.sort_values("total_tokens")
    fig = go.Figure(go.Bar(
        x=df["total_tokens"], y=df["project_type"],
        orientation="h",
        marker_color=PALETTE[:len(df)],
        hovertemplate="%{y}: %{x:,.0f} tokens<extra></extra>",
    ))
    return _style(fig, 360, title="Token Consumption by Project Type")


def tokens_by_event(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart — tokens per event (activity) type."""
    if df.empty:
        return _empty_fig()
    df = df.sort_values("total_tokens")
    fig = go.Figure(go.Bar(
        x=df["total_tokens"], y=df["event_type"],
        orientation="h",
        marker_color=PALETTE[:len(df)],
        hovertemplate="%{y}: %{x:,.0f} tokens<extra></extra>",
    ))
    return _style(fig, 380, title="Token Consumption by Event Type")


def token_efficiency(df: pd.DataFrame) -> go.Figure:
    """Grouped bar — avg input vs output tokens per model."""
    if df.empty:
        return _empty_fig()
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["model"], y=df["avg_input_tokens"],
        name="Avg Input", marker_color=PALETTE[0],
        hovertemplate="%{x}<br>Input: %{y:,.0f}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=df["model"], y=df["avg_output_tokens"],
        name="Avg Output", marker_color=PALETTE[1],
        hovertemplate="%{x}<br>Output: %{y:,.0f}<extra></extra>",
    ))
    fig.update_layout(barmode="group")
    return _style(fig, 380, title="Avg Tokens per Event by Model")


# ═══════════════════════════════════════════════════════════════════════════
#  Usage-pattern charts
# ═══════════════════════════════════════════════════════════════════════════


def heatmap(df: pd.DataFrame) -> go.Figure:
    """Heatmap — event count by (weekday × hour-of-day)."""
    if df.empty:
        return _empty_fig()
    days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    piv = df.pivot_table(
        index="weekday", columns="hour",
        values="event_count", fill_value=0,
    )
    piv = piv.reindex(range(7), fill_value=0).reindex(columns=range(24), fill_value=0)
    fig = go.Figure(go.Heatmap(
        z=piv.values,
        x=[f"{h:02d}:00" for h in range(24)],
        y=[days[d] for d in range(7)],
        colorscale="YlOrRd", hoverongaps=False,
        hovertemplate="%{y} %{x}: %{z} events<extra></extra>",
    ))
    return _style(fig, 340, title="Activity Heatmap — Day of Week vs Hour")


def peak_hours(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar — top hours by event count."""
    if df.empty:
        return _empty_fig()
    df = df.sort_values("event_count")
    labels = [f"{int(h):02d}:00" for h in df["hour"]]
    fig = go.Figure(go.Bar(
        x=df["event_count"], y=labels,
        orientation="h", marker_color=PALETTE[1],
        text=[f"{p}%" for p in df["pct_of_total"]],
        textposition="outside",
        hovertemplate="%{y}: %{x:,} events<extra></extra>",
    ))
    return _style(fig, 320, title="Peak Usage Hours")


def event_distribution(df: pd.DataFrame) -> go.Figure:
    """Donut chart — share of each event type."""
    if df.empty:
        return _empty_fig()
    fig = px.pie(
        df, values="count", names="event_type",
        color_discrete_sequence=PALETTE, hole=0.45,
    )
    fig.update_traces(
        textinfo="label+percent", textposition="outside",
        hovertemplate="%{label}: %{value:,} events (%{percent})<extra></extra>",
    )
    return _style(fig, 400, title="Event Type Distribution")


def daily_active_users(df: pd.DataFrame) -> go.Figure:
    """Line chart — unique users per day with markers."""
    if df.empty:
        return _empty_fig()
    fig = go.Figure(go.Scatter(
        x=df["date"], y=df["active_users"],
        mode="lines+markers", name="Users",
        line=dict(color=PALETTE[3], width=2),
        marker=dict(size=4),
        fill="tozeroy", fillcolor="rgba(114,183,178,0.10)",
        hovertemplate="%{x|%b %d}: %{y} users<extra></extra>",
    ))
    return _style(fig, title="Daily Active Users")


def weekly_trend(df: pd.DataFrame) -> go.Figure:
    """Bar chart — weekly event count + token overlay line."""
    if df.empty:
        return _empty_fig()
    from plotly.subplots import make_subplots
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(
        x=df["week_start"], y=df["event_count"],
        name="Events", marker_color=PALETTE[0], opacity=0.7,
        hovertemplate="%{x|%b %d}: %{y:,} events<extra></extra>",
    ), secondary_y=False)
    fig.add_trace(go.Scatter(
        x=df["week_start"], y=df["total_tokens"],
        name="Tokens", mode="lines+markers",
        line=dict(color=PALETTE[1], width=2.5),
        hovertemplate="%{x|%b %d}: %{y:,.0f} tokens<extra></extra>",
    ), secondary_y=True)
    fig.update_yaxes(title_text="Events", secondary_y=False)
    fig.update_yaxes(title_text="Tokens", secondary_y=True)
    return _style(fig, 400, title="Weekly Summary — Events & Tokens")


# ═══════════════════════════════════════════════════════════════════════════
#  Session charts
# ═══════════════════════════════════════════════════════════════════════════


def sessions_per_day(df: pd.DataFrame) -> go.Figure:
    """Bar chart — session count per calendar day."""
    if df.empty:
        return _empty_fig()
    fig = go.Figure(go.Bar(
        x=df["date"], y=df["session_count"],
        marker_color=PALETTE[4], opacity=0.85,
        hovertemplate="%{x|%b %d}: %{y} sessions<extra></extra>",
    ))
    return _style(fig, title="Sessions per Day")


def sessions_per_user_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar — session count per user, coloured by role."""
    if df.empty:
        return _empty_fig()
    df = df.head(15).sort_values("session_count")
    role_colors = {r: PALETTE[i % len(PALETTE)] for i, r in enumerate(df["role"].unique())}
    fig = go.Figure(go.Bar(
        x=df["session_count"],
        y=df["user_id"].str[:12],
        orientation="h",
        marker_color=[role_colors.get(r, PALETTE[0]) for r in df["role"]],
        hovertemplate="%{y}: %{x} sessions<extra></extra>",
    ))
    return _style(fig, 440, title="Sessions per User (Top 15)")


def session_duration_hist(df: pd.DataFrame) -> go.Figure:
    """Histogram — distribution of session durations in minutes."""
    if df.empty:
        return _empty_fig()
    fig = px.histogram(
        df, x="duration_minutes", nbins=30,
        labels={"duration_minutes": "Duration (min)"},
        color_discrete_sequence=[PALETTE[5]],
    )
    fig.update_traces(hovertemplate="Duration: %{x:.0f} min<br>Count: %{y}<extra></extra>")
    return _style(fig, 360, title="Session Duration Distribution")


def tokens_per_session_role(df: pd.DataFrame) -> go.Figure:
    """Bar chart — average tokens per session by user role."""
    if df.empty:
        return _empty_fig()
    fig = go.Figure(go.Bar(
        x=df["role"], y=df["avg_tokens"],
        marker_color=PALETTE[:len(df)],
        text=[f"{int(v):,}" for v in df["avg_tokens"]],
        textposition="outside",
        hovertemplate="%{x}: %{y:,.0f} avg tokens<extra></extra>",
    ))
    return _style(fig, 380, title="Avg Tokens per Session by Role")


# ═══════════════════════════════════════════════════════════════════════════
#  Anomaly charts
# ═══════════════════════════════════════════════════════════════════════════


def anomaly(df: pd.DataFrame) -> go.Figure:
    """Scatter+line — daily tokens with anomaly markers and mean band."""
    if df.empty:
        return _empty_fig()
    normal = df[~df["is_anomaly"]]
    anom = df[df["is_anomaly"]]
    mean_val = df["mean"].iloc[0] if "mean" in df.columns else 0
    std_val = df["std"].iloc[0] if "std" in df.columns else 0

    fig = go.Figure()

    if std_val > 0:
        fig.add_trace(go.Scatter(
            x=pd.concat([df["date"], df["date"][::-1]]),
            y=pd.concat([
                pd.Series([mean_val + 2.5 * std_val] * len(df)),
                pd.Series([mean_val - 2.5 * std_val] * len(df))[::-1],
            ]),
            fill="toself", fillcolor="rgba(76,120,168,0.06)",
            line=dict(width=0), name="±2.5σ band",
            hoverinfo="skip", showlegend=True,
        ))

    fig.add_trace(go.Scatter(
        x=normal["date"], y=normal["daily_tokens"],
        mode="lines+markers", name="Normal",
        marker=dict(size=5, color=PALETTE[0]),
        line=dict(color=PALETTE[0], width=2),
        hovertemplate="%{x|%b %d}: %{y:,.0f} tokens<extra></extra>",
    ))
    if not anom.empty:
        fig.add_trace(go.Scatter(
            x=anom["date"], y=anom["daily_tokens"],
            mode="markers", name="Anomaly",
            marker=dict(size=11, color=PALETTE[2], symbol="x", line_width=2),
            hovertemplate="%{x|%b %d}: %{y:,.0f} tokens (anomalous)<extra></extra>",
        ))
    fig.add_hline(
        y=mean_val, line_dash="dash", line_color="#999",
        annotation_text=f"Mean: {mean_val:,.0f}",
        annotation_font_size=11,
    )
    return _style(fig, 420, title="Daily Token Consumption — Anomaly Detection (Z-Score)")


def anomaly_weekday(df: pd.DataFrame) -> go.Figure:
    """Scatter — weekday-aware anomaly detection results."""
    if df.empty:
        return _empty_fig()
    normal = df[~df["is_anomaly"]]
    anom = df[df["is_anomaly"]]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=normal["date"], y=normal["daily_tokens"],
        mode="markers", name="Normal",
        marker=dict(size=5, color=PALETTE[3]),
        hovertemplate="%{x|%b %d} (%{customdata}): %{y:,.0f} tokens<extra></extra>",
        customdata=normal["weekday_name"] if "weekday_name" in normal.columns else None,
    ))
    if not anom.empty:
        fig.add_trace(go.Scatter(
            x=anom["date"], y=anom["daily_tokens"],
            mode="markers", name="Anomaly",
            marker=dict(size=11, color=PALETTE[2], symbol="diamond", line_width=2),
            hovertemplate="%{x|%b %d}: %{y:,.0f} tokens (anomalous)<extra></extra>",
        ))
    return _style(fig, 380, title="Weekday-Aware Anomaly Detection")


# ═══════════════════════════════════════════════════════════════════════════
#  Data-quality charts
# ═══════════════════════════════════════════════════════════════════════════


def quality_bars(df: pd.DataFrame) -> go.Figure:
    """Stacked bar — valid vs invalid records per source file."""
    if df.empty:
        return _empty_fig()
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["source_file"], y=df["valid"],
        name="Valid", marker_color=PALETTE[4],
        hovertemplate="%{x}: %{y:,} valid<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        x=df["source_file"], y=df["invalid"],
        name="Invalid", marker_color=PALETTE[2],
        hovertemplate="%{x}: %{y:,} invalid<extra></extra>",
    ))
    fig.update_layout(barmode="stack")
    return _style(fig, 360, title="Record Validation by Source File")
