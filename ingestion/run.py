"""Bronze ingestion CLI.

    python -m ingestion.run                  # incremental (rows changed since the watermark)
    python -m ingestion.run --full-refresh   # re-pull everything
    python -m ingestion.run --max-rows 2000  # small sample; never moves the watermark

Every run: extract -> fingerprint -> Parquet file in the UC volume -> insert-only MERGE
into bronze.inspections_raw -> one row in bronze._ingestion_state.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import UTC, datetime

from dotenv import load_dotenv

from ingestion.src import extract, load, schema_check, transform, watermark
from ingestion.src.config import databricks_settings

log = logging.getLogger("ingestion")


def run(full_refresh: bool = False, max_rows: int | None = None) -> dict:
    from databricks import sql
    from databricks.sdk import WorkspaceClient

    cfg = databricks_settings()
    workspace = WorkspaceClient(host=f"https://{cfg.host}", token=cfg.token)
    started = datetime.now(UTC)
    load_id = started.strftime("%Y%m%dT%H%M%SZ")
    mode = "sample" if max_rows else ("full_refresh" if full_refresh else "incremental")
    # Fail fast, before touching Databricks, if the source columns drifted.
    schema_check.check_schema()

    with (
        sql.connect(
            server_hostname=cfg.host, http_path=cfg.http_path, access_token=cfg.token
        ) as conn,
        conn.cursor() as cur,
    ):
        for stmt in load.ddl_statements():
            cur.execute(stmt)

        wm_before = watermark.get_watermark(cur)
        wm_filter = None if (full_refresh or max_rows) else wm_before
        source_count = extract.count_rows()
        log.info("mode=%s watermark=%s source_rows=%d", mode, wm_filter, source_count)

        fingerprint = transform.Fingerprinter()
        records: list[dict] = []
        fetched_max: str | None = None
        for page in extract.fetch_pages(watermark=wm_filter, max_rows=max_rows):
            for row in page:
                records.append(transform.to_record(row, fingerprint(row), load_id, started))
                ts = row.get(":updated_at")
                if ts and (fetched_max is None or ts > fetched_max):
                    fetched_max = ts

        rows_fetched = len(records)
        # A run that saw every source row is a complete snapshot (used for is_active).
        full_snapshot = max_rows is None and rows_fetched == source_count
        inserted = 0
        if records:
            path = load.volume_path(load_id)
            load.upload(workspace, path, load.parquet_bytes(transform.to_table(records)))
            inserted = load.merge_into_bronze(cur, path)
            if full_snapshot:
                cur.execute(load.snapshot_sql(path))
        elif full_refresh:
            raise RuntimeError("full refresh fetched 0 rows; refusing to continue")

        summary = {
            "load_id": load_id,
            "mode": mode,
            "status": "success" if not max_rows else "sample",
            "started_at": started,
            "finished_at": datetime.now(UTC),
            "watermark_before": wm_before,
            "watermark_after": None
            if max_rows
            else watermark.next_watermark(wm_before, fetched_max),
            "source_row_count": source_count,
            "rows_fetched": rows_fetched,
            "rows_inserted": inserted,
            "is_full_snapshot": full_snapshot,
        }
        watermark.record_run(cur, **summary)
    return summary


def main() -> int:
    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    for noisy in ("databricks", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--full-refresh", action="store_true")
    parser.add_argument("--max-rows", type=int, default=None)
    args = parser.parse_args()
    summary = run(full_refresh=args.full_refresh, max_rows=args.max_rows)
    printable = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in summary.items()}
    print(json.dumps(printable, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
