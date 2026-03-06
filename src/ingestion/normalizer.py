"""Normalise validated telemetry events into the canonical cleaned form.

Key decisions based on the actual dataset analysis:
  - ``total_tokens`` is ALWAYS recomputed as ``input_tokens + output_tokens``.
    The raw value is untrusted (the -999 sentinel proves the source is
    unreliable).
  - ``role`` is DROPPED from the event output.  It belongs on the
    ``users`` reference table, not on the fact row.  Even though the raw
    data denormalises it, the authoritative source is ``users.json``.
  - Event-type / role / project-type aliases are resolved defensively,
    even though the current data uses canonical labels throughout.
  - ``metadata`` is stored as a parsed dict (JSON column in DuckDB).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from config.settings import EventType, ProjectType, UserRole

logger = logging.getLogger(__name__)

_VALID_EVENT_TYPES = {e.value for e in EventType}
_VALID_ROLES = {r.value for r in UserRole}
_VALID_PROJECT_TYPES = {p.value for p in ProjectType}

_EVENT_ALIASES: Dict[str, str] = {
    "code_gen": "code_generation",
    "codegen": "code_generation",
    "generation": "code_generation",
    "edit": "code_edit",
    "code-edit": "code_edit",
    "review": "code_review",
    "test": "test_generation",
    "tests": "test_generation",
    "doc": "documentation",
    "docs": "documentation",
    "bug": "debug",
    "debugging": "debug",
}

_ROLE_ALIASES: Dict[str, str] = {
    "jr": "junior_dev",
    "junior": "junior_dev",
    "sr": "senior_dev",
    "senior": "senior_dev",
    "lead": "tech_lead",
}


def _snake(val: str) -> str:
    return val.strip().lower().replace(" ", "_").replace("-", "_")


# ── individual normalisation functions ────────────────────────────────────


def normalize_timestamp(raw: str) -> datetime:
    """Parse ISO-8601 string to timezone-aware UTC datetime."""
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def normalize_event_type(raw: str) -> str:
    v = _snake(raw)
    if v in _VALID_EVENT_TYPES:
        return v
    return _EVENT_ALIASES.get(v, v)


def normalize_role(raw: str) -> str:
    v = _snake(raw)
    if v in _VALID_ROLES:
        return v
    return _ROLE_ALIASES.get(v, v)


def normalize_project_type(raw: str) -> str:
    v = _snake(raw)
    return v if v in _VALID_PROJECT_TYPES else v


# ── record-level normalisation ────────────────────────────────────────────


def normalize_event(coerced: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a coerced (validator-output) dict into the cleaned schema.

    The ``role`` field is intentionally excluded — it comes from the
    ``users`` dimension table at query time.
    """
    inp = max(int(coerced.get("input_tokens", 0) or 0), 0)
    out = max(int(coerced.get("output_tokens", 0) or 0), 0)

    return {
        "event_id":     coerced["event_id"],
        "timestamp":    normalize_timestamp(coerced["timestamp"]),
        "event_type":   normalize_event_type(coerced["event_type"]),
        "user_id":      coerced["user_id"],
        "session_id":   coerced["session_id"],
        "project_type": normalize_project_type(
            coerced.get("project_type", "") or ""
        ),
        "model":        (coerced.get("model") or "").strip(),
        "input_tokens": inp,
        "output_tokens": out,
        "total_tokens": inp + out,              # always recomputed
        "duration_ms":  max(float(coerced.get("duration_ms", 0) or 0), 0.0),
        "language":     (coerced.get("language") or "").strip().lower(),
        "is_error":     bool(coerced.get("is_error", False)),
        "metadata":     coerced.get("metadata") if isinstance(
            coerced.get("metadata"), dict
        ) else None,
    }


def normalize_batch(
    valid_records: List[Tuple[str, Dict[str, Any], Dict[str, Any]]],
) -> Tuple[
    List[Tuple[str, Dict[str, Any], Dict[str, Any]]],
    List[Tuple[str, Dict[str, Any], List[str]]],
]:
    """Normalise every validated record.

    Returns ``(normalised, failed)`` — failed records carry the
    exception message so they can be logged alongside validation
    rejections.
    """
    normalised: List[Tuple[str, Dict[str, Any], Dict[str, Any]]] = []
    failed: List[Tuple[str, Dict[str, Any], List[str]]] = []

    for source, raw, coerced in valid_records:
        try:
            clean = normalize_event(coerced)
            normalised.append((source, raw, clean))
        except Exception as exc:
            logger.warning(
                "Normalisation failed for %s: %s",
                coerced.get("event_id", "?"), exc,
            )
            failed.append((source, raw, [f"normalisation error: {exc}"]))

    logger.info(
        "Normalised %d / %d records (%d failed)",
        len(normalised), len(valid_records), len(failed),
    )
    return normalised, failed
