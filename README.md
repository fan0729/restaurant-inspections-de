# NYC Restaurant Inspections: Data Pipeline

[![Weekly pipeline](https://github.com/fan0729/restaurant-inspections-de/actions/workflows/pipeline.yml/badge.svg)](https://github.com/fan0729/restaurant-inspections-de/actions/workflows/pipeline.yml) [![CI](https://github.com/fan0729/restaurant-inspections-de/actions/workflows/ci.yml/badge.svg)](https://github.com/fan0729/restaurant-inspections-de/actions/workflows/ci.yml)

> Weekly, incremental pipeline for NYC DOHMH restaurant inspection data: **Socrata API → Databricks (Bronze / Silver / Gold with dbt) → Streamlit dashboard**.

🚧 Work in progress, building toward `v1.0.0`. See [`PLAN.md`](PLAN.md) for the roadmap and [`docs/DECISIONS.md`](docs/DECISIONS.md) for design decisions.

## Links
- **Live dashboard:** https://restaurant-inspections-de.streamlit.app
- **Weekly exports** (aggregated Gold tables + `status.json`): [`data` branch](https://github.com/fan0729/restaurant-inspections-de/tree/data/data)
- **dbt docs and lineage graph:** https://fan0729.github.io/restaurant-inspections-de/

## Quality gates
Every PR runs ruff, sqlfluff, pytest and gitleaks, then loads a 2,000-row sample into a separate `ci_bronze` schema and runs `dbt source freshness` and `dbt build` (key, accepted-values and relationships tests, plus singular business-rule tests). Two demo PRs, left open on purpose, show CI going red:
- [Bad data](https://github.com/fan0729/restaurant-inspections-de/pull/7): a row with a negative score fails `assert_score_not_negative`, and everything downstream is skipped.
- [Renamed source column](https://github.com/fan0729/restaurant-inspections-de/pull/8): the ingestion schema-drift check stops the run before anything is loaded.

## Stack
Python · GitHub Actions · Databricks (Unity Catalog, Delta) · dbt Core · Streamlit · Plotly

## Run the dashboard locally
```bash
pip install -e ".[app]"
streamlit run app/streamlit_app.py
```
It reads the latest weekly exports from the `data` branch; no credentials are needed.

## Local setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
cp .env.example .env   # then fill in your own values
```

## Data
[NYC DOHMH Restaurant Inspection Results](https://data.cityofnewyork.us/Health/DOHMH-New-York-City-Restaurant-Inspection-Results/43nn-pn8j) (NYC Open Data, dataset `43nn-pn8j`).
