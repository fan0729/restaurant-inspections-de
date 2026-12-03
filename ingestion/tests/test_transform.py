from datetime import UTC, datetime

from ingestion.src import transform
from ingestion.tests.conftest import make_row

NOW = datetime(2026, 12, 3, tzinfo=UTC)


def test_hash_ignores_system_and_volatile_fields():
    a = make_row(1)
    b = make_row(1, **{":id": "row-other", ":updated_at": "2027-01-01T00:00:00Z"})
    b["record_date"] = "2027-01-01T06:00:00.000"
    assert transform.content_hash(a) == transform.content_hash(b)


def test_hash_changes_when_business_data_changes():
    assert transform.content_hash(make_row(1)) != transform.content_hash(make_row(1, score="30"))


def test_exact_duplicates_get_distinct_but_stable_fingerprints():
    dup = make_row(1)
    first_run = transform.Fingerprinter()
    fps1 = [first_run(dup), first_run(dict(dup))]
    second_run = transform.Fingerprinter()
    fps2 = [second_run(dict(dup)), second_run(dict(dup))]

    assert fps1[0] != fps1[1]
    assert fps1 == fps2  # a republish produces the same fingerprints


def test_record_has_metadata_and_extra_json():
    row = make_row(1, new_column="surprise")
    rec = transform.to_record(row, "fp", "L1", NOW)

    assert rec["_row_id"] == "row-000001"
    assert rec["_source_updated_at"] == row[":updated_at"]
    assert rec["_row_hash"] == "fp" and rec["_load_id"] == "L1" and rec["_loaded_at"] == NOW
    assert rec["_extra_json"] == '{"new_column": "surprise"}'
    assert "location" not in rec


def test_to_table_matches_bronze_schema():
    rec = transform.to_record(make_row(1), "fp", "L1", NOW)
    table = transform.to_table([rec])
    assert table.schema == transform.BRONZE_SCHEMA
    assert table.num_rows == 1
