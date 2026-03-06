"""Generate realistic synthetic Claude Code telemetry data.

Creates ~12 000 events across 25 users over 90 days in both JSON and CSV
formats.  About 5 % of records are intentionally corrupted to exercise
the validation pipeline.

Usage:
    python scripts/generate_sample_data.py
"""

from __future__ import annotations

import csv
import json
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.settings import (
    DATA_DIR,
    LANGUAGES,
    MALFORMED_RATE,
    MODELS,
    NUM_DAYS,
    NUM_USERS,
    ROLE_WEIGHTS,
    SEED,
    TARGET_EVENTS,
    TOKEN_RANGES,
    EventType,
    ProjectType,
    UserRole,
)

ALL_EVENT_TYPES = [e.value for e in EventType]
ALL_PROJECT_TYPES = [p.value for p in ProjectType]

# ── helpers ────────────────────────────────────────────────────────────────


def _make_users(n: int) -> List[Dict[str, str]]:
    roles = list(ROLE_WEIGHTS.keys())
    weights = list(ROLE_WEIGHTS.values())
    return [
        {
            "user_id": f"user_{i + 1:03d}",
            "role": random.choices(roles, weights=weights, k=1)[0].value,
        }
        for i in range(n)
    ]


def _hour_weight(hour: int) -> float:
    """Work-hours distribution: peak 09-17, taper in morning/evening."""
    if 9 <= hour <= 17:
        return 1.0
    if 7 <= hour <= 8 or 18 <= hour <= 21:
        return 0.4
    return 0.08


def _weekday_weight(weekday: int) -> float:
    """Mon-Fri = 1.0, Sat-Sun = 0.25."""
    return 1.0 if weekday < 5 else 0.25


# ── core generator ────────────────────────────────────────────────────────


def _generate_events(
    users: List[Dict[str, str]], num_days: int, target: int
) -> List[Dict[str, Any]]:
    end_date = datetime.now(tz=timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    start_date = end_date - timedelta(days=num_days)

    events: List[Dict[str, Any]] = []
    active_sessions: Dict[str, str] = {}
    per_day = target // num_days
    hour_weights = [_hour_weight(h) for h in range(24)]

    for day_offset in range(num_days):
        day = start_date + timedelta(days=day_offset)
        day_target = max(1, int(per_day * _weekday_weight(day.weekday())
                                * random.uniform(0.7, 1.3)))

        for _ in range(day_target):
            user = random.choice(users)
            uid = user["user_id"]
            hour = random.choices(range(24), weights=hour_weights, k=1)[0]
            ts = day.replace(
                hour=hour,
                minute=random.randint(0, 59),
                second=random.randint(0, 59),
            )

            if uid not in active_sessions or random.random() < 0.30:
                active_sessions[uid] = f"sess_{uuid.uuid4().hex[:12]}"

            event_type = random.choice(ALL_EVENT_TYPES)
            tr = TOKEN_RANGES.get(event_type, (100, 500, 100, 1000))
            inp = random.randint(tr[0], tr[1])
            out = random.randint(tr[2], tr[3])

            events.append({
                "event_id": f"evt_{uuid.uuid4().hex[:16]}",
                "timestamp": ts.isoformat(),
                "event_type": event_type,
                "user_id": uid,
                "role": user["role"],
                "session_id": active_sessions[uid],
                "project_type": random.choice(ALL_PROJECT_TYPES),
                "model": random.choice(MODELS),
                "input_tokens": inp,
                "output_tokens": out,
                "total_tokens": inp + out,
                "duration_ms": round(random.uniform(200, 15_000), 1),
                "language": random.choice(LANGUAGES),
                "is_error": random.random() < 0.03,
                "metadata": json.dumps({
                    "os": random.choice(["macos", "linux", "windows"]),
                    "editor": random.choice(["cursor", "vscode", "neovim"]),
                }),
            })

    return events


# ── corruption ────────────────────────────────────────────────────────────

_CORRUPTIONS = [
    lambda e: {**e, "timestamp": "not-a-date"},
    lambda e: {**e, "event_type": ""},
    lambda e: {**e, "input_tokens": "lots"},
    lambda e: {k: v for k, v in e.items() if k != "user_id"},
    lambda e: {**e, "total_tokens": -999},
    lambda e: {**e, "session_id": None, "event_type": None},
]


def _corrupt(events: List[Dict[str, Any]], rate: float) -> int:
    count = 0
    for i in range(len(events)):
        if random.random() < rate:
            events[i] = random.choice(_CORRUPTIONS)(events[i])
            events[i]["_malformed"] = True
            count += 1
    return count


# ── writers ───────────────────────────────────────────────────────────────


def _write_json(events: List[Dict[str, Any]], path: Path) -> None:
    with open(path, "w") as fh:
        json.dump(events, fh, indent=2, default=str)
    print(f"  JSON  -> {path.name}  ({len(events):,} events)")


def _write_csv(events: List[Dict[str, Any]], path: Path) -> None:
    if not events:
        return
    fieldnames: List[str] = []
    for e in events:
        for k in e:
            if k not in fieldnames:
                fieldnames.append(k)
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(events)
    print(f"  CSV   -> {path.name}  ({len(events):,} events)")


# ── main ──────────────────────────────────────────────────────────────────


def main() -> None:
    random.seed(SEED)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("1. Generating users...")
    users = _make_users(NUM_USERS)
    users_path = DATA_DIR / "users.json"
    with open(users_path, "w") as fh:
        json.dump(users, fh, indent=2)
    print(f"   {len(users)} user profiles -> {users_path.name}")

    print(f"2. Generating ~{TARGET_EVENTS:,} events over {NUM_DAYS} days...")
    events = _generate_events(users, NUM_DAYS, TARGET_EVENTS)
    random.shuffle(events)
    print(f"   Produced {len(events):,} events")

    print(f"3. Corrupting ~{MALFORMED_RATE:.0%} of records...")
    n_corrupt = _corrupt(events, MALFORMED_RATE)
    print(f"   Corrupted {n_corrupt:,} records")

    print("4. Writing output files...")
    mid = len(events) // 2
    _write_json(events[:mid], DATA_DIR / "telemetry_batch_1.json")
    _write_csv(events[mid:], DATA_DIR / "telemetry_batch_2.csv")

    print(f"\nDone.  {len(events):,} total events, {n_corrupt:,} malformed.")


if __name__ == "__main__":
    main()
