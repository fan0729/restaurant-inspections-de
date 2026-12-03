"""Page through the Socrata API, optionally filtered by an :updated_at watermark."""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator

import requests

from ingestion.src.config import SOCRATA_URL, socrata_headers

log = logging.getLogger(__name__)

PAGE_SIZE = 50_000
RETRY_STATUSES = {429, 500, 502, 503, 504}


def build_params(offset: int, page_size: int, watermark: str | None) -> dict[str, str]:
    params = {
        "$select": "*,:id,:updated_at",
        "$order": ":id",
        "$limit": str(page_size),
        "$offset": str(offset),
    }
    if watermark:
        params["$where"] = f":updated_at > '{watermark}'"
    return params


def _get(
    http: requests.Session,
    params: dict[str, str],
    retries: int,
    backoff: float,
    url: str = SOCRATA_URL,
):
    for attempt in range(1, retries + 1):
        try:
            resp = http.get(url, params=params, headers=socrata_headers(), timeout=120)
            if resp.status_code in RETRY_STATUSES:
                raise requests.HTTPError(f"retryable status {resp.status_code}", response=resp)
            resp.raise_for_status()
            return resp.json()
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status is not None and status not in RETRY_STATUSES:
                raise
            if attempt == retries:
                raise
            wait = backoff * 2 ** (attempt - 1)
            log.warning("API call failed (%s), retry %d/%d in %.0fs", exc, attempt, retries, wait)
            time.sleep(wait)
    raise AssertionError("unreachable")


def count_rows(session: requests.Session | None = None, retries: int = 5) -> int:
    http = session or requests.Session()
    rows = _get(http, {"$select": "count(*) AS n"}, retries, 2.0)
    return int(rows[0]["n"])


def fetch_pages(
    watermark: str | None = None,
    page_size: int = PAGE_SIZE,
    max_rows: int | None = None,
    session: requests.Session | None = None,
    retries: int = 5,
    backoff: float = 2.0,
) -> Iterator[list[dict]]:
    """Yield pages of rows until the API returns a short page (or max_rows is reached)."""
    http = session or requests.Session()
    offset = 0
    while True:
        size = page_size if max_rows is None else min(page_size, max_rows - offset)
        if size <= 0:
            return
        page = _get(http, build_params(offset, size, watermark), retries, backoff)
        if page:
            yield page
        log.info("fetched %d rows at offset %d", len(page), offset)
        if len(page) < size:
            return
        offset += len(page)
