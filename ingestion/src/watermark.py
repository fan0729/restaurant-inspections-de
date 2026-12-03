"""Read and record the ingestion watermark in bronze._ingestion_state."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ingestion.src.config import STATE_TABLE


def get_watermark(cursor: Any) -> str | None:
    cursor.execute(
        f"select max(watermark_after) from {STATE_TABLE} "
        "where status = 'success' and watermark_after is not null"
    )
    row = cursor.fetchone()
    return row[0] if row and row[0] else None


def next_watermark(previous: str | None, fetched_max: str | None) -> str | None:
    """The watermark only moves forward."""
    candidates = [w for w in (previous, fetched_max) if w]
    return max(candidates) if candidates else None


def _lit(value: object) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, datetime):
        return f"timestamp'{value.isoformat()}'"
    return "'" + str(value).replace("'", "''") + "'"


def record_run(cursor: Any, **run: object) -> None:
    cols = [
        "load_id", "mode", "status", "started_at", "finished_at", "watermark_before",
        "watermark_after", "source_row_count", "rows_fetched", "rows_inserted",
        "is_full_snapshot",
    ]  # fmt: skip
    values = ", ".join(_lit(run.get(c)) for c in cols)
    cursor.execute(f"insert into {STATE_TABLE} ({', '.join(cols)}) values ({values})")
