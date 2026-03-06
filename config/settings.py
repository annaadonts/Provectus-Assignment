"""Central configuration for the Claude Code Usage Analytics Platform.

All paths, enums, and tunables live here so every other module
imports from one place.
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = PROJECT_ROOT / "analytics.duckdb"
LOG_DIR = PROJECT_ROOT / "logs"

# ── Domain enums ───────────────────────────────────────────────────────────────


class EventType(str, Enum):
    CODE_GENERATION = "code_generation"
    CODE_EDIT = "code_edit"
    CHAT = "chat"
    DEBUG = "debug"
    FILE_READ = "file_read"
    FILE_WRITE = "file_write"
    REFACTOR = "refactor"
    TEST_GENERATION = "test_generation"
    DOCUMENTATION = "documentation"
    CODE_REVIEW = "code_review"


class UserRole(str, Enum):
    INTERN = "intern"
    JUNIOR_DEV = "junior_dev"
    SENIOR_DEV = "senior_dev"
    TECH_LEAD = "tech_lead"
    MANAGER = "manager"


class ProjectType(str, Enum):
    WEB_APP = "web_app"
    DATA_PIPELINE = "data_pipeline"
    ML_MODEL = "ml_model"
    API_SERVICE = "api_service"
    MOBILE_APP = "mobile_app"


# ── Token ranges per event type (in_min, in_max, out_min, out_max) ─────────

TOKEN_RANGES = {
    EventType.CODE_GENERATION: (200, 1500, 300, 4000),
    EventType.CODE_EDIT:       (150, 1000, 100, 2000),
    EventType.CHAT:            ( 50,  500, 100, 1500),
    EventType.DEBUG:           (300, 2000, 200, 3000),
    EventType.FILE_READ:       ( 50,  200,  50,  300),
    EventType.FILE_WRITE:      (100,  500, 100,  800),
    EventType.REFACTOR:        (400, 1800, 300, 3500),
    EventType.TEST_GENERATION: (200, 1200, 250, 3000),
    EventType.DOCUMENTATION:   (100,  800, 200, 2500),
    EventType.CODE_REVIEW:     (300, 1500, 150, 2000),
}

# ── Role usage probabilities (higher = more events generated) ──────────────

ROLE_WEIGHTS = {
    UserRole.INTERN:     0.30,
    UserRole.JUNIOR_DEV: 0.25,
    UserRole.SENIOR_DEV: 0.20,
    UserRole.TECH_LEAD:  0.15,
    UserRole.MANAGER:    0.10,
}

# ── Models available in telemetry ──────────────────────────────────────────

MODELS = ["claude-3.5-sonnet", "claude-3-opus", "claude-3-haiku", "claude-3.5-haiku"]

# ── Programming languages ─────────────────────────────────────────────────

LANGUAGES = [
    "python", "typescript", "javascript", "java", "go",
    "rust", "sql", "bash", "markdown", "yaml",
]

# ── Data generation tunables ──────────────────────────────────────────────

NUM_USERS = 25
NUM_DAYS = 90
TARGET_EVENTS = 12_000
MALFORMED_RATE = 0.05
SEED = 42

# ── Analytics ─────────────────────────────────────────────────────────────

ANOMALY_Z_THRESHOLD = 2.5

# ── Logging ───────────────────────────────────────────────────────────────

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_LEVEL = "INFO"
