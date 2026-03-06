"""Read raw telemetry from JSON/CSV and the user reference table.

Design choices driven by the actual dataset analysis:
  - JSON batch is a standard array; CSV uses DictReader.
  - The ``_malformed`` column is a data-generation artifact and is
    stripped on read so downstream code never sees it.
  - Column names are defensively normalised to snake_case.
  - ``users.json`` is loaded via a dedicated function (it is a
    reference table, not a telemetry file).
"""

from __future__ import annotations

import csv
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

logger = logging.getLogger(__name__)

# Fields that are generator artefacts, not part of the real schema.
_DROP_FIELDS = {"_malformed"}


# ── column-name normalisation ─────────────────────────────────────────────

_SNAKE_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def _to_snake(name: str) -> str:
    """Convert an arbitrary header to snake_case.

    Already-snake names pass through unchanged.
    """
    name = name.strip()
    name = _SNAKE_RE.sub("_", name)
    name = name.replace("-", "_").replace(" ", "_")
    return name.lower()


def _clean_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Normalise keys to snake_case and drop artefact columns."""
    return {
        _to_snake(k): v
        for k, v in raw.items()
        if k not in _DROP_FIELDS
    }


# ── file readers ──────────────────────────────────────────────────────────


def read_json(path: Path) -> List[Dict[str, Any]]:
    """Parse a JSON file (array or JSON-lines)."""
    logger.info("Reading JSON: %s", path.name)
    try:
        text = path.read_text(encoding="utf-8")
    except Exception:
        logger.exception("Cannot open %s", path)
        return []

    # Try standard JSON array first
    try:
        data = json.loads(text)
        if isinstance(data, list):
            logger.info("  %d records (array)", len(data))
            return [_clean_record(r) for r in data if isinstance(r, dict)]
        if isinstance(data, dict):
            return [_clean_record(data)]
    except json.JSONDecodeError:
        pass

    # Fall back to JSON-lines
    records: List[Dict[str, Any]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            records.append(_clean_record(json.loads(line)))
        except json.JSONDecodeError:
            logger.warning("  bad JSON at %s:%d — skipped", path.name, lineno)
    logger.info("  %d records (jsonl)", len(records))
    return records


def read_csv(path: Path) -> List[Dict[str, Any]]:
    """Parse a CSV into a list of dicts with cleaned keys."""
    logger.info("Reading CSV: %s", path.name)
    records: List[Dict[str, Any]] = []
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                records.append(_clean_record(row))
    except Exception:
        logger.exception("Cannot open %s", path)
        return []
    logger.info("  %d records", len(records))
    return records


# ── batch loader ──────────────────────────────────────────────────────────


def read_all_telemetry(
    data_dir: Path,
) -> List[Tuple[str, Dict[str, Any]]]:
    """Load every JSON/CSV telemetry file in *data_dir*.

    Returns ``[(source_filename, record_dict), ...]``.
    Skips ``users.json`` (reference table — use ``read_users`` instead).
    """
    results: List[Tuple[str, Dict[str, Any]]] = []
    for path in sorted(data_dir.iterdir()):
        if path.name == "users.json" or path.suffix not in (".json", ".csv"):
            continue
        loader = read_json if path.suffix == ".json" else read_csv
        for rec in loader(path):
            results.append((path.name, rec))
    logger.info("Total raw telemetry records: %d", len(results))
    return results


def read_users(data_dir: Path) -> Dict[str, str]:
    """Load the ``users.json`` reference table.

    Returns ``{user_id: role}`` mapping.
    """
    path = data_dir / "users.json"
    if not path.exists():
        logger.warning("users.json not found in %s", data_dir)
        return {}
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    mapping = {u["user_id"]: u["role"] for u in data}
    logger.info("Loaded %d user profiles from users.json", len(mapping))
    return mapping
