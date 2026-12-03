# Architecture

```mermaid
flowchart LR
    subgraph SOURCE["NYC Open Data"]
        API["Socrata API<br/>dataset 43nn-pn8j<br/>about 294k rows, republished daily"]
    end

    subgraph ACTIONS["GitHub Actions: weekly cron, Mondays 13:00 UTC"]
        ING["ingestion/run.py<br/>schema-drift check<br/>paged extract + fingerprint"]
        DBT["dbt build<br/>freshness + tests"]
        EXP["scripts/export_gold.py"]
        FAIL["GitHub Issue<br/>if any step fails"]
    end

    subgraph DATABRICKS["Databricks Free Edition: Unity Catalog, Delta"]
        VOL[("bronze.raw_files<br/>Parquet per run")]
        BR[("bronze.inspections_raw<br/>append-only")]
        SI[("silver<br/>violations, inspections, restaurants")]
        GO[("gold<br/>star schema + export tables")]
    end

    subgraph PUBLISHED["Published"]
        DATA["data branch<br/>Parquet + status.json"]
        APP["Streamlit app"]
        DOCS["dbt docs<br/>GitHub Pages"]
    end

    API --> ING --> VOL -->|"insert-only MERGE on _row_hash"| BR
    BR --> DBT --> SI --> GO
    GO --> EXP --> DATA --> APP
    DBT -.-> DOCS
    DBT -.-> FAIL
```

## Layers

| Layer | Where | Grain | What happens |
|---|---|---|---|
| Bronze | `bronze.inspections_raw` (Delta, `appendOnly`) | one row per distinct row version | Every source column kept as a string. A row is inserted only if its content fingerprint (`_row_hash`) is new, so re-runs and daily republishes add nothing. Each run is logged in `_ingestion_state`; complete pulls refresh `_snapshot_keys`. |
| Staging | `silver.stg_inspections` (view) | 1:1 with Bronze | snake_case names, types, trimmed strings, placeholders (`1900-01-01`, borough `0`, coordinates outside NYC, bad zips) to null. |
| Silver | `silver.silver_*` (tables) | violation row / inspection / restaurant | Current state: rows in the latest snapshot are active; superseded versions are dropped; rows that aged out are kept with `is_active = false`. |
| Gold | `gold.fct_*`, `gold.dim_*` | inspection, cited violation; dimensions | Star schema. Facts are incremental `MERGE` models (update on changed `record_hash`, delete rows gone from Silver). |
| Exports | `gold.export_*` → `data` branch | month × borough, cuisine × year, code × year, restaurant | Small aggregates with sums and counts (not averages), read by the app. |

## Environments

`generate_schema_name` writes the `prod` target to `silver` / `gold`, and any other target to `<target>_silver` / `<target>_gold`. CI loads a 2,000-row sample into `ci_bronze` and builds `ci_silver` / `ci_gold`, so pull requests never touch production tables.

## Workflows

| Workflow | Trigger | Does |
|---|---|---|
| `ci.yml` | every PR, push to `main` | gitleaks, ruff, sqlfluff, pytest; sample load (twice, proving 0 duplicates), freshness, `dbt build`, export check |
| `pipeline.yml` | Mondays 13:00 UTC, manual | ingest → freshness → build → export → publish to `data`; issue on failure |
| `docs.yml` | merges touching `dbt/` | `dbt docs generate --static` → GitHub Pages |
| `ingest.yml`, `dbt.yml`, `smoke.yml` | manual | one-off backfill, prod build, connection checks |
