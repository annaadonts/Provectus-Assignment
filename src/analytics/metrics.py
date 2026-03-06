"""Re-export facade for the analytics layer.

The dashboard imports ``from src.analytics import metrics`` and calls
``metrics.kpi_summary()``, ``metrics.token_trend_by_role()``, etc.

To keep that contract stable while the implementation is split across
focused modules, this file re-exports every public function from:

- ``token_metrics``  — token consumption queries
- ``usage_metrics``  — temporal and feature-usage patterns
- ``session_metrics`` — session-level analytics
- ``anomaly``        — anomaly detection (Z-score, IQR, weekday-aware)
- ``summary``        — KPI roll-ups, role summaries, data quality

Import directly from a submodule when you only need one domain::

    from src.analytics.anomaly import consensus_anomalies

Or keep using the facade for convenience::

    from src.analytics import metrics
    metrics.consensus_anomalies()
"""

from __future__ import annotations

# ── Token metrics ────────────────────────────────────────────────────────
from src.analytics.token_metrics import (  # noqa: F401
    token_efficiency_by_model,
    token_trend_by_role,
    tokens_by_event_type,
    tokens_by_project_type,
    total_tokens_over_time,
)

# ── Usage metrics ────────────────────────────────────────────────────────
from src.analytics.usage_metrics import (  # noqa: F401
    daily_active_users,
    event_type_distribution,
    hourly_weekday_heatmap,
    peak_usage_hours,
    weekly_summary,
)

# ── Session metrics ──────────────────────────────────────────────────────
from src.analytics.session_metrics import (  # noqa: F401
    avg_tokens_per_session_by_role,
    longest_sessions,
    session_duration_distribution,
    session_summary_stats,
    sessions_per_day,
    sessions_per_user,
)

# ── Anomaly detection ────────────────────────────────────────────────────
from src.analytics.anomaly import (  # noqa: F401
    consensus_anomalies,
    daily_token_anomalies,
    daily_token_anomalies_iqr,
    daily_token_anomalies_weekday,
)

# ── Summary / KPI / data quality ─────────────────────────────────────────
from src.analytics.summary import (  # noqa: F401
    data_quality_stats,
    kpi_summary,
    raw_event_sample,
    role_summary,
    top_users_by_tokens,
)
