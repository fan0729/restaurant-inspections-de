# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning: [SemVer](https://semver.org/).

## [Unreleased]

## [1.0.0] - 2026-12-14

First public release: weekly NYC restaurant inspection pipeline, Socrata API → Databricks (Bronze / Silver / Gold with dbt) → Streamlit dashboard.

### Added
- README rewritten for v1.0.0 (pitch, links, architecture, per-layer walkthrough, data quirks, run instructions, decisions); `docs/architecture.md` with a Mermaid diagram.
- Streamlit dashboard (`app/`): KPIs, monthly trend, borough comparison, cuisine ranking with a minimum sample size, top violations, restaurant lookup, last-refreshed time; reads the weekly exports from the `data` branch. Deployed on Streamlit Community Cloud: https://restaurant-inspections-de.streamlit.app
- Weekly pipeline (`pipeline.yml`, Mondays 13:00 UTC): ingest, freshness, build, export Gold to Parquet with `status.json`, publish to the `data` branch, open an issue on failure; `export_*` dbt models; `scripts/export_gold.py`; README badges.
- Quality gates: Bronze source freshness (warn 8 days / error 15) in CI; singular tests for negative scores, A grades above 13 and future dates; reviewed exceptions seed; ingestion schema-drift check against the Socrata metadata API.
- Gold star schema: `fct_inspections`, `fct_violations` (incremental MERGE with change detection and deletes), `dim_restaurant`, `dim_date`, `dim_violation`, `dim_location`; relationships tests; dbt docs published to GitHub Pages (`docs.yml`).
- Silver dbt models: `stg_inspections`, `silver_violations`, `silver_inspections`, `silver_restaurants` with key, accepted-values and not-null tests; CI `dbt build` on a sample; manual prod `dbt.yml` workflow; sqlfluff in CI.
- Bronze ingestion: paged Socrata extract with retries, Parquet landing in a UC volume, insert-only MERGE on a content fingerprint, ingestion state/watermark table, `ingest.yml` manual workflow, CI sample-load job.
- Connection smoke tests: NYC API sample check, Databricks setup SQL, dbt project with env-only profile, manual `smoke.yml` workflow.
- Repo foundation: pre-commit (gitleaks, ruff, sqlfluff), CI workflow, PR template, `.env.example`, decision log.

### Fixed
- `dbt/.user.yml` (local dbt user id) is no longer tracked.
- Workflows now run with `pipefail`, so a failing command piped into `tee` fails the step.

[Unreleased]: https://github.com/fan0729/restaurant-inspections-de/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/fan0729/restaurant-inspections-de/releases/tag/v1.0.0
