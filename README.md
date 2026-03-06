# Claude Code Usage Analytics Platform

An end-to-end analytics platform that ingests raw Claude Code telemetry
(JSON/CSV), validates and cleans it through a six-stage ETL pipeline,
stores it in DuckDB, and surfaces interactive insights through a
Streamlit dashboard — token consumption, usage patterns, session
behaviour, anomaly detection, and data quality.

Built as a production-style internship assignment demonstrating data
engineering fundamentals: schema design, data validation, modular
architecture, and clear analytical storytelling.

---

## Quick Start

```bash
# 1. Clone and install
pip install -r requirements.txt

# 2. Generate sample telemetry (~9,200 events, 25 users, 90 days)
python scripts/generate_sample_data.py

# 3. Run the ETL pipeline
python scripts/run_pipeline.py --fresh

# 4. Launch the dashboard
streamlit run src/dashboard/app.py
```

The dashboard opens at **http://localhost:8501**.

---

## Architecture

```
 data/*.json, data/*.csv          Raw telemetry files
          │
          ▼
 ┌─────────────────────┐
 │   src/ingestion/     │          Read → Deduplicate → Validate → Normalise
 │   reader.py          │          Pydantic-based validation, snake_case
 │   validator.py       │          normalisation, per-field rejection reasons,
 │   normalizer.py      │          total_tokens recomputation
 └────────┬────────────┘
          │
          ▼
 ┌─────────────────────┐
 │   src/storage/       │          DuckDB: 5 tables, 6 indexes
 │   database.py        │          Batch inserts via pandas DataFrames
 │   schema.py          │          NOT NULL constraints on critical fields
 └────────┬────────────┘
          │
          ▼
 ┌─────────────────────┐
 │   src/analytics/     │          25+ SQL-backed query functions
 │   token_metrics.py   │          Split into focused modules:
 │   usage_metrics.py   │          tokens, usage, sessions, anomalies,
 │   session_metrics.py │          summaries — re-exported via metrics.py
 │   anomaly.py         │
 │   summary.py         │
 └────────┬────────────┘
          │
          ▼
 ┌─────────────────────┐
 │   src/dashboard/     │          Streamlit + Plotly, 5 tabs
 │   app.py             │          @st.cache_data for performance
 │   charts.py          │          15 chart builders with empty-state handling
 │   components.py      │          KPI cards, sidebar, auto-generated insights
 └─────────────────────┘
```

---

## Folder Structure

```
claude-code-analytics/
├── config/
│   └── settings.py                  Central paths, enums, tunables
├── data/
│   ├── telemetry_batch_1.json       4,601 events (JSON array)
│   ├── telemetry_batch_2.csv        4,601 events (CSV)
│   └── users.json                   25 user profiles with roles
├── scripts/
│   ├── generate_sample_data.py      Synthetic data generator
│   └── run_pipeline.py              Six-stage ETL orchestrator
├── src/
│   ├── ingestion/
│   │   ├── reader.py                JSON/CSV readers, _malformed cleanup
│   │   ├── validator.py             Per-field validation with reasons
│   │   └── normalizer.py            Timestamp, enum, token normalisation
│   ├── storage/
│   │   ├── database.py              DuckDB singleton + transaction mgr
│   │   └── schema.py                DDL for 5 tables + 6 indexes
│   ├── analytics/
│   │   ├── helpers.py               Filter builder (_where) + query runner
│   │   ├── token_metrics.py         Token consumption queries (5 functions)
│   │   ├── usage_metrics.py         Temporal / feature-usage patterns (5)
│   │   ├── session_metrics.py       Session-level analytics (6)
│   │   ├── anomaly.py               Z-score, IQR, weekday-aware + consensus (4)
│   │   ├── summary.py               KPI roll-ups, data quality (5)
│   │   └── metrics.py               Re-export facade for stable imports
│   └── dashboard/
│       ├── app.py                   Streamlit entry point (5 tabs)
│       ├── charts.py                15 Plotly chart builders
│       └── components.py            KPI cards, sidebar, Key Insights
├── tests/
│   ├── test_pipeline.py             38 assertions — schema, nulls, integrity
│   └── test_analytics.py            76 assertions — every metric function
├── logs/
│   ├── pipeline.log                 ETL run log
│   └── rejected_rows.csv            Per-record rejection reasons
├── requirements.txt
├── README.md
├── LLM_USAGE_LOG.md
└── INSIGHTS_PRESENTATION.md
```

