"""Turn raw API rows into Bronze records with metadata and a stable fingerprint."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime

import pyarrow as pa

from ingestion.src.config import BUSINESS_COLUMNS, IGNORED_FIELDS, VOLATILE_COLUMNS

SYSTEM_FIELDS = {":id", ":updated_at"}

BRONZE_SCHEMA = pa.schema(
    [pa.field(c, pa.string()) for c in BUSINESS_COLUMNS]
    + [
        pa.field("_extra_json", pa.string()),
        pa.field("_row_id", pa.string()),
        pa.field("_source_updated_at", pa.string()),
        pa.field("_row_hash", pa.string()),
        pa.field("_load_id", pa.string()),
        pa.field("_loaded_at", pa.timestamp("us", tz="UTC")),
    ]
)


def content_hash(row: dict) -> str:
    """SHA-256 of the business content, ignoring system and volatile fields."""
    content = {c: row.get(c) for c in BUSINESS_COLUMNS if c not in VOLATILE_COLUMNS}
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class Fingerprinter:
    """Gives each row a fingerprint that is stable across daily republishes.

    The source has exact duplicate rows, so identical content gets an occurrence
    number (#1, #2, ...). Counting is done in content-hash order of arrival, which
    is fine because duplicates are indistinguishable anyway.
    """

    def __init__(self) -> None:
        self._seen: Counter[str] = Counter()

    def __call__(self, row: dict) -> str:
        h = content_hash(row)
        self._seen[h] += 1
        return hashlib.sha256(f"{h}#{self._seen[h]}".encode()).hexdigest()


def to_record(row: dict, fingerprint: str, load_id: str, loaded_at: datetime) -> dict:
    record = {c: _as_str(row.get(c)) for c in BUSINESS_COLUMNS}
    extra = {
        k: v
        for k, v in row.items()
        if k not in BUSINESS_COLUMNS
        and k not in SYSTEM_FIELDS
        and k not in IGNORED_FIELDS
        and not k.startswith(":@computed_region")
    }
    record["_extra_json"] = json.dumps(extra, sort_keys=True) if extra else None
    record["_row_id"] = row.get(":id")
    record["_source_updated_at"] = row.get(":updated_at")
    record["_row_hash"] = fingerprint
    record["_load_id"] = load_id
    record["_loaded_at"] = loaded_at
    return record


def to_table(records: list[dict]) -> pa.Table:
    return pa.Table.from_pylist(records, schema=BRONZE_SCHEMA)


def _as_str(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, sort_keys=True)
