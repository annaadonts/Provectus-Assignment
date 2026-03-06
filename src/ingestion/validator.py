"""Validate raw telemetry records against the expected schema.

Design choices driven by the actual dataset analysis
(see data-profiling results in the conversation):

  Six known corruption patterns
  ─────────────────────────────
  1. timestamp = "not-a-date"               → unparseable
  2. event_type = "" or None                 → required field empty
  3. input_tokens = "lots"                   → non-numeric token value
  4. user_id missing entirely (key absent)   → required field absent
  5. total_tokens = -999                     → negative sentinel value
  6. session_id = None AND event_type = None → double null

The validator produces a **flat list of human-readable rejection reasons**
per record (one string per violated rule) instead of a raw Pydantic
traceback.  This makes the rejection log actionable.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

logger = logging.getLogger(__name__)


# ── Validation result ─────────────────────────────────────────────────────

class Validated(NamedTuple):
    is_valid: bool
    cleaned: Dict[str, Any]      # coerced record (even if invalid)
    reasons: List[str]           # empty when valid


# Required fields — must be present and non-empty
_REQUIRED_STR = ("event_id", "timestamp", "event_type", "user_id", "session_id")

# Fields that must parse to int
_INT_FIELDS = ("input_tokens", "output_tokens", "total_tokens")


# ── Type coercion (CSV arrives as all-strings) ────────────────────────────


def _coerce(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Best-effort type coercion. Mutates nothing — returns a new dict."""
    out = dict(raw)

    for field in _INT_FIELDS:
        val = out.get(field)
        if isinstance(val, str):
            try:
                out[field] = int(val)
            except (ValueError, TypeError):
                pass  # leave as-is; validation will catch it

    if isinstance(out.get("duration_ms"), str):
        try:
            out["duration_ms"] = float(out["duration_ms"])
        except (ValueError, TypeError):
            pass

    if isinstance(out.get("is_error"), str):
        out["is_error"] = out["is_error"].strip().lower() in ("true", "1", "yes")

    if isinstance(out.get("metadata"), str):
        try:
            out["metadata"] = json.loads(out["metadata"])
        except (json.JSONDecodeError, TypeError):
            out["metadata"] = None

    return out


# ── Per-field validation rules ────────────────────────────────────────────


def validate_record(raw: Dict[str, Any]) -> Validated:
    """Validate one raw dict.  Returns a ``Validated`` named-tuple."""
    rec = _coerce(raw)
    reasons: List[str] = []

    # 1. Required string fields
    for field in _REQUIRED_STR:
        val = rec.get(field)
        if val is None:
            reasons.append(f"{field}: missing (key absent)")
        elif not isinstance(val, str) or not val.strip():
            reasons.append(f"{field}: empty or null (got {val!r})")

    # 2. Timestamp parseability
    ts = rec.get("timestamp")
    if isinstance(ts, str) and ts.strip():
        try:
            datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            reasons.append(f"timestamp: unparseable value {ts!r}")

    # 3. Token fields must be ints >= 0
    for field in _INT_FIELDS:
        val = rec.get(field)
        if val is None:
            continue  # optional — will default to 0 in normalisation
        if not isinstance(val, (int, float)):
            reasons.append(f"{field}: non-numeric value {val!r}")
        elif val < 0:
            reasons.append(f"{field}: negative value {val}")

    # 4. duration_ms should be numeric
    dur = rec.get("duration_ms")
    if dur is not None and not isinstance(dur, (int, float)):
        reasons.append(f"duration_ms: non-numeric value {dur!r}")

    return Validated(
        is_valid=len(reasons) == 0,
        cleaned=rec,
        reasons=reasons,
    )


# ── Batch API ─────────────────────────────────────────────────────────────

ValidRecord = Tuple[str, Dict[str, Any], Dict[str, Any]]   # (source, raw, coerced)
InvalidRecord = Tuple[str, Dict[str, Any], List[str]]       # (source, raw, reasons)


def validate_batch(
    records: List[Tuple[str, Dict[str, Any]]],
) -> Tuple[List[ValidRecord], List[InvalidRecord]]:
    """Split ``(source, raw)`` pairs into valid and invalid buckets.

    Valid records carry the coerced dict (types already fixed).
    Invalid records carry the flat list of rejection reasons.
    """
    valid: List[ValidRecord] = []
    invalid: List[InvalidRecord] = []

    for source, raw in records:
        result = validate_record(raw)
        if result.is_valid:
            valid.append((source, raw, result.cleaned))
        else:
            invalid.append((source, raw, result.reasons))

    total = len(valid) + len(invalid)
    logger.info(
        "Validation: %d valid, %d invalid (%.1f%% pass rate)",
        len(valid), len(invalid),
        100.0 * len(valid) / max(total, 1),
    )
    return valid, invalid