---

## How to Run the ETL Pipeline

The pipeline runs in six sequential stages. All steps are orchestrated
by `scripts/run_pipeline.py`.

```bash
# Incremental (appends to existing tables)
python scripts/run_pipeline.py

# Fresh (drops and recreates all tables)
python scripts/run_pipeline.py --fresh
```

### Pipeline stages

| # | Stage | What it does |
|---|-------|-------------|
| 1 | **Read** | Loads JSON arrays, JSON-lines, and CSV files from `data/`. Drops the `_malformed` generator artifact. Normalises column names to snake_case. |
| 2 | **Deduplicate** | Removes records with duplicate `event_id` (keeps first seen). |
| 3 | **Validate** | Checks every record against field-level rules: required fields, parseable timestamps, numeric token values, non-negative totals. Returns per-field rejection reasons. |
| 4 | **Normalise** | Parses timestamps to UTC, resolves event-type aliases, recalculates `total_tokens = input_tokens + output_tokens` (raw column is untrusted), drops `role` from events (sourced from `users.json` instead). |
| 5 | **Store** | Batch-inserts into `raw_events` (all records) and `cleaned_events` (valid only) via pandas DataFrames. Writes `logs/rejected_rows.csv` with actionable reasons. |
| 6 | **Aggregate** | Pure-SQL `INSERT ... SELECT` computes three derived tables: `sessions`, `users`, `daily_aggregates`. |

### Pipeline output (typical run)

```
records read               9,202
duplicates dropped             0
passed validation          8,759
rejected (invalid)           443   (95.2% pass rate)
normalised                 8,759
sessions                   2,770
users                         25
daily_aggregates           6,401
```

---

## How to Launch the Dashboard

```bash
streamlit run src/dashboard/app.py
```

### Dashboard tabs

| Tab | Purpose | Key charts |
|-----|---------|-----------|
| **Overview** | KPI cards, Key Insights (auto-generated), token trend, role summary | 8 metric cards, stacked area chart, two summary tables |
| **Usage Patterns** | When and how Claude Code is used | Hour × weekday heatmap, peak hours bar, event-type donut, DAU line, weekly dual-axis |
| **User Behavior** | Session-level engagement by user and role | Session KPI cards (mean/median/p95), sessions per user, duration histogram, tokens-per-session by role, longest sessions table |
| **Technical Drill-Down** | Deep-dive into token spend + anomaly detection | Token by event/project type, model efficiency, three anomaly sub-tabs (Z-score, weekday-aware, consensus) |
| **Data Quality** | Pipeline health and record inspection | Validation KPI cards, stacked bar by source, pass-rate table, raw event browser (filterable) |

### Key Insights section

The Overview tab includes a **Key Insights** block that programmatically
generates 3–5 findings from live query results — not hard-coded.
Examples:

- *"Intern is the heaviest consumer, accounting for 30.2% of all tokens."*
- *"Peak activity occurs at 19:00–19:59, accounting for 8.7% of all events."*
- *"Code Generation drives the most token spend (avg 2,847/event), while File Read is the lightest (173/event)."*

---

## Database Schema

Five tables in a star-schema-inspired layout. The fact table
(`cleaned_events`) links to two dimension tables (`users`, `sessions`)
and one pre-computed rollup (`daily_aggregates`).

| Table | Type | Rows | Purpose |
|-------|------|------|---------|
| `raw_events` | Audit | 9,202 | Every ingested record with validation status and errors |
| `cleaned_events` | Fact | 8,759 | Validated + normalised events (primary analytics source) |
| `sessions` | Dimension | 2,770 | Per-session aggregates: duration, token total, project type |
| `users` | Dimension | 25 | User profiles with role and lifetime metrics |
| `daily_aggregates` | Rollup | 6,401 | Pre-computed daily totals by (role, project, event type) |

