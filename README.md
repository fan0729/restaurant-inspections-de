# NYC Restaurant Inspections: Data Pipeline

> Weekly, incremental pipeline for NYC DOHMH restaurant inspection data: **Socrata API → Databricks (Bronze / Silver / Gold with dbt) → Streamlit dashboard**.

🚧 Work in progress, building toward `v1.0.0`. See [`PLAN.md`](PLAN.md) for the roadmap and [`docs/DECISIONS.md`](docs/DECISIONS.md) for design decisions.

## Stack
Python · GitHub Actions · Databricks (Unity Catalog, Delta) · dbt Core · Streamlit · Plotly

## Local setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
cp .env.example .env   # then fill in your own values
```

## Data
[NYC DOHMH Restaurant Inspection Results](https://data.cityofnewyork.us/Health/DOHMH-New-York-City-Restaurant-Inspection-Results/43nn-pn8j) (NYC Open Data, dataset `43nn-pn8j`).
