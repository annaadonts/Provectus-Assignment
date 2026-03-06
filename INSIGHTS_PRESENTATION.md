# Claude Code Usage Analytics — Presentation Outline

_5 slides. ~15 minutes. Audience: hiring manager, technical reviewer, or
engineering leadership evaluating the project as an internship
submission._

---

## Slide 1: Problem & Objective

**Title:** Turning Raw Telemetry into Actionable Intelligence

**Bullets:**

- Engineering teams adopt AI coding assistants without visibility into
  how they are actually used — who consumes tokens, on what tasks, and
  at what cost.
- Without structured analytics, organisations cannot set informed
  budgets, detect misuse, or measure adoption.
- **Objective:** Build an end-to-end platform that ingests raw Claude
  Code telemetry, enforces data quality, and delivers interactive
  analytics — from CSV to dashboard in under 3 seconds.
- Designed to be production-style: modular code, validated data,
  explainable metrics, and demo-ready visualisation.

**Visual:** Title slide with a single architecture diagram showing the
four-layer data flow: `data/ → ingestion → DuckDB → dashboard`. Keep it
minimal — one horizontal arrow with four labelled boxes.

**Speaker notes:**
_Start with the "why." Most teams today adopt AI assistants based on gut
feel. This project builds the analytical foundation to replace intuition
with data. The platform processes 9,200 telemetry events from 25 users
across 90 days, validates them (95.2% pass rate), and makes the results
explorable through an interactive dashboard. The entire pipeline —
read, validate, normalise, store, aggregate — completes in under
3 seconds using DuckDB and pandas batch inserts._

---

## Slide 2: Architecture & Pipeline

**Title:** Six-Stage ETL into a Five-Table Analytical Schema

**Bullets:**

- **Read** — JSON arrays, JSON-lines, and CSV files parsed with error
  tolerance; column names normalised to snake_case.
- **Validate** — Per-field rules catch 6 corruption types (unparseable
  timestamps, non-numeric tokens, missing IDs, sentinel values);
  rejected rows logged with human-readable reasons.
- **Normalise & Store** — Timestamps to UTC, `total_tokens` recomputed
  (raw values untrusted), batch-inserted into DuckDB via DataFrames.
- **Aggregate** — Pure-SQL derivation of `sessions`, `users`, and
  `daily_aggregates` tables from the cleaned fact table.
- **Serve** — 25 analytics functions across 6 modular files, cached
  with `@st.cache_data`, feeding 15 Plotly charts in a 5-tab dashboard.

**Visual:** A vertical pipeline diagram with six numbered stages on the
left and the five DuckDB tables on the right. Annotate the validation
stage with "443 rejected / 8,759 passed (95.2%)". Annotate the storage
stage with "~2 sec end-to-end."

**Speaker notes:**
_Walk through the pipeline left to right. Emphasise two design choices:
(1) total_tokens is always recomputed as input + output because the
source data contains -999 sentinel values and non-numeric strings like
"lots" — trusting the raw field would corrupt every downstream metric.
(2) User roles come exclusively from users.json, never from the event
stream, preventing inconsistent labels from polluting the dimension
table. The rejection log (logs/rejected_rows.csv) gives per-record,
per-field reasons — e.g., "input_tokens: non-numeric value 'lots'" —
so data quality issues are triaged, not just counted._

---

## Slide 3: Key Usage Insights

**Title:** What the Data Tells Us

**Bullets:**

- **Token spend is role-driven.** Interns account for ~30% of total
  tokens despite representing 20% of users — consistent with heavier AI
  reliance during onboarding. Senior devs and tech leads generate fewer
  but more targeted requests.
- **Code generation dominates cost.** It consumes the most tokens in
  aggregate and the highest per-event average (~2,800 tokens/event).
  File reads are 15× cheaper (~180 tokens/event).
- **Activity concentrates in business hours.** The top 5 hours account
  for ~42% of all events. Weekend activity drops by ~75%.
- **Sessions vary widely.** Median session is ~400 minutes with ~3
  events, but P95 exceeds 3,600 minutes — indicating deep coding
  marathons or potentially idle sessions left open.
- **No high-confidence anomalies detected.** The consensus detector
  (Z-score + IQR + weekday-aware) found no days flagged by multiple
  methods, indicating stable, predictable usage.

