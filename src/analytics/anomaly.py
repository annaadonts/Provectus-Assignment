"""Anomaly detection for token consumption.

This module flags **unusual days** in the token-consumption time series.
Anomalies can indicate runaway prompts, batch jobs, team off-days, or
holidays — any deviation from "normal" that deserves investigation.

Three complementary approaches are implemented, all intentionally
simple and explainable (no black-box ML):

1. **Z-score method**
   How many standard deviations is today's total from the global mean?
   Easy to explain: "Tuesday was 3.1σ above average."
   Limitation: sensitive to the overall distribution shape.

2. **IQR (Interquartile Range) method**
   Flags values outside [Q1 − 1.5×IQR, Q3 + 1.5×IQR].
   More robust to outliers than Z-score because the median and IQR
   are not pulled by extreme values.

3. **Weekday-aware Z-score**
   Computes separate mean/std for each day of the week, then applies
   a Z-score within that day.  This avoids false positives caused by
   naturally lower weekend activity being compared against the
   weekday average.

Every result row gets a human-readable ``explanation`` column so
stakeholders can understand *why* a day was flagged without needing
to know the math.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from config.settings import ANOMALY_Z_THRESHOLD
from src.analytics.helpers import _q


# ── Shared: daily token time series ──────────────────────────────────────

def _daily_tokens() -> pd.DataFrame:
    """Fetch the daily token totals from cleaned_events."""
    df = _q("""
        SELECT
            timestamp::DATE              AS date,
            SUM(total_tokens)::BIGINT    AS daily_tokens,
            COUNT(*)                     AS event_count,
            COUNT(DISTINCT user_id)::INT AS active_users
        FROM cleaned_events
        GROUP BY date
        ORDER BY date
    """)
    if not df.empty:
        df["weekday"] = pd.to_datetime(df["date"]).dt.dayofweek  # Mon=0 … Sun=6
        df["weekday_name"] = pd.to_datetime(df["date"]).dt.strftime("%A")
    return df


# ═══════════════════════════════════════════════════════════════════════════
#  1. Z-score anomaly detection
# ═══════════════════════════════════════════════════════════════════════════
#
#  The classic approach: z = (x − μ) / σ.  A day with |z| > threshold
#  is flagged.  Default threshold is 2.5 (configurable in settings.py).


def daily_token_anomalies(
    z_threshold: float = ANOMALY_Z_THRESHOLD,
) -> pd.DataFrame:
    """Flag days where daily tokens deviate > *z_threshold* σ from mean.

    Returns
    -------
    DataFrame with columns: ``date``, ``daily_tokens``, ``event_count``,
    ``z_score``, ``is_anomaly``, ``mean``, ``std``, ``explanation``.
    """
    df = _daily_tokens()
    if df.empty:
        return df

    mean = df["daily_tokens"].mean()
    std = df["daily_tokens"].std(ddof=1)

    if std == 0 or np.isnan(std):
        df["z_score"] = 0.0
        df["is_anomaly"] = False
        df["explanation"] = "Insufficient variance for detection"
    else:
        df["z_score"] = ((df["daily_tokens"] - mean) / std).round(2)
        df["is_anomaly"] = df["z_score"].abs() > z_threshold
        df["explanation"] = df.apply(
            lambda r: _z_explain(r, mean, std, z_threshold), axis=1,
        )

    df["mean"] = round(mean)
    df["std"] = round(std)
    return df.drop(columns=["weekday", "weekday_name"], errors="ignore")


def _z_explain(row: pd.Series, mean: float, std: float, threshold: float) -> str:
    """Build a human-readable sentence for a single row."""
    z = row["z_score"]
    tokens = int(row["daily_tokens"])
    if abs(z) <= threshold:
        return "Within normal range"
    direction = "above" if z > 0 else "below"
    return (
        f"{tokens:,} tokens — {abs(z):.1f}σ {direction} the daily mean "
        f"of {mean:,.0f} (threshold: ±{threshold}σ)"
    )


# ═══════════════════════════════════════════════════════════════════════════
#  2. IQR anomaly detection
# ═══════════════════════════════════════════════════════════════════════════
#
#  Uses the interquartile range (Q3 − Q1) to set boundaries.  Values
#  outside [Q1 − k*IQR, Q3 + k*IQR] are flagged.  Default k=1.5
#  (Tukey's classic fence).  This is more robust to extreme outliers
#  than the Z-score because Q1/Q3/IQR are median-based statistics.


def daily_token_anomalies_iqr(
    k: float = 1.5,
) -> pd.DataFrame:
    """Flag days using the IQR fence method.

    Parameters
    ----------
    k : float
        Fence multiplier.  1.5 = standard outlier; 3.0 = extreme outlier.

    Returns
    -------
    DataFrame with columns: ``date``, ``daily_tokens``, ``is_anomaly``,
    ``lower_fence``, ``upper_fence``, ``explanation``.
    """
    df = _daily_tokens()
    if df.empty:
        return df

    q1 = df["daily_tokens"].quantile(0.25)
    q3 = df["daily_tokens"].quantile(0.75)
    iqr = q3 - q1
    lower = q1 - k * iqr
    upper = q3 + k * iqr

    df["is_anomaly"] = (df["daily_tokens"] < lower) | (df["daily_tokens"] > upper)
    df["lower_fence"] = round(lower)
    df["upper_fence"] = round(upper)
    df["explanation"] = df.apply(
        lambda r: _iqr_explain(r, lower, upper, q1, q3), axis=1,
    )
    return df.drop(columns=["weekday", "weekday_name"], errors="ignore")


def _iqr_explain(row: pd.Series, lower: float, upper: float,
                 q1: float, q3: float) -> str:
    tokens = int(row["daily_tokens"])
    if tokens > upper:
        return (
            f"{tokens:,} tokens exceeds upper fence ({upper:,.0f}).  "
            f"IQR range: [{q1:,.0f}, {q3:,.0f}]"
        )
    if tokens < lower:
        return (
            f"{tokens:,} tokens is below lower fence ({lower:,.0f}).  "
            f"IQR range: [{q1:,.0f}, {q3:,.0f}]"
        )
    return "Within IQR fences"


# ═══════════════════════════════════════════════════════════════════════════
#  3. Weekday-aware Z-score
# ═══════════════════════════════════════════════════════════════════════════
#
#  The global Z-score treats Monday and Sunday equally, but real usage
#  drops significantly on weekends.  A "low" Saturday might be perfectly
#  normal but gets flagged by the global method.
#
#  This approach computes mean and std *per day of week* and applies the
#  Z-score within that group.  A Saturday is only anomalous if it deviates
#  from *other* Saturdays, not from the overall mean.


def daily_token_anomalies_weekday(
    z_threshold: float = ANOMALY_Z_THRESHOLD,
) -> pd.DataFrame:
    """Flag days using a weekday-aware Z-score.

    Each day-of-week gets its own mean and std.  A Saturday is only
    compared against other Saturdays, preventing false positives from
    the natural weekday/weekend gap.

    Returns
    -------
    DataFrame with columns: ``date``, ``weekday_name``, ``daily_tokens``,
    ``weekday_mean``, ``weekday_std``, ``z_score``, ``is_anomaly``,
    ``explanation``.
    """
    df = _daily_tokens()
    if df.empty:
        return df

    stats = (
        df.groupby("weekday")["daily_tokens"]
        .agg(["mean", "std"])
        .rename(columns={"mean": "weekday_mean", "std": "weekday_std"})
    )
    df = df.merge(stats, left_on="weekday", right_index=True)

    safe_std = df["weekday_std"].replace(0, np.nan)
    df["z_score"] = ((df["daily_tokens"] - df["weekday_mean"]) / safe_std).round(2)
    df["z_score"] = df["z_score"].fillna(0.0)
    df["is_anomaly"] = df["z_score"].abs() > z_threshold

    df["explanation"] = df.apply(
        lambda r: _weekday_explain(r, z_threshold), axis=1,
    )
    df["weekday_mean"] = df["weekday_mean"].round(0)
    df["weekday_std"] = df["weekday_std"].round(0)
    return df.drop(columns=["weekday"], errors="ignore")


def _weekday_explain(row: pd.Series, threshold: float) -> str:
    z = row["z_score"]
    day = row["weekday_name"]
    tokens = int(row["daily_tokens"])
    wmean = row["weekday_mean"]
    if abs(z) <= threshold:
        return f"Normal for a {day}"
    direction = "above" if z > 0 else "below"
    return (
        f"{tokens:,} tokens — {abs(z):.1f}σ {direction} the typical "
        f"{day} average of {wmean:,.0f}"
    )


# ═══════════════════════════════════════════════════════════════════════════
#  4. Combined anomaly summary
# ═══════════════════════════════════════════════════════════════════════════
#
#  Runs all three detectors and returns only the dates flagged by at
#  least two methods (consensus approach).  This reduces false positives
#  while keeping the results explainable.


def consensus_anomalies(
    z_threshold: float = ANOMALY_Z_THRESHOLD,
    iqr_k: float = 1.5,
    min_votes: int = 2,
) -> pd.DataFrame:
    """Dates flagged by at least *min_votes* out of 3 detection methods.

    The three methods are: global Z-score, IQR fences, weekday Z-score.
    Only dates appearing in ≥ *min_votes* methods are included.

    Returns
    -------
    DataFrame with columns: ``date``, ``daily_tokens``, ``methods``,
    ``vote_count``, ``explanations``.
    """
    z_df = daily_token_anomalies(z_threshold)
    iqr_df = daily_token_anomalies_iqr(iqr_k)
    wd_df = daily_token_anomalies_weekday(z_threshold)

    if z_df.empty:
        return pd.DataFrame(columns=[
            "date", "daily_tokens", "methods", "vote_count", "explanations",
        ])

    flagged: dict = {}

    for label, src in [("z-score", z_df), ("iqr", iqr_df), ("weekday-z", wd_df)]:
        for _, row in src[src["is_anomaly"]].iterrows():
            d = row["date"]
            entry = flagged.setdefault(d, {
                "date": d,
                "daily_tokens": int(row["daily_tokens"]),
                "methods": [],
                "explanations": [],
            })
            entry["methods"].append(label)
            entry["explanations"].append(row["explanation"])

    rows = [
        {**v, "methods": ", ".join(v["methods"]),
         "vote_count": len(v["methods"]),
         "explanations": " | ".join(v["explanations"])}
        for v in flagged.values()
        if len(v["methods"]) >= min_votes
    ]

    return (
        pd.DataFrame(rows)
        .sort_values("daily_tokens", ascending=False)
        .reset_index(drop=True)
    ) if rows else pd.DataFrame(columns=[
        "date", "daily_tokens", "methods", "vote_count", "explanations",
    ])
