"""Run a .sql file of semicolon-separated statements against the Databricks SQL warehouse.

Usage: python scripts/run_sql.py scripts/setup_databricks.sql
Reads DATABRICKS_HOST, DATABRICKS_HTTP_PATH, DATABRICKS_TOKEN from the environment (or .env).
"""

from __future__ import annotations

import sys
from pathlib import Path

from databricks import sql
from dotenv import load_dotenv

from ingestion.src.config import databricks_settings


def split_statements(text: str) -> list[str]:
    lines = [ln for ln in text.splitlines() if not ln.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


def main(path: str) -> None:
    load_dotenv()
    cfg = databricks_settings()
    statements = split_statements(Path(path).read_text())
    with (
        sql.connect(
            server_hostname=cfg.host, http_path=cfg.http_path, access_token=cfg.token
        ) as conn,
        conn.cursor() as cur,
    ):
        for stmt in statements:
            print(f"-> {stmt.splitlines()[0]} ...")
            cur.execute(stmt)
    print(f"OK: ran {len(statements)} statements from {path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
