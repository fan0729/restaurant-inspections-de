# Build plan: NYC Restaurant Inspections data pipeline (lean v1)

> Paste this file into the repo root as `PLAN.md` and tell Claude Code:
> "Read PLAN.md and build it phase by phase. Open one pull request per phase. Stop at every **YOU DO** item and wait for me."

## 1. What we are building

A public GitHub portfolio project that pulls NYC restaurant inspection data every week, models it in Databricks with dbt (Bronze / Silver / Gold), tests it, and shows it in a Streamlit dashboard.

The goal is a recruiter-ready repo, fast. It should show:
- incremental ingestion that never duplicates rows
- layered modeling (Bronze → Silver → Gold star schema)
- data tests, source freshness and SQL lint
- a weekly pipeline that runs on its own
- clean Git habits: protected `main`, one PR per change, conventional commits, CI, a tagged release

**Owner:** Fan Zhang. **Target release:** `v1.0.0`.

## 2. Decisions already made (do not reopen)

| Topic | Decision |
|---|---|
| Data | NYC DOHMH Restaurant Inspection Results, NYC Open Data, dataset id `43nn-pn8j` (Socrata API: `https://data.cityofnewyork.us/resource/43nn-pn8j.json`) |
| Warehouse | Databricks Free Edition, Unity Catalog, Delta tables |
| Ingestion | Python, run in GitHub Actions (Free Edition limits outbound internet, so Databricks cannot pull the data itself) |
| Transform | dbt Core + `dbt-databricks` against the one serverless SQL warehouse |
| Orchestration | GitHub Actions cron, weekly |
| App | Streamlit + Plotly, hosted on Streamlit Community Cloud, reading exported Gold files (not live Databricks) |
| Scope | Lean v1 only. Airflow, semantic layer and AI chatbot are **out of v1** (see section 9). No finance layer, ever, unless Fan asks |

## 3. Rules for Claude Code

1. **Secrets never go in code or the repo.** Use environment variables locally (`.env`, git-ignored, with a committed `.env.example`) and GitHub Secrets in Actions. Add a secret scanner (`gitleaks` via pre-commit and in CI).
2. **One phase = one branch = one PR.** Branch names like `feat/bronze-ingestion`. Conventional commits (`feat:`, `fix:`, `chore:`, `docs:`, `test:`, `ci:`). Small, readable commits.
3. CI must pass before merge. Squash-merge into `main`.
4. Keep Databricks usage small. Free Edition has a daily compute quota; if exceeded, compute stops for the rest of the day. Use small samples in CI, and never run full rebuilds in a loop.
5. Do not invent tool limits or pricing. If unsure, check the official docs and note the source in `docs/DECISIONS.md`.
6. After each phase, append to `docs/DECISIONS.md`: what was built, the key choice made, the alternative rejected, and why (3 to 6 lines). Fan uses this for interviews.
7. Stop and ask Fan at every **YOU DO** item. Never create accounts, tokens or secrets yourself.

## 4. Data facts to design around

- One row per **violation**, not per inspection. An inspection with no violations still has one row.
- Inspection key: `camis` + `inspection_date` + `inspection_type`. Restaurant key: `camis`.
- `inspection_date = 1900-01-01` means "not inspected yet". Treat it as null.
- Data covers up to 3 years before each active restaurant's latest inspection, so **old rows drop out** over time.
- **Scores and grades can change** after adjudication, so past rows get updated.
- Some fields are missing or illogical (blank boroughs, `0` coordinates, missing grades, etc.).
- Socrata system fields: request `$select=:id,:updated_at,*` to get a stable row id (`:id`) and a last-changed timestamp (`:updated_at`). Use `:updated_at` as the incremental watermark. Page with `$limit` / `$offset` and `$order=:id`. An optional free Socrata app token goes in a secret (`SOCRATA_APP_TOKEN`).

## 5. Repo layout