Key schema decisions:
- `cleaned_events` enforces `NOT NULL` on `event_id`, `timestamp`,
  `event_type`, `user_id`, `session_id` — the five fields guaranteed by
  validation.
- `total_tokens` is always recomputed as `input_tokens + output_tokens`;
  the raw value is untrusted (some source records contain `-999` sentinels).
- `role` is never stored on events — it lives exclusively on the `users`
  table and is joined at query time.

---

## Validation Approach

Data quality is enforced at three levels:

1. **Ingestion-time cleanup** (`reader.py`) — drops the `_malformed`
   generator field, normalises column names to snake_case, coerces CSV
   string values to their target types.

2. **Field-level validation** (`validator.py`) — every record is checked
   for: required fields present and non-empty, timestamp is ISO-8601
   parseable, token fields are numeric and non-negative, `event_type`
   belongs to the known set. Invalid records receive **human-readable
   rejection reasons** (e.g., `"input_tokens: non-numeric value 'lots'"`)
   and are logged to `logs/rejected_rows.csv`.

3. **Schema-level constraints** (`schema.py`) — `NOT NULL` on critical
   columns, `PRIMARY KEY` on all tables, and six indexes for query
   performance.

### Anomaly detection

Three explainable methods, no black-box ML:

| Method | How it works | Strength |
|--------|-------------|----------|
| **Z-score** | Flags days where daily tokens deviate > 2.5σ from the global mean | Simple, widely understood |
| **IQR fences** | Flags values outside [Q1 − 1.5 × IQR, Q3 + 1.5 × IQR] | Robust to extreme outliers |
| **Weekday-aware Z-score** | Computes mean/std per day-of-week, so a quiet Saturday isn't compared against busy Tuesdays | Avoids false positives from natural weekly cycles |

A **consensus function** returns only dates flagged by at least two of
the three methods, reducing false positives while keeping results
explainable. Every flagged row includes a human-readable `explanation`
column.

---

## Assumptions

- **Synthetic data.** The generator (`generate_sample_data.py`) creates
  realistic telemetry with work-hour concentration, weekday bias,
  role-weighted activity, and ~5% intentionally malformed records.
- **Sessions** are identified by the `session_id` field in the source
  data. Duration and token totals are derived from the event timestamps
  within each session.
- **Token ranges** vary by event type — `code_generation` and `refactor`
  are heavy (up to 5,500 total tokens); `file_read` is light (up to 500).
- **User roles** come from `users.json`, not from event records.
  This prevents inconsistent role labels in the event stream from
  corrupting the dimension table.
- **Timestamps** are normalised to UTC. The source data uses ISO-8601
  format; unparseable values cause rejection.
- **No incremental state.** Each `--fresh` run rebuilds from scratch.
  The pipeline is idempotent.

---

## Design Tradeoffs

