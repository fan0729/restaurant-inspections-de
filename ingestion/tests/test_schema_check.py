from unittest.mock import MagicMock

import pytest

from ingestion.src import schema_check
from ingestion.src.config import BUSINESS_COLUMNS
from ingestion.tests.conftest import FakeResponse

COMPUTED = ":@computed_region_f5dn_yrer"


def session_with_columns(names: list[str]) -> MagicMock:
    session = MagicMock()
    session.get.return_value = FakeResponse({"columns": [{"fieldName": n} for n in names]})
    return session


def test_current_source_schema_passes():
    session = session_with_columns([*BUSINESS_COLUMNS, "location", COMPUTED])
    schema_check.check_schema(session)  # no exception


def test_renamed_column_fails_the_run():
    renamed = [("inspection_score" if c == "score" else c) for c in BUSINESS_COLUMNS]
    with pytest.raises(schema_check.SchemaDriftError, match="score"):
        schema_check.check_schema(session_with_columns(renamed))


def test_dropped_column_fails_the_run():
    dropped = [c for c in BUSINESS_COLUMNS if c != "grade"]
    with pytest.raises(schema_check.SchemaDriftError, match="grade"):
        schema_check.check_schema(session_with_columns(dropped))


def test_new_column_only_warns(caplog):
    session = session_with_columns([*BUSINESS_COLUMNS, "new_field"])
    schema_check.check_schema(session)
    assert "new_field" in caplog.text


def test_compare_ignores_location_and_computed_regions():
    missing, new = schema_check.compare({*BUSINESS_COLUMNS, "location", COMPUTED})
    assert missing == [] and new == []
