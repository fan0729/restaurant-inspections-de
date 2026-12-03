"""Configuration read from environment variables. Never hard-code secrets."""

from __future__ import annotations

import os
from dataclasses import dataclass

SOCRATA_URL = "https://data.cityofnewyork.us/resource/43nn-pn8j.json"
SOCRATA_METADATA_URL = "https://data.cityofnewyork.us/api/views/43nn-pn8j.json"
CATALOG = os.getenv("DBX_CATALOG", "restaurant_inspections")
BRONZE_SCHEMA = os.getenv("DBX_BRONZE_SCHEMA", "bronze")  # CI uses "ci_bronze"
BRONZE = f"{CATALOG}.{BRONZE_SCHEMA}"
RAW_TABLE = f"{BRONZE}.inspections_raw"
STATE_TABLE = f"{BRONZE}._ingestion_state"
SNAPSHOT_TABLE = f"{BRONZE}._snapshot_keys"
VOLUME = f"{BRONZE}.raw_files"
VOLUME_DIR = f"/Volumes/{CATALOG}/{BRONZE_SCHEMA}/raw_files/inspections"

# DEMO ONLY (never merged): pretends the API renamed grade_date -> grade_issued_date,
# so the schema-drift check sees an expected column the source does not publish.
# Source columns kept in Bronze, all as raw strings. Anything else the API returns
# (new columns, nested `location`, computed regions) goes into `_extra_json`.
BUSINESS_COLUMNS = [
    "camis", "dba", "boro", "building", "street", "zipcode", "phone",
    "cuisine_description", "inspection_date", "action", "violation_code",
    "violation_description", "critical_flag", "score", "grade", "grade_issued_date",
    "record_date", "inspection_type", "latitude", "longitude", "community_board",
    "council_district", "census_tract", "bin", "bbl", "nta",
]  # fmt: skip

# Columns that change on every daily republish without the data changing.
# They are stored but excluded from the row fingerprint.
VOLATILE_COLUMNS = {"record_date"}
IGNORED_FIELDS = {"location"}  # derivable from latitude/longitude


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
