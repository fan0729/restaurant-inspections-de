# Decision log

One entry per phase: what was built, the key choice, the alternative rejected, and why.

## Phase 1: Repo foundation
- **Built:** `.gitignore`, `.env.example`, pre-commit (gitleaks, ruff, sqlfluff), PR template, `CHANGELOG.md`, `pyproject.toml`, minimal `ci.yml`.
- **Choice:** a single `pyproject.toml` with a `dev` extra, and ruff for both linting and formatting.
- **Rejected:** `requirements.txt` + flake8/black/isort.
- **Why:** one file and one fast tool are easier to keep up to date. Secret scanning runs both locally (pre-commit) and in CI, so a leaked token is caught even if someone skips the hooks.

## Phase 2: Connection smoke tests
- **Built:** `scripts/setup_databricks.sql` (catalog, bronze/silver/gold schemas, raw-files volume) with a small `run_sql.py` runner; an API check that fetches 5 rows; a dbt project whose `profiles.yml` reads only env vars; a manual `smoke.yml` workflow.
- **Choice:** run setup SQL through `databricks-sql-connector` against the same serverless SQL warehouse dbt uses.
- **Rejected:** the Databricks CLI / Terraform for setup.
- **Why:** one connection method (host + HTTP path + token) for everything keeps the secrets list to three values. The SQL file is idempotent, so the whole workspace can be rebuilt if the Free Edition account is reset.
- **Data finding:** a sample of `:updated_at` values showed the same timestamp for every row (the dataset appears to be republished in bulk). Phase 3 must check whether `:updated_at` is a useful watermark before relying on it.
- **Plan correction:** the plan's `$select=:id,:updated_at,*` is rejected by Socrata ("Star selections must come at the start of the select-list"). The working form is `$select=*,:id,:updated_at`.
- **Data finding:** `:created_at` is also the same recent timestamp for every row, which suggests the dataset is rebuilt daily and `:id` may not be stable across rebuilds. Phase 3 will verify this and, if so, build a natural row key instead of relying on `:id`.

## Phase 3: Bronze ingestion
- **Built:** `python -m ingestion.run` (incremental / `--full-refresh` / `--max-rows` sample). Each run pages the Socrata API (`$order=:id`, 50k pages, retries on 429/5xx), writes one Parquet file to the `bronze.raw_files` volume, then runs an insert-only `MERGE` into `bronze.inspections_raw` (Delta, `delta.appendOnly`). Every run is logged in `bronze._ingestion_state`; complete snapshots refresh `bronze._snapshot_keys`.
- **What profiling found:** the dataset is republished in full every day. All 294,422 rows had the same `:created_at`, `:updated_at` values sat within a few minutes of it, and `record_date` is the extract timestamp. The plan's natural key (camis + date + type + violation code) is not unique, and some rows are exact duplicates.
- **Choice:** dedupe on a content fingerprint, `_row_hash` = SHA-256 of the business columns (excluding `record_date` and system fields) plus an occurrence number for exact duplicates. A row version is inserted only if its fingerprint is new. The `:updated_at` watermark is kept, per plan, but only to skip API calls when nothing was republished. Correctness does not depend on it.
- **Rejected:** `MERGE` on `_row_id` + `_source_updated_at`, as the plan suggested. After a republish every row has a new `:updated_at` (and likely a new `:id`), so each weekly run would append a full duplicate copy of the dataset.
- **Why it matters:** Bronze grows only when inspection data actually changes (e.g. a score adjudicated later), so re-runs and republishes insert 0 rows. A run that sees every source row records the snapshot keys, which Silver uses for `is_active`.
- **Verified in Phase 2:** dbt-databricks connects to the Free Edition serverless SQL warehouse, and `CREATE CATALOG` works there.
- **Dry run on live data (Dec 3, 2026):** 294,422 rows → 294,422 unique fingerprints (225 exact-duplicate groups kept apart by the occurrence number), 22 MB of zstd Parquet. The API is the bottleneck: a full pull took ~12.5 min, so the workflow timeout is 60 min.
- **Results (Dec 3, 2026):** the full backfill inserted 294,422 rows in under 3 min on GitHub Actions. An immediate incremental run fetched 0 rows (watermark), and a second full re-pull fetched 294,422 and inserted **0** (fingerprints).