| Decision | Rationale | Alternative considered |
|----------|-----------|----------------------|
| **DuckDB over PostgreSQL/SQLite** | In-process, zero-config, columnar storage optimised for analytical queries. No server to manage. Single-file database (`analytics.duckdb`) is easy to share and version. | PostgreSQL (too heavy for a demo), SQLite (poor analytical query performance on aggregations). |
| **Streamlit over Dash/Flask** | Rapid prototyping, built-in widgets (date pickers, multi-selects, tabs), `@st.cache_data` for free caching, zero frontend code. Ideal for data-focused demos. | Dash (more flexible but more boilerplate), Flask + React (production-grade but overkill for an internship assignment). |
| **Plotly over Matplotlib** | Interactive hover tooltips, zoom, pan. Renders natively in Streamlit without image conversion. Professional appearance out of the box. | Matplotlib (static images, harder to make interactive in a web context). |
| **Pydantic-style validation over raw checks** | Structured, per-field error reporting. Makes rejection reasons actionable. | Ad-hoc `try/except` blocks (harder to maintain, less informative error messages). |
| **Recompute total_tokens** | Source data contains sentinel values (`-999`) and non-numeric strings (`"lots"`). Trusting `input_tokens + output_tokens` is safer. | Trust the raw `total_tokens` field (would propagate corrupt data into analytics). |
| **Modular analytics (6 files)** | Each file owns a single analytical domain. Easier to test, review, and extend independently. | Single `metrics.py` monolith (simpler initially, but hard to navigate at 25+ functions). |
| **Re-export facade** | `metrics.py` re-exports all functions so `from src.analytics import metrics` still works. Dashboard imports stay stable as internal modules evolve. | Direct imports from submodules (requires updating every import site on refactors). |
| **Batch DataFrame inserts** | Row-by-row SQL inserts took ~50 seconds. Switching to `pd.DataFrame` + `INSERT ... SELECT * FROM df` reduced pipeline runtime to ~2 seconds. | ORM (unnecessary complexity for batch ETL). |

---

## Why DuckDB + Streamlit

### DuckDB

DuckDB is an in-process analytical database — think "SQLite for OLAP."
It was chosen because:

- **Zero infrastructure.** No server, no Docker, no credentials. A
  single `analytics.duckdb` file is the entire database.
- **Columnar storage.** Aggregation queries (SUM, AVG, GROUP BY) over
  millions of rows are orders of magnitude faster than SQLite's
  row-oriented engine.
- **First-class pandas integration.** `conn.execute(sql).fetchdf()`
  returns a DataFrame directly. Inserting from a DataFrame is equally
  seamless: `INSERT ... SELECT * FROM df`.
- **Full SQL.** Window functions, CTEs, `PERCENTILE_CONT`, `EXTRACT`,
  `DATE_TRUNC` — all used heavily in the analytics layer.
- **Portability.** The database file can be committed, shared, or
  inspected with the DuckDB CLI without installing anything else.

### Streamlit

Streamlit is a Python-native framework for building data apps:

- **No frontend code.** UI is defined entirely in Python — ideal for a
  data engineering project where the focus is the pipeline, not the
  frontend.
- **Built-in widgets.** Date pickers, multi-selects, tabs, metric cards,
  and dataframes are all first-class primitives.
- **`@st.cache_data`.** Caches expensive query results automatically.
  Tab switches and filter no-ops are instant.
- **Plotly integration.** `st.plotly_chart()` renders interactive charts
  with hover tooltips, zoom, and pan — no JavaScript required.
- **Rapid iteration.** Hot-reloading on file save. The feedback loop
  from code change to visual result is seconds.

---

## Testing

Two test suites verify the platform end-to-end:

```bash
# Pipeline integrity (38 assertions)
python tests/test_pipeline.py

# Analytics layer (76 assertions)
python tests/test_analytics.py
```

| Suite | Assertions | Covers |
|-------|-----------|--------|
| `test_pipeline.py` | 38 | Row counts, null handling, schema expectations, deduplication, rejection log format, referential integrity |
| `test_analytics.py` | 76 | Every public metric function: return type, non-empty results, expected columns, filter compatibility |

---

## Future Improvements

- **Real-time ingestion** — webhook endpoint for streaming telemetry
  instead of batch file processing.
- **Cost estimation** — multiply token counts by per-model pricing to
  show dollar amounts alongside token totals.
- **Incremental loads** — track high-water marks to avoid reprocessing
  already-ingested records.
- **Export to Parquet** — write cleaned data to Parquet files for
  integration with data lakes and BI tools.
- **Automated alerting** — trigger Slack/email notifications when the
  anomaly detector flags a new day.
- **User authentication** — add login to the dashboard for multi-tenant
  deployments.
- **Prompt-level analysis** — if prompt text were available, use
  embeddings to cluster usage patterns and identify optimisation
  opportunities.
- **CI/CD pipeline** — run both test suites on every commit via GitHub
  Actions.