**Visual:** Two side-by-side charts from the dashboard — (left) the
stacked area chart "Daily Token Consumption by Role" and (right) the
horizontal bar chart "Token Consumption by Event Type". These two
visuals immediately communicate *who* and *what* drive spend.

**Speaker notes:**
_This slide is the payoff. Lead with the intern insight because it is
counterintuitive and actionable — it suggests that token budgets should
be allocated based on team composition, not headcount. Then point to the
code-generation bar to show which activity type is the cost driver.
Mention the anomaly result to demonstrate that the detection system
works (it reports "nothing unusual" when nothing is unusual — that is
correct behaviour, not a failure)._

---

## Slide 4: Dashboard Walkthrough

**Title:** Five Tabs — From Executive Summary to Raw Records

**Bullets:**

- **Overview** — 8 KPI cards, auto-generated Key Insights (3–5
  data-driven bullets computed from live queries, not hard-coded),
  token trend chart, role and user leaderboards.
- **Usage Patterns** — Hour × weekday heatmap, peak-hours ranking,
  event-type donut chart, daily active users, weekly dual-axis trend.
- **User Behavior** — Session KPI cards (mean / median / P95 for
  duration and tokens), sessions-per-user bar, duration histogram,
  tokens-per-session by role, longest sessions table.
- **Technical Drill-Down** — Token breakdown by event type, project
  type, and model tier; anomaly detection with three sub-tabs (Z-score,
  weekday-aware, consensus) and per-day explanations.
- **Data Quality** — Validation KPI cards, stacked bar by source file,
  raw event browser (filterable by valid/invalid status).

**Visual:** A full-width screenshot of the Overview tab showing the KPI
cards at the top, the Key Insights section below, and the token trend
chart. Annotate the sidebar filters to show they propagate to all
filter-aware tabs.

**Speaker notes:**
_Do a live demo if possible — switch between tabs, apply a role filter,
show how charts update instantly (thanks to st.cache_data). Highlight
the Key Insights section: these bullets are generated programmatically
from the current data slice, not static text. If you filter to "intern"
only, the insights recompute to reflect intern-specific patterns. Point
out the Technical Drill-Down tab's anomaly sub-tabs: three independent
methods, each with a human-readable explanation column, and a consensus
view that surfaces only high-confidence flags._

---

## Slide 5: Improvements & Next Steps

**Title:** From Prototype to Production

**Bullets:**

- **Real-time ingestion** — Replace batch file processing with a webhook
  endpoint for streaming telemetry; enable live dashboards and instant
  anomaly alerts.
- **Cost attribution** — Multiply token counts by per-model pricing
  (Opus, Sonnet, Haiku) to show dollar amounts alongside token totals;
  enable chargeback to teams.
- **Incremental loads** — Track high-water marks so the pipeline only
  processes new records, reducing runtime from seconds to milliseconds
  on daily runs.
- **CI/CD and testing** — Run both test suites (114 assertions) on every
  commit via GitHub Actions; add integration tests that spin up a fresh
  DuckDB, run the full pipeline, and verify end-to-end.
- **Prompt-level analysis** — If prompt text becomes available, use
  embeddings to cluster usage patterns and identify prompt-refinement
  opportunities that reduce per-request token spend.

**Visual:** A simple roadmap timeline with three horizons: "Now"
(current platform), "Next" (cost attribution, incremental loads, CI/CD),
"Later" (real-time streaming, prompt-level analysis). Keep it to three
boxes with 2–3 items each.

**Speaker notes:**
_Close by reframing the project. This is not just a dashboard — it is a
data engineering platform with a validated pipeline, a tested analytics
layer, and a modular architecture that can evolve. The most impactful
short-term improvement is cost attribution: once token counts map to
dollars, the conversation shifts from "how much are we using?" to "what
is the ROI of AI-assisted development?" That is the question leadership
actually wants answered. Thank the audience and offer to do a live
walkthrough of any tab or pipeline stage._

---

## Appendix: Presentation Logistics

| Item | Detail |
|------|--------|
| **Duration** | 12–15 minutes + 5 minutes Q&A |
| **Live demo** | Have the dashboard running at `localhost:8501` as backup |
| **Data** | All numbers are from the current pipeline run (9,202 raw events, 8,759 cleaned) |
| **Source** | Full code, tests, and documentation included in the submission |
| **Key stat to memorise** | "95.2% pass rate, 25 functions, 114 test assertions, 2-second pipeline" |
