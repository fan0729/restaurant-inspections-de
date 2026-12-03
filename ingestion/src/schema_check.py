"""Schema-drift guard: compare the dataset's published columns with what Bronze expects.

A renamed or dropped source column would otherwise arrive as an all-null column
(Socrata omits missing fields from each JSON row) and pass every downstream test.
So a missing expected column fails the run; a new column only logs a warning,
because it is kept in `_extra_json` and nothing breaks.
"""

from __future__ import annotations

import logging

import requests

from ingestion.src import extract
from ingestion.src.config import BUSINESS_COLUMNS, IGNORED_FIELDS, SOCRATA_METADATA_URL

log = logging.getLogger(__name__)


class SchemaDriftError(RuntimeError):
    pass


def source_columns(session: requests.Session | None = None, retries: int = 5) -> set[str]:
    meta = extract._get(session or requests.Session(), {}, retries, 2.0, url=SOCRATA_METADATA_URL)
    return {c["fieldName"] for c in meta["columns"]}


def compare(source: set[str], expected: list[str] = BUSINESS_COLUMNS) -> tuple[list, list]:
    """Return (missing expected columns, new unexpected columns)."""
    missing = sorted(set(expected) - source)
    new = sorted(
        c for c in source - set(expected) - IGNORED_FIELDS if not c.startswith(":@computed_region")
    )
    return missing, new


def check_schema(session: requests.Session | None = None) -> None:
    missing, new = compare(source_columns(session))
    if new:
        log.warning("source has new columns (kept in _extra_json): %s", ", ".join(new))
    if missing:
        raise SchemaDriftError(
            "source is missing expected columns: "
            + ", ".join(missing)
            + ". A column was renamed or dropped upstream; update BUSINESS_COLUMNS "
            "and the dbt staging model together."
        )
    log.info("schema check passed: %d expected columns present", len(BUSINESS_COLUMNS))
