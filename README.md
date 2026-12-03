# NYC Restaurant Inspections: Data Pipeline

[![Weekly pipeline](https://github.com/fan0729/restaurant-inspections-de/actions/workflows/pipeline.yml/badge.svg)](https://github.com/fan0729/restaurant-inspections-de/actions/workflows/pipeline.yml) [![CI](https://github.com/fan0729/restaurant-inspections-de/actions/workflows/ci.yml/badge.svg)](https://github.com/fan0729/restaurant-inspections-de/actions/workflows/ci.yml)

**A weekly, incremental pipeline that pulls every NYC restaurant inspection from the city's open-data API, models it in Databricks with dbt (Bronze → Silver → Gold star schema), tests it, and publishes a public dashboard.**

| | |
|---|---|
| 📊 **Live dashboard** | https://restaurant-inspections-de.streamlit.app |
| 🧬 **dbt docs + lineage graph** | https://fan0729.github.io/restaurant-inspections-de/ |
| 📦 **Weekly exports** (Parquet + `status.json`) | [`data` branch](https://github.com/fan0729/restaurant-inspections-de/tree/data/data) |
| 🧠 **Design decisions, phase by phase** | [`docs/DECISIONS.md`](docs/DECISIONS.md) |

<!-- Demo GIF goes here: ![Dashboard demo](docs/demo.gif) -->

## At a glance

- **294,422** source rows → **92,553** inspections of **31,497** restaurants, rebuilt every Monday with no manual steps.
- **Never duplicates:** the source is republished in full every day, yet a full re-pull inserts **0** rows. Bronze dedupes on a content fingerprint, not on the API's row id.
- **104 dbt nodes** (14 models, 1 seed, 89 tests: keys, accepted values, relationships, business rules, freshness) run on every PR against a 2,000-row sample in separate CI schemas.
- **CI goes red on bad data and on upstream schema changes.** Two demo PRs are left open to show it.

## Architecture

```mermaid
flowchart LR
    API["NYC Open Data<br/>Socrata API"] -->|"weekly, GitHub Actions"| ING["Python ingestion<br/>schema check + fingerprint"]
    ING --> BR[("Bronze<br/>append-only Delta")]
    BR -->|dbt| SI[("Silver<br/>current state")]
    SI -->|dbt| GO[("Gold<br/>star schema")]
    GO -->|export_gold.py| DATA["data branch<br/>Parquet + status.json"]
    DATA --> APP["Streamlit<br/>dashboard"]
```

Ingestion runs in GitHub Actions because Databricks Free Edition limits outbound internet. The warehouse is Databricks Free Edition (Unity Catalog, Delta, one serverless SQL warehouse). Full diagram, layer table and workflow list: [`docs/architecture.md`](docs/architecture.md).

## How it works

**Bronze (`ingestion/`).** Pages through the Socrata API in 50k-row pages with retries, first checking that every expected column still exists. Each run lands one Parquet file in a Unity Catalog volume, then runs an insert-only `MERGE` into `bronze.inspections_raw` keyed on `_row_hash`, a SHA-256 fingerprint of the row's content. Every run is logged with its watermark in `_ingestion_state`. A run that sees every source row also records the snapshot of fingerprints that Silver uses to tell current rows from retired ones.

**Silver (`dbt/models/staging`, `dbt/models/silver`).** `stg_inspections` types and cleans each row. `silver_violations` keeps the current version of every row: rows in the latest snapshot are active, superseded versions (for example a re-scored inspection) are dropped, and rows that aged out of the source are kept with `is_active = false`. `silver_inspections` and `silver_restaurants` roll that up to one row per inspection and per restaurant.

**Gold (`dbt/models/gold`).** A star schema: `fct_inspections` and `fct_violations` around `dim_restaurant`, `dim_date`, `dim_violation` and `dim_location`. The facts are incremental `MERGE` models that update only rows whose hash changed and delete rows that left Silver. Four small `export_*` tables feed the app.

**Publish (`pipeline.yml`, `app/`).** Every Monday: ingest → `dbt source freshness` → `dbt build` → export to Parquet → force-push one commit to the `data` branch (bot commits never touch protected `main`). The Streamlit app reads those files directly, so it needs no warehouse credentials. A failed run opens a GitHub Issue.

## Data quirks and how they were handled

| Quirk found while profiling | Handling |
|---|---|
| The whole dataset is republished daily: every row gets a new `:updated_at`, and `:id` is not stable | Dedupe on a content fingerprint (excluding the extract timestamp), not on `:id` + `:updated_at` as first planned |
| The natural key (restaurant + date + type + violation code) is not unique; 225 groups are exact duplicates | Fingerprint includes an occurrence number, so true duplicates are kept apart instead of collapsed |
| `1900-01-01` means "not inspected yet" (4,145 rows) | Null date; those restaurants appear in `dim_restaurant` but not in the inspection facts |
| Borough `0`, coordinates of `0` or outside NYC, malformed zip codes | Nulled in staging; `dim_location` has an explicit `Unknown` member so every fact still joins |
| Only ~3 years of history per restaurant; old rows drop out | Rows that leave the source are flagged `is_active = false`, not deleted; the dashboard defaults to well-covered years |
| One inspection graded **A** with a score of 27 (A should be 0–13) | Kept as published and listed in a reviewed `known_data_exceptions` seed; any *new* violation still fails the build |
| The plan's `$select=:id,:updated_at,*` is rejected by the API | Star must come first: `$select=*,:id,:updated_at` |

## Quality gates

Every pull request runs gitleaks, ruff, sqlfluff and pytest (35 tests, API mocked), then loads a 2,000-row sample into `ci_bronze` **twice** (the second run must insert 0 rows), runs `dbt source freshness` and `dbt build` into `ci_silver` / `ci_gold`, and checks the export. `main` is protected: PRs only, squash-merge, CI must pass.

Two demo PRs are left open on purpose to show CI failing:
- [**Bad data**](https://github.com/fan0729/restaurant-inspections-de/pull/7): a row with a negative score fails `assert_score_not_negative`, and everything downstream is skipped.
- [**Renamed source column**](https://github.com/fan0729/restaurant-inspections-de/pull/8): the ingestion schema-drift check stops the run before anything is loaded. Without it, Socrata would just omit the field and the column would load as all nulls.

## Run it yourself

**Dashboard only** (no credentials needed; reads the public `data` branch):
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[app]"
streamlit run app/streamlit_app.py
```

**Full pipeline** (needs a free Databricks account):
```bash
pip install -e ".[dev,dbt]"
pre-commit install
cp .env.example .env                              # DATABRICKS_HOST, DATABRICKS_HTTP_PATH, DATABRICKS_TOKEN
set -a && source .env && set +a                   # dbt reads these from the environment
python scripts/run_sql.py scripts/setup_databricks.sql   # catalog, schemas, volume
python -m ingestion.run --full-refresh            # backfill Bronze (~3 min on GitHub, slower locally)
cd dbt && dbt build --profiles-dir .              # Silver + Gold + tests (DBT_TARGET=dev by default)
```
In GitHub, the same values go in Actions secrets; then run the **Weekly pipeline** workflow.

## Repo layout

```text
ingestion/        Python extract + load (src/) and pytest suite (tests/)
dbt/              models/staging, silver, gold (+ gold/exports), tests/, seeds/, macros/
scripts/          setup_databricks.sql, export_gold.py, run_sql.py
app/              Streamlit dashboard and its metrics module
.github/workflows ci, pipeline (weekly), docs (Pages), and manual ingest / dbt / smoke runs
docs/             architecture.md, DECISIONS.md
```

## Key decisions

Full reasoning, alternatives rejected and sources are in [`docs/DECISIONS.md`](docs/DECISIONS.md). The short version:
- **Content fingerprint over API row ids**, because the source is rebuilt daily.
- **Snapshot-based current state** in Silver instead of "latest version per id".
- **Full-source `MERGE` with change detection and deletes** for the Gold facts, instead of a fragile "loaded since" filter.
- **Exports on a `data` branch, app reads files**: no credentials in the app, no compute spent on page views.
- **Reviewed exceptions seed** instead of downgrading a failing business-rule test to a warning.

## What's next (v1.1)

Parked on purpose for v1: an Airflow DAG mirroring the pipeline, a dbt semantic layer (average score, critical violation rate, share graded A, re-inspection rate), and a chatbot that answers only through that semantic layer.

## Data

[NYC DOHMH Restaurant Inspection Results](https://data.cityofnewyork.us/Health/DOHMH-New-York-City-Restaurant-Inspection-Results/43nn-pn8j), NYC Open Data, dataset `43nn-pn8j`. Only aggregated tables and per-restaurant summaries are published from this repo, never raw rows.

Stack: Python · GitHub Actions · Databricks (Unity Catalog, Delta) · dbt Core + dbt-databricks · Streamlit · Plotly
