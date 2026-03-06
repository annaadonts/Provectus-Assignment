"""Smoke-test every public function in the analytics layer.

Verifies that:
  - Every function runs without error
  - Every function returns the expected type (DataFrame or dict)
  - DataFrames have the expected columns
  - DataFrames are non-empty (we have data in the DB)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.storage.database import get_connection, close as close_db

passed = 0
failed = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}  {detail}")


def main() -> None:
    get_connection()

    from src.analytics import metrics

    # ── Token metrics ────────────────────────────────────────────────────

    print("\n=== Token Metrics ===")

    df = metrics.total_tokens_over_time()
    check("total_tokens_over_time returns DataFrame", isinstance(df, pd.DataFrame))
    check("total_tokens_over_time has rows", len(df) > 0)
    check("total_tokens_over_time columns",
          set(df.columns) >= {"date", "total_tokens", "event_count"})

    df = metrics.token_trend_by_role()
    check("token_trend_by_role returns DataFrame", isinstance(df, pd.DataFrame))
    check("token_trend_by_role has rows", len(df) > 0)
    check("token_trend_by_role columns",
          set(df.columns) >= {"date", "role", "total_tokens"})

    df = metrics.tokens_by_project_type()
    check("tokens_by_project_type returns DataFrame", isinstance(df, pd.DataFrame))
    check("tokens_by_project_type has rows", len(df) > 0)
    check("tokens_by_project_type columns",
          set(df.columns) >= {"project_type", "total_tokens"})

    df = metrics.tokens_by_event_type()
    check("tokens_by_event_type returns DataFrame", isinstance(df, pd.DataFrame))
    check("tokens_by_event_type has rows", len(df) > 0)
    check("tokens_by_event_type columns",
          set(df.columns) >= {"event_type", "total_tokens", "avg_tokens"})

    df = metrics.token_efficiency_by_model()
    check("token_efficiency_by_model returns DataFrame", isinstance(df, pd.DataFrame))
    check("token_efficiency_by_model has rows", len(df) > 0)
    check("token_efficiency_by_model columns",
          set(df.columns) >= {"model", "avg_total_tokens"})

    # ── Usage metrics ────────────────────────────────────────────────────

    print("\n=== Usage Metrics ===")

    df = metrics.hourly_weekday_heatmap()
    check("hourly_weekday_heatmap returns DataFrame", isinstance(df, pd.DataFrame))
    check("hourly_weekday_heatmap has rows", len(df) > 0)
    check("hourly_weekday_heatmap columns",
          set(df.columns) >= {"weekday", "hour", "event_count"})

    df = metrics.peak_usage_hours()
    check("peak_usage_hours returns DataFrame", isinstance(df, pd.DataFrame))
    check("peak_usage_hours has rows", len(df) > 0)
    check("peak_usage_hours columns",
          set(df.columns) >= {"hour", "event_count", "pct_of_total"})

    df = metrics.event_type_distribution()
    check("event_type_distribution returns DataFrame", isinstance(df, pd.DataFrame))
    check("event_type_distribution has rows", len(df) > 0)
    check("event_type_distribution columns",
          set(df.columns) >= {"event_type", "count"})

    df = metrics.daily_active_users()
    check("daily_active_users returns DataFrame", isinstance(df, pd.DataFrame))
    check("daily_active_users has rows", len(df) > 0)
    check("daily_active_users columns",
          set(df.columns) >= {"date", "active_users"})

    df = metrics.weekly_summary()
    check("weekly_summary returns DataFrame", isinstance(df, pd.DataFrame))
    check("weekly_summary has rows", len(df) > 0)
    check("weekly_summary columns",
          set(df.columns) >= {"week_start", "event_count", "total_tokens"})

    # ── Session metrics ──────────────────────────────────────────────────

    print("\n=== Session Metrics ===")

    df = metrics.sessions_per_user()
    check("sessions_per_user returns DataFrame", isinstance(df, pd.DataFrame))
    check("sessions_per_user has rows", len(df) > 0)
    check("sessions_per_user columns",
          set(df.columns) >= {"user_id", "role", "session_count"})

    df = metrics.sessions_per_day()
    check("sessions_per_day returns DataFrame", isinstance(df, pd.DataFrame))
    check("sessions_per_day has rows", len(df) > 0)
    check("sessions_per_day columns",
          set(df.columns) >= {"date", "session_count"})

    df = metrics.session_duration_distribution()
    check("session_duration_distribution returns DataFrame", isinstance(df, pd.DataFrame))
    check("session_duration_distribution has rows", len(df) > 0)
    check("session_duration_distribution columns",
          "duration_minutes" in df.columns)

    df = metrics.avg_tokens_per_session_by_role()
    check("avg_tokens_per_session_by_role returns DataFrame", isinstance(df, pd.DataFrame))
    check("avg_tokens_per_session_by_role has rows", len(df) > 0)
    check("avg_tokens_per_session_by_role columns",
          set(df.columns) >= {"role", "avg_tokens"})

    df = metrics.longest_sessions()
    check("longest_sessions returns DataFrame", isinstance(df, pd.DataFrame))
    check("longest_sessions has rows", len(df) > 0)
    check("longest_sessions columns",
          set(df.columns) >= {"session_id", "duration_minutes"})

    df = metrics.session_summary_stats()
    check("session_summary_stats returns DataFrame", isinstance(df, pd.DataFrame))
    check("session_summary_stats has rows", len(df) == 1)
    check("session_summary_stats columns",
          set(df.columns) >= {"avg_duration", "median_duration", "p95_duration"})

    # ── Anomaly detection ────────────────────────────────────────────────

    print("\n=== Anomaly Detection ===")

    df = metrics.daily_token_anomalies()
    check("daily_token_anomalies returns DataFrame", isinstance(df, pd.DataFrame))
    check("daily_token_anomalies has rows", len(df) > 0)
    check("daily_token_anomalies columns",
          set(df.columns) >= {"date", "daily_tokens", "z_score", "is_anomaly", "explanation"})

    df = metrics.daily_token_anomalies_iqr()
    check("daily_token_anomalies_iqr returns DataFrame", isinstance(df, pd.DataFrame))
    check("daily_token_anomalies_iqr has rows", len(df) > 0)
    check("daily_token_anomalies_iqr columns",
          set(df.columns) >= {"date", "daily_tokens", "is_anomaly", "lower_fence", "upper_fence"})

    df = metrics.daily_token_anomalies_weekday()
    check("daily_token_anomalies_weekday returns DataFrame", isinstance(df, pd.DataFrame))
    check("daily_token_anomalies_weekday has rows", len(df) > 0)
    check("daily_token_anomalies_weekday columns",
          set(df.columns) >= {"date", "weekday_name", "z_score", "is_anomaly"})

    df = metrics.consensus_anomalies()
    check("consensus_anomalies returns DataFrame", isinstance(df, pd.DataFrame))
    check("consensus_anomalies columns",
          set(df.columns) >= {"date", "daily_tokens", "methods", "vote_count"})

    # ── Summary / KPI ────────────────────────────────────────────────────

    print("\n=== Summary / KPI ===")

    kpi = metrics.kpi_summary()
    check("kpi_summary returns dict", isinstance(kpi, dict))
    check("kpi_summary has expected keys",
          set(kpi.keys()) >= {"total_events", "unique_users", "total_tokens",
                              "total_sessions", "data_quality_pct"})
    check("kpi_summary total_events > 0", kpi["total_events"] > 0)

    df = metrics.role_summary()
    check("role_summary returns DataFrame", isinstance(df, pd.DataFrame))
    check("role_summary has rows", len(df) > 0)
    check("role_summary columns",
          set(df.columns) >= {"role", "user_count", "total_tokens"})

    df = metrics.top_users_by_tokens()
    check("top_users_by_tokens returns DataFrame", isinstance(df, pd.DataFrame))
    check("top_users_by_tokens has rows", len(df) > 0)

    df = metrics.data_quality_stats()
    check("data_quality_stats returns DataFrame", isinstance(df, pd.DataFrame))
    check("data_quality_stats has rows", len(df) > 0)
    check("data_quality_stats columns",
          set(df.columns) >= {"source_file", "total", "valid", "pass_rate"})

    df = metrics.raw_event_sample(limit=5)
    check("raw_event_sample returns DataFrame", isinstance(df, pd.DataFrame))
    check("raw_event_sample has rows", len(df) > 0)

    # ── Filter compatibility ─────────────────────────────────────────────

    print("\n=== Filter Compatibility ===")

    from datetime import date
    d1, d2 = date(2025, 1, 1), date(2025, 12, 31)

    df = metrics.total_tokens_over_time(date_from=d1, date_to=d2, roles=["intern"])
    check("total_tokens_over_time with filters", isinstance(df, pd.DataFrame))

    df = metrics.token_trend_by_role(date_from=d1, date_to=d2, project_types=["web_app"])
    check("token_trend_by_role with filters", isinstance(df, pd.DataFrame))

    df = metrics.hourly_weekday_heatmap(event_types=["code_generation"])
    check("hourly_weekday_heatmap with filters", isinstance(df, pd.DataFrame))

    df = metrics.sessions_per_user(roles=["senior_dev"])
    check("sessions_per_user with filters", isinstance(df, pd.DataFrame))

    # ── Done ─────────────────────────────────────────────────────────────

    close_db()

    print(f"\n{'='*60}")
    print(f"  {passed} passed, {failed} failed  ({passed + failed} total)")
    print(f"{'='*60}")

    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