## Phase 4: Silver models (dbt)
- **Built:** `stg_inspections` (typed 1:1 cleanup), `silver_violations` (current state, grain = row fingerprint), `silver_inspections` (grain = camis + date + type), `silver_restaurants` (grain = camis). Tests: `unique` / `not_null` on keys, `accepted_values` on borough, grade (A/B/C/N/Z/P) and critical flag.
- **Choice:** "current state" is defined with the snapshot table, not by picking the newest `:updated_at` per `:id`. A row version is active if it is in the latest complete snapshot (or loaded after it). An inactive version is dropped if its natural key has an active version (it was superseded, e.g. a re-scored inspection), and kept with `is_active = false` if not (it aged out of the 3-year window).
- **Rejected:** "latest version per `_row_id`" as the plan described. `:id` is regenerated on every daily republish, so it cannot link versions of the same row.
- **Cleaning rules from profiling:** borough `0` → null (279 rows), `1900-01-01` → null date (4,145 not-yet-inspected rows; kept in `silver_restaurants`, excluded from `silver_inspections`), coordinates outside the NYC bounding box (including 0) → null, zip codes that are not 5 digits → null.
- **Environments:** a `generate_schema_name` macro writes `prod` to `silver` / `gold` and every other target to `<target>_silver`, so local (`dev_`) and CI (`ci_`) builds never overwrite production. CI builds against the 2,000-row `ci_bronze` sample.

## Phase 5: Gold star schema
- **Built:** `fct_inspections` (grain: one inspection) and `fct_violations` (grain: one cited violation), plus `dim_restaurant` (type 1, with current grade and latest score), `dim_date` (yyyymmdd key), `dim_violation` (one row per code) and `dim_location` (borough + zip, with an explicit `Unknown` member). `relationships` tests cover every fact-to-dimension key. dbt docs (with the lineage graph) are generated with `--static` and deployed to GitHub Pages by `docs.yml` on every merge that touches `dbt/`.
- **Choice:** the facts are incremental `MERGE` models on their grain key, using dbt-databricks' `matched_condition` (update only when a `record_hash` of all columns changed) and `not_matched_by_source_action = 'delete'` (drop rows that left Silver, e.g. superseded versions). The source of each merge is the full Silver set, which is only ~300k rows, so the merge stays correct without a fragile "changed since" filter. Options confirmed in the installed dbt-databricks 1.13 macros (`materializations/incremental/strategies.sql`).
- **Rejected:** filtering the incremental source with `loaded_at > max(loaded_at)`. Old rows change state without being reloaded (they retire, or are superseded by a re-scored version), so a time filter would leave stale rows in the facts.
- **Also rejected:** a `violation_code` + description key for `dim_violation`. The source rewords descriptions over time, so the key would split one code into several rows; the most recent wording is used instead.

## Phase 6: Quality gates
- **Built:** `dbt source freshness` on `bronze.inspections_raw._loaded_at` (warn after 8 days, error after 15) runs in CI before `dbt build`. Singular tests: score never negative, grade A never above 13 points, no inspection or grade date in the future. A schema-drift guard in ingestion compares the dataset's published columns (Socrata metadata API) with `BUSINESS_COLUMNS` before every run. CI also lints `dbt/tests` with sqlfluff.
- **Data finding:** the live source has one inspection (camis 50050528, 2024-03-05 re-inspection, 2 identical rows) graded A with a score of 27. The other two rules have 0 violations (checked against the API on Dec 3, 2026).
- **Choice:** reviewed exceptions go in a `known_data_exceptions` seed (rule, key, reason); the grade test skips only those rows, so any *new* violation still fails the build. Rejected: lowering the test to `warn` or adding an `error_if > N` threshold, which would quietly let new bad rows through.
- **Choice:** a renamed or dropped source column fails ingestion with `SchemaDriftError`. Without the guard, Socrata simply omits the missing field from each JSON row, so the column would load as all nulls and every downstream test would still pass. New columns only log a warning, since they are kept in `_extra_json`.

