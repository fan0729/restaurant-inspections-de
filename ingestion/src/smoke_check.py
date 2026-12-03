"""Smoke test: fetch a handful of rows from the NYC Open Data API.

Usage: python -m ingestion.src.smoke_check [--limit 5]
"""

from __future__ import annotations

import argparse
import sys

import requests
from dotenv import load_dotenv

from ingestion.src.config import SOCRATA_URL, socrata_headers


def fetch_sample(limit: int = 5, session: requests.Session | None = None) -> list[dict]:
    http = session or requests.Session()
    params = {"$select": "*,:id,:updated_at", "$order": ":id", "$limit": str(limit)}
    resp = http.get(SOCRATA_URL, params=params, headers=socrata_headers(), timeout=30)
    resp.raise_for_status()
    return resp.json()


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    rows = fetch_sample(args.limit)
    if len(rows) != args.limit:
        print(f"FAIL: expected {args.limit} rows, got {len(rows)}")
        return 1
    missing = [r for r in rows if ":id" not in r or ":updated_at" not in r]
    if missing:
        print("FAIL: system fields :id / :updated_at missing")
        return 1
    for r in rows:
        print(f"{r[':id']}  camis={r.get('camis')}  {r.get('dba')!r}  {r.get('inspection_date')}")
    print(f"OK: fetched {len(rows)} rows from {SOCRATA_URL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
