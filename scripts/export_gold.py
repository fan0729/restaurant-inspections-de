"""Export the app's Gold tables to Parquet and write status.json.

Usage: python scripts/export_gold.py --out exports [--schema gold]
       [--ingest-summary ingest.json] [--dbt-results dbt/target/run_results.json]

Only the small, aggregated `export_*` models are exported (never raw rows), per the
NYC Open Data terms. Reads DATABRICKS_* from the environment (or .env).
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.parquet as pq
from dotenv import load_dotenv

from ingestion.src.config import CATALOG, databricks_settings

EXPORT_TABLES = [
    "export_monthly_borough",
    "export_cuisine_yearly",
    "export_violations_yearly",
    "export_restaurants",
]


def dbt_test_summary(run_results: dict) -> dict:
    """Count dbt node statuses (pass/warn/error/fail/skip/success) from run_results.json."""
    counts: dict[str, int] = {}
    for result in run_results.get("results", []):
        status = str(result.get("status", "unknown")).lower()
        counts[status] = counts.get(status, 0) + 1
    failed = sum(counts.get(s, 0) for s in ("error", "fail", "runtime error"))
    return {"result": "passed" if failed == 0 else "failed", "counts": counts}


def build_status(
    *,
    exported: dict[str, int],
    ingest: dict | None,
    dbt: dict | None,
    now: datetime,
) -> dict:
    status: dict = {
        "last_refreshed_at": now.isoformat(timespec="seconds"),
        "tables": exported,
        "run_url": None,
        "commit": os.getenv("GITHUB_SHA"),
    }
    if os.getenv("GITHUB_RUN_ID"):
        server = os.getenv("GITHUB_SERVER_URL", "https://github.com")
        status["run_url"] = (
            f"{server}/{os.getenv('GITHUB_REPOSITORY')}/actions/runs/{os.getenv('GITHUB_RUN_ID')}"
        )
    if ingest:
        status["ingestion"] = {
            k: ingest.get(k)
            for k in (
                "load_id",
                "mode",
                "rows_fetched",
                "rows_inserted",
                "source_row_count",
                "is_full_snapshot",
            )
        }
    if dbt:
        status["dbt_build"] = dbt
    return status


def _read_json(path: str | None) -> dict | None:
    if path and Path(path).exists():
        return json.loads(Path(path).read_text())
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="exports")
    parser.add_argument("--schema", default=os.getenv("DBX_GOLD_SCHEMA", "gold"))
    parser.add_argument("--ingest-summary")
    parser.add_argument("--dbt-results")
    args = parser.parse_args()

    from databricks import sql

    load_dotenv()
    cfg = databricks_settings()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    exported: dict[str, int] = {}
    with (
        sql.connect(
            server_hostname=cfg.host, http_path=cfg.http_path, access_token=cfg.token
        ) as conn,
        conn.cursor() as cur,
    ):
        for table in EXPORT_TABLES:
            cur.execute(f"select * from {CATALOG}.{args.schema}.{table}")
            data = cur.fetchall_arrow()
            pq.write_table(data, out / f"{table}.parquet", compression="zstd")
            exported[table] = data.num_rows
            print(f"{table}: {data.num_rows} rows")

    run_results = _read_json(args.dbt_results)
    status = build_status(
        exported=exported,
        ingest=_read_json(args.ingest_summary),
        dbt=dbt_test_summary(run_results) if run_results else None,
        now=datetime.now(UTC),
    )
    (out / "status.json").write_text(json.dumps(status, indent=2, default=str) + "\n")
    print(f"wrote {len(exported)} tables and status.json to {out}")


if __name__ == "__main__":
    main()
