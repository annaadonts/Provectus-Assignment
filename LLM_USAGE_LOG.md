# LLM Usage Log

This document records how large language model assistance was used during
the development of the Claude Code Usage Analytics Platform. It is
included in the submission for full transparency.

---

## Tools Used

| Tool | How it was used |
|------|----------------|
| **Cursor** (with Claude) | Primary development environment. Used for architecture design, code generation, iterative refactoring, debugging, and test authoring. Most prompts were conversational and multi-turn. |
| **ChatGPT** | Used for second-opinion reviews on schema design choices, Streamlit layout ideas, and phrasing for documentation. |

## Why AI Was Used

This project required building a complete platform — data generation,
ingestion, validation, storage, analytics, dashboarding, testing, and
documentation — within a compressed timeline. AI assistance was used to:

- **Accelerate scaffolding.** Generating boilerplate (project structure,
  `__init__.py` files, SQL DDL, import wiring) is mechanical work that
  AI handles reliably.
- **Explore design options.** Prompting for multiple schema designs or
  anomaly detection approaches let me evaluate tradeoffs faster than
  researching each from scratch.
- **Catch blind spots.** AI-suggested validation rules (e.g., checking
  for `-999` sentinel values in `total_tokens`) surfaced data quality
  issues I might have missed on a first pass.
- **Maintain consistency.** Having the same tool generate all chart
  functions ensured a uniform API signature, colour palette, and
  hover-template style.

AI did not replace understanding. Every generated component was read,
tested, and adjusted before integration.

---

## Example Prompts

### 1. Project architecture

> *"You are a senior data/analytics engineer helping me build a
> production-style internship assignment. Build an end-to-end Claude Code
> Usage Analytics Platform from telemetry JSON/CSV data. Before writing
> code: propose the project structure, propose the database schema,
> propose the dashboard sections, list assumptions."*

**What it produced:** A four-layer architecture (ingestion, storage,
analytics, dashboard), a five-table schema, six dashboard tabs, and a
list of twelve assumptions.

**What I adjusted:** Simplified the schema from six tables to five
(removed a redundant `event_metadata` table). Reworded several
assumptions for clarity.

---

### 2. Synthetic data generator

> *"Write a Python script that generates realistic Claude Code telemetry
> for 25 users over 90 days, with work-hour/weekday distributions,
> role-weighted user activity, varying token ranges per event type, and
> ~5% intentionally malformed records."*

**What it produced:** `generate_sample_data.py` outputting JSON and CSV
files with ~9,200 events.

**What I adjusted:** Tuned the hour-distribution weights to produce a
more realistic work-day curve. Verified the malformed record count (443,
~4.8%) was within the target range.

---

### 3. Data analysis before ETL

> *"Analyse the files in the /data folder and summarise: file names,
> schemas, likely primary keys, timestamp fields, token-related fields,
> session/user fields, data quality issues (nulls, malformed records,
> duplicates, inconsistent labels). Then recommend the best cleaned
> schema and ETL approach."*

**What it produced:** A detailed inventory of all three data files,
six categories of data quality issues (e.g., `input_tokens` containing
the string `"lots"`, `total_tokens` with `-999` sentinels), and a
recommended six-stage pipeline.

**What I adjusted:** Added the `total_tokens` recomputation rule (always
derive from `input_tokens + output_tokens`) after noticing the sentinel
values myself during a manual spot check.

---

### 4. Validation layer with rejection reasons

> *"Using the actual dataset schema we found, implement the ETL pipeline.
> Requirements: standardise column names to snake_case, parse timestamps
> safely, deduplicate events, preserve raw data separately from cleaned
> data, log rejected rows with rejection reasons, output cleaned tables
> into DuckDB."*

**What it produced:** Rewritten `reader.py`, `validator.py`,
`normalizer.py`, updated `schema.py` with `NOT NULL` constraints, and
`run_pipeline.py` with per-step counters and a CSV rejection log.

**What I adjusted:** Changed the validator to produce human-readable
field-level reasons (e.g., `"input_tokens: non-numeric value 'lots'"`)
instead of raw Pydantic exception strings. Verified every rejection
reason category against known bad records in the dataset.

---

### 5. Modular analytics layer

> *"Implement analytics queries for: total tokens over time, token usage
> by role, token usage by project type, peak hours and weekday heatmap,
> sessions per user, average session duration, top event types, anomalies
> using a simple explainable approach. Return the code in modular files."*

**What it produced:** Six analytics modules (`helpers.py`,
`token_metrics.py`, `usage_metrics.py`, `session_metrics.py`,
`anomaly.py`, `summary.py`) with 25+ functions, plus a `metrics.py`
re-export facade.

**What I adjusted:** Added the weekday-aware anomaly detector (the
initial generation only included global Z-score). Wrote the consensus
function myself to combine all three methods. Verified all 76 assertions
in `test_analytics.py` passed.

---

### 6. Streamlit dashboard

