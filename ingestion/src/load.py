"""Land a Parquet file in the Unity Catalog volume and merge it into Bronze."""

from __future__ import annotations

import io
import logging
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from ingestion.src.config import (
    BUSINESS_COLUMNS,
    RAW_TABLE,
    SNAPSHOT_TABLE,
    STATE_TABLE,
    VOLUME,
    VOLUME_DIR,
)

log = logging.getLogger(__name__)


def ddl_statements() -> list[str]:
    business = ",\n  ".join(f"{c} string" for c in BUSINESS_COLUMNS)
    schema = RAW_TABLE.rsplit(".", 1)[0]
    return [
        f"create schema if not exists {schema}",
        f"create volume if not exists {VOLUME}",
        f"""create table if not exists {RAW_TABLE} (
  {business},
  _extra_json string,
  _row_id string comment 'Socrata :id (not stable across republishes)',
  _source_updated_at string comment 'Socrata :updated_at',
  _row_hash string not null comment 'Fingerprint of business content + occurrence',
  _load_id string not null,
  _loaded_at timestamp not null
) using delta
comment 'Append-only raw NYC restaurant inspection rows, one row per new row version'
tblproperties ('delta.appendOnly' = 'true')""",
        f"""create table if not exists {STATE_TABLE} (
  load_id string not null,
  mode string not null,
  status string not null,
  started_at timestamp,
  finished_at timestamp,
  watermark_before string,
  watermark_after string,
  source_row_count bigint,
  rows_fetched bigint,
  rows_inserted bigint,
  is_full_snapshot boolean
) using delta
comment 'One row per ingestion run; the watermark is the max watermark_after of successful runs'""",
        f"""create table if not exists {SNAPSHOT_TABLE} (
  _load_id string not null,
  _row_hash string not null
) using delta
comment 'Row fingerprints present in the most recent complete snapshot (for is_active)'""",
    ]


def parquet_bytes(table: pa.Table) -> bytes:
    buf = io.BytesIO()
    pq.write_table(table, buf, compression="zstd")
    return buf.getvalue()


def volume_path(load_id: str) -> str:
    return f"{VOLUME_DIR}/load_id={load_id}/part-0.parquet"


def upload(workspace: Any, path: str, data: bytes) -> None:
    workspace.files.upload(path, io.BytesIO(data), overwrite=True)
    log.info("uploaded %.1f MB to %s", len(data) / 1e6, path)


def merge_sql(path: str) -> str:
    """Insert-only MERGE keyed on the fingerprint: re-running a load inserts nothing."""
    return f"""merge into {RAW_TABLE} as t
using (select * from read_files('{path}', format => 'parquet')) as s
on t._row_hash = s._row_hash
when not matched then insert *"""


def snapshot_sql(path: str) -> str:
    return f"""insert overwrite {SNAPSHOT_TABLE}
select _load_id, _row_hash from read_files('{path}', format => 'parquet')"""


def merge_into_bronze(cursor: Any, path: str) -> int:
    cursor.execute(merge_sql(path))
    result = cursor.fetchone()
    inserted = int(_field(result, "num_inserted_rows", 3) or 0)
    log.info("merged %s: %d new rows", path, inserted)
    return inserted


def _field(row: Any, name: str, index: int) -> Any:
    if row is None:
        return 0
    try:
        return row[name]
    except (KeyError, TypeError, IndexError):
        return row[index]