## Phase 7: Weekly automation
- **Built:** `pipeline.yml`, every Monday 13:00 UTC plus manual dispatch: ingest → `dbt source freshness` → `dbt build` → `scripts/export_gold.py` → publish. Four small `export_*` dbt models (monthly KPIs by borough, cuisine by year, violation citations by year, one summary row per active restaurant) are written to Parquet with a `status.json` (refresh time, rows loaded, dbt result, run link). A failed run opens a `pipeline-failure` issue, or comments on the open one. README has pipeline and CI badges.
- **Choice:** exports go to a separate `data` branch as a single orphan commit that is force-pushed each week. Bot commits never touch protected `main`, the app reads a stable raw URL, and weekly Parquet files do not pile up in Git history. Rejected: a rolling GitHub Release (asset URLs change on re-upload and need extra API calls to replace), and committing to `main` (would need a ruleset bypass for the bot).
- **Choice:** the exports hold sums and counts, not averages, so the app can combine any borough/year filter and still weight correctly. Only aggregates and per-restaurant summaries are published, never violation-level rows (NYC Open Data terms, plan section 8).
- **Fix found on the way:** GitHub's default `run` shell is `bash -e` without `pipefail`, so `python ... | tee file` passed even when Python failed. Every workflow now sets `defaults.run.shell: bash` (which adds `-o pipefail`). `dbt run-operation` also overwrites `run_results.json`, so the build results are copied before anything else runs.

## Phase 8: Streamlit app
- **Built:** `app/streamlit_app.py` (Streamlit + Plotly) with KPIs (inspections, average score, share graded A, share with a critical violation), monthly score trend (optionally by borough), borough comparison, cuisine ranking with a minimum-inspections slider, top violations, a restaurant name lookup, and "data last refreshed" from `status.json`. Pure pandas logic lives in `app/metrics.py` with 8 unit tests.
- **Choice:** the app reads the Parquet exports straight from the `data` branch's raw URL (cached for an hour), so it needs no Databricks credentials or secrets and keeps working if the Databricks account is down. Rejected: querying Databricks live, which would put a token in the app and spend the Free Edition compute quota on page views.
- **Choice:** every ratio is computed from summed counts after filtering (e.g. `sum(total_score) / sum(scored_inspections)`), never by averaging pre-computed averages, so borough and year filters stay correctly weighted. Tested explicitly.
- **Data finding:** the source keeps about 3 years of history per restaurant, so years before 2023 hold only a few hundred inspections. The year filter defaults to the first year with at least 25% of the busiest year's volume (currently 2023).

## Phase 9: Release v1.0.0
- **Built:** README rewritten so a stranger gets the project in two minutes (pitch, live links, at-a-glance numbers, architecture diagram, per-layer walkthrough, data-quirks table, quality gates, run instructions, key decisions, v1.1 scope); `docs/architecture.md` with the full Mermaid diagram, layer table and workflow list; `CHANGELOG.md` cut as `1.0.0`; tag `v1.0.0` with a GitHub Release.
- **Choice:** the release is tagged only after the plan's Phase 7 bar is met (two unattended scheduled runs), so `v1.0.0` points at a pipeline that has proven it runs on its own. Rejected: tagging as soon as the docs merged, which would have released a pipeline with no scheduled run yet.
- **Choice:** diagrams in Mermaid inside Markdown rather than an exported PNG, so they render on GitHub, diff in PRs and never go stale against a missing source file.