```text
restaurant-inspections-de/
├── .github/
│   ├── workflows/ci.yml           lint, pytest, secret scan, dbt build on sample
│   ├── workflows/pipeline.yml     weekly cron + manual trigger
│   └── pull_request_template.md
├── ingestion/
│   ├── src/                       extract, load, watermark, config
│   └── tests/                     pytest (API mocked)
├── dbt/
│   ├── models/staging/            1:1 cleanup of Bronze
│   ├── models/silver/             deduped, typed, current-state tables
│   ├── models/gold/               star schema
│   ├── tests/                     singular tests
│   └── macros/
├── scripts/
│   ├── setup_databricks.sql       catalog, schemas, volume (rebuild from scratch)
│   └── export_gold.py             Gold → Parquet for the app
├── app/                           Streamlit app
├── docs/
│   ├── architecture.png (or .md with Mermaid)
│   └── DECISIONS.md
├── .env.example
├── .pre-commit-config.yaml
├── .sqlfluff
├── CHANGELOG.md
└── README.md
```

## 6. Phases

### Phase 0. Prerequisites (YOU DO, before Claude Code starts)

- [ ] Create a public GitHub repo `restaurant-inspections-de` and clone it locally.
- [ ] Sign up for Databricks Free Edition. Note the workspace URL.
- [ ] In Databricks, find the SQL warehouse's **Server hostname** and **HTTP path** (SQL Warehouses → your warehouse → Connection details).
- [ ] Create a Databricks **personal access token** (Settings → Developer).
- [ ] (Optional) Get a free Socrata app token from NYC Open Data.
- [ ] Put these in a local `.env` (never committed) and later in GitHub → Settings → Secrets and variables → Actions:
  `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH`, `DATABRICKS_TOKEN`, `SOCRATA_APP_TOKEN`.

### Phase 1. Repo foundation
Build: `README.md` stub, `.gitignore` (Python, dbt `target/`, `logs/`, `.env`), `.env.example`, pre-commit (gitleaks, ruff, sqlfluff), PR template, `CHANGELOG.md`, `docs/DECISIONS.md`, Python project file (`pyproject.toml` or `requirements.txt`), a minimal `ci.yml`.
**YOU DO:** protect `main` (require PR + passing CI, 0 approvals so you can merge your own PRs; block force pushes).
**Done when:** the first PR is merged through CI and a direct push to `main` is rejected.

### Phase 2. Connection smoke tests
Build: `scripts/setup_databricks.sql` (catalog `restaurant_inspections`, schemas `bronze`, `silver`, `gold`, a volume for raw files); a tiny Python check that calls the NYC API for 5 rows; a dbt project with a `profiles.yml` that reads only from env vars; a manual-trigger workflow that runs both checks.
**Done when:** a GitHub Actions run fetches 5 rows from the API and `dbt debug` passes against Databricks. If dbt cannot connect on Free Edition, stop and report to Fan.

### Phase 3. Bronze ingestion (incremental, append-only)
Build:
- Extract: page through the API filtered by `:updated_at > last watermark`.
- Land each run's raw JSON/Parquet file in the Databricks volume, then load it into `bronze.inspections_raw` (Delta, append-only). Every row gets `_load_id`, `_loaded_at`, `_source_updated_at`, `_row_id` (`:id`).
- Watermark stored in a small Delta table `bronze._ingestion_state`.
- Idempotent: re-running the same load does not duplicate (skip if `_load_id` already loaded, or MERGE on `_row_id` + `_source_updated_at`).
- CLI: `python -m ingestion.run` (incremental) and `--full-refresh` (backfill everything). A full refresh also catches rows that left the dataset.
- pytest with the API mocked: pagination, watermark logic, idempotency.
**Done when:** a backfill loads the full dataset, a second immediate run loads 0 new rows, and pytest passes in CI.

### Phase 4. Silver models (dbt)
Build:
- `stg_inspections`: rename to snake_case, cast types, trim strings, `1900-01-01` → null, blank strings → null, invalid coordinates → null.
- `silver_violations`: latest version of each row (by `_row_id`, newest `_source_updated_at`), one row per violation.
- `silver_inspections`: one row per inspection (`camis` + `inspection_date` + `inspection_type`), with score, grade, violation count, critical-violation flag.
- `silver_restaurants`: one current row per `camis`.
- Rows missing from the latest full refresh are flagged `is_active = false`, not deleted.
- dbt tests: `unique` and `not_null` on keys, `accepted_values` on borough, grade and critical flag.
**Done when:** `dbt build --select silver` passes and row counts are logged in the PR description.

