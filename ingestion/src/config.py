"""Configuration read from environment variables. Never hard-code secrets."""

from __future__ import annotations

import os
from dataclasses import dataclass

SOCRATA_URL = "https://data.cityofnewyork.us/resource/43nn-pn8j.json"
CATALOG = os.getenv("DBX_CATALOG", "restaurant_inspections")


@dataclass(frozen=True)
class DatabricksSettings:
    host: str
    http_path: str
    token: str


def _require(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def databricks_settings() -> DatabricksSettings:
    host = _require("DATABRICKS_HOST").removeprefix("https://").rstrip("/")
    return DatabricksSettings(
        host=host,
        http_path=_require("DATABRICKS_HTTP_PATH"),
        token=_require("DATABRICKS_TOKEN"),
    )


def socrata_headers() -> dict[str, str]:
    token = os.getenv("SOCRATA_APP_TOKEN", "").strip()
    return {"X-App-Token": token} if token else {}