> *"Build a polished Streamlit dashboard with: title and business
> summary, top KPI cards, sidebar filters, 5 tabs (Overview, Usage
> Patterns, User Behavior, Technical Drill-Down, Data Quality), Plotly
> charts, empty-state handling, caching, and a Key Insights section that
> auto-generates 3–5 findings."*

**What it produced:** Complete `app.py` (5 tabs with `@st.cache_data`),
`charts.py` (15 chart builders), `components.py` (KPI cards, sidebar,
Key Insights generator).

**What I adjusted:** Removed a URL-based logo image that required
network access. Tuned the CSS for metric cards and tab styling. Verified
every chart handles empty DataFrames gracefully.

---

### 7. README and documentation

> *"Write a professional README.md for this project. Include: project
> overview, architecture, folder structure, setup instructions, how to
> run ETL, how to launch dashboard, assumptions, design tradeoffs,
> validation approach, future improvements, why DuckDB + Streamlit."*

**What it produced:** A 360-line README covering all requested sections.

**What I adjusted:** Corrected row counts to match the latest pipeline
run. Rewrote the "Design Tradeoffs" table to reflect decisions I
actually made (vs. generic best-practice statements). Added the
"Testing" section.

---

### 8. Test suites

> *"Generate a small test script that verifies row counts, null handling,
> and schema expectations."*

**What it produced:** `test_pipeline.py` with 38 assertions and
`test_analytics.py` with 76 assertions.

**What I adjusted:** Added referential integrity checks (no orphan
`user_id` or `session_id` in `cleaned_events`). Added filter
compatibility tests to `test_analytics.py` to verify functions work
with role/project/date filters applied.

---

## What Was AI-Generated vs. Manually Written

| Component | AI-generated | Manually adjusted |
|-----------|-------------|-------------------|
| Project structure and `__init__.py` files | Yes | Minor path corrections |
| `config/settings.py` | Yes | Tuned token ranges and role weights |
| `generate_sample_data.py` | Yes | Adjusted hour-distribution curve |
| `reader.py` | Yes | Added `_malformed` field cleanup after data analysis |
| `validator.py` | Scaffolded by AI | Rewrote rejection-reason logic for clarity |
| `normalizer.py` | Scaffolded by AI | Added `total_tokens` recomputation rule |
| `schema.py` | Yes | Added `NOT NULL` constraints after data analysis |
| `run_pipeline.py` | Scaffolded by AI | Added deduplication step, rejection CSV, per-step counters |
| Analytics modules (6 files) | Yes | Added weekday-aware anomaly detector, consensus function |
| Dashboard (3 files) | Yes | CSS tuning, removed network-dependent logo, empty-state checks |
| `test_pipeline.py` | Scaffolded by AI | Added integrity checks, verified assertion correctness |
| `test_analytics.py` | Yes | Added filter compatibility tests |
| `README.md` | Drafted by AI | Corrected row counts, rewrote tradeoffs table |
| `LLM_USAGE_LOG.md` | Structure suggested by AI | Content written by me with factual details |

---

## How Outputs Were Reviewed and Validated

Every AI-generated component went through the same review process:

1. **Read the code.** Understood the logic before running it. Checked
   for correctness, not just "does it run."

2. **Run it.** Executed the pipeline, tests, and dashboard locally.
   Verified outputs against expected values.

3. **Test edge cases.** Ran with empty data directories, single-role
   filters, and known-bad records to confirm error handling.

4. **Cross-check numbers.** Compared pipeline summary counters against
   manual SQL queries on the DuckDB file.

5. **Iterate.** When the initial validator produced unhelpful error
   messages, I prompted for a rewrite with specific requirements.
   When the analytics layer was a single 377-line file, I prompted
   for a modular split with explicit module responsibilities.

### Validation results

| Check | Result |
|-------|--------|
| Data generation | 9,202 events across 2 files, 443 intentionally malformed |
| Validation pipeline | 95.2% pass rate, all 6 corruption types caught |
| Normalisation | Timestamps parsed to UTC, aliases resolved, tokens recomputed |
| Pipeline execution | 5 tables populated in ~2 seconds (batch DataFrame inserts) |
| Analytics layer | 25 functions, 76/76 test assertions pass |
| Pipeline integrity | 38/38 test assertions pass (nulls, schema, referential integrity) |
| Dashboard | 5 tabs render, HTTP 200, filters propagate, empty states handled |
| Anomaly detection | 3 methods produce consistent results, consensus reduces false positives |

---

## Statement on AI Usage

AI tools — primarily Cursor with Claude — significantly accelerated the
development of this project. They were most valuable for scaffolding
repetitive code (SQL DDL, chart functions, test assertions), exploring
design alternatives quickly, and maintaining consistency across a
multi-module codebase.

However, every design decision, data quality rule, and analytical
interpretation was made by me. AI-generated code was treated as a
first draft: read, understood, tested, and adjusted before integration.
The final responsibility for correctness, completeness, and clarity of
this submission rests entirely with me.