### Phase 5. Gold star schema
Build:
- Facts: `fct_inspections` (grain: one inspection), `fct_violations` (grain: one violation). Incremental models with `merge` on the grain key.
- Dimensions: `dim_restaurant`, `dim_date`, `dim_violation`, `dim_location` (borough, zip).
- `relationships` tests from facts to dimensions.
- Column descriptions in YAML; generate dbt docs and publish them to GitHub Pages.
**Done when:** `dbt build` passes end to end and the lineage graph is live on GitHub Pages.

### Phase 6. Quality gates
Build:
- `dbt source freshness` on Bronze (warn after 8 days, error after 15).
- Singular tests: score is never negative; an A grade never has a score above 13; inspection date is never in the future.
- sqlfluff (dbt templater or jinja templater) and ruff in CI.
- CI runs `dbt build` on a **small sample** (e.g. a `ci` target filtered to a few thousand rows), not the full data.
- Demo: a PR (left unmerged or reverted) that feeds a bad row and shows CI failing. Link it in the README.
**Done when:** CI goes red on bad data and on a renamed source column.

### Phase 7. Weekly automation
Build `pipeline.yml`:
- `schedule:` cron once a week (e.g. Monday 13:00 UTC) + `workflow_dispatch`.
- Steps: ingest → `dbt source freshness` → `dbt build` → `scripts/export_gold.py` → publish exports.
- Export small aggregated Gold tables to Parquet and commit them to a separate `data` branch (so bot commits never touch protected `main`) or attach them to a rolling GitHub Release.
- Write a `status.json` (last run time, rows loaded, test result) alongside the exports.
- On failure: GitHub's failure email is the alert; also open a GitHub Issue automatically.
- README status badge for the workflow.
**Done when:** two scheduled runs succeed with no manual steps.

### Phase 8. Streamlit app
Build in `app/`, reading the exported Parquet files (no Databricks credentials in the app):
- KPIs: inspections, average score, share graded A, critical violation rate.
- Trend of average score by month.
- Cuisine ranking (min sample size filter).
- Borough comparison.
- Restaurant lookup by name.
- "Data last refreshed" from `status.json`.
**YOU DO:** deploy on Streamlit Community Cloud from the repo.
**Done when:** a public demo link works and shows the latest weekly data.

### Phase 9. Release v1.0.0
Build:
- README: one-line pitch, demo link, architecture diagram (Mermaid is fine), how it works per layer, how to run locally, data quirks and how they were handled, decisions, what's next.
- Fill `CHANGELOG.md`. Short demo GIF or video (YOU DO: record it).
- Tag `v1.0.0` and create a GitHub Release.
**Done when:** the tag exists, and a stranger can understand the repo in 2 minutes from the README.

## 7. Definition of done for v1

- [ ] Weekly pipeline runs unattended; badge is green
- [ ] Bronze is append-only and re-runs never duplicate
- [ ] Silver and Gold built by dbt with tests, freshness and lint in CI
- [ ] Public dbt docs and Streamlit demo links
- [ ] Every change merged via PR; `v1.0.0` tagged
- [ ] `docs/DECISIONS.md` covers every phase

## 8. Known risks

| Risk | Handling |
|---|---|
| Free Edition daily compute quota | Weekly runs, small CI samples, no loops |
| Inactive Free Edition accounts can be deleted | Weekly runs keep it active; `setup_databricks.sql` + `--full-refresh` rebuild everything |
| dbt blocked on Free Edition | Found in Phase 2; stop and tell Fan |
| NYC Open Data terms | Publish only aggregated Gold exports, never raw dumps |

## 9. Parked for v1.1 (do not build now)

- Airflow DAG (local Docker) mirroring the pipeline
- Semantic layer (dbt MetricFlow): average score, critical violation rate, share graded A, violations per inspection, re-inspection rate
- AI chatbot that answers only through the semantic layer (read-only, row limit, spend cap; LLM provider still undecided)
