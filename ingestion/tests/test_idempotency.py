"""Idempotency: the Bronze MERGE is insert-only on the row fingerprint.

The Databricks side is simulated with an in-memory table that applies the same rule
as the generated SQL (insert rows whose _row_hash is not already present).
"""

from datetime import UTC, datetime

from ingestion.src import load, transform, watermark
from ingestion.tests.conftest import make_row


def simulate_load(bronze: dict[str, dict], rows: list[dict], load_id: str) -> int:
    fp = transform.Fingerprinter()
    now = datetime.now(UTC)
    inserted = 0
    for row in rows:
        rec = transform.to_record(row, fp(row), load_id, now)
        if rec["_row_hash"] not in bronze:
            bronze[rec["_row_hash"]] = rec
            inserted += 1
    return inserted


def test_merge_sql_is_insert_only_on_fingerprint():
    sql = load.merge_sql("/Volumes/x/y/z/f.parquet").lower()
    assert "on t._row_hash = s._row_hash" in sql
    assert "when not matched then insert" in sql
    assert "when matched" not in sql
    assert "update" not in sql and "delete" not in sql


def test_rerun_same_data_inserts_nothing():
    rows = [make_row(i) for i in range(50)] + [make_row(7)]  # includes an exact duplicate
    bronze: dict[str, dict] = {}
    assert simulate_load(bronze, rows, "L1") == 51
    assert simulate_load(bronze, rows, "L2") == 0
    assert len(bronze) == 51


def test_republish_with_new_ids_and_timestamps_inserts_nothing():
    rows = [make_row(i) for i in range(20)]
    republished = [
        {**r, ":id": r[":id"] + "-new", ":updated_at": "2026-12-09T23:00:00.000Z",
         "record_date": "2026-12-09T06:00:00.000"}
        for r in rows
    ]  # fmt: skip
    bronze: dict[str, dict] = {}
    simulate_load(bronze, rows, "L1")
    assert simulate_load(bronze, republished, "L2") == 0


def test_changed_score_inserts_one_new_version():
    rows = [make_row(i) for i in range(20)]
    bronze: dict[str, dict] = {}
    simulate_load(bronze, rows, "L1")
    changed = rows[:5] + [make_row(5, score="28")] + rows[6:]
    assert simulate_load(bronze, changed, "L2") == 1


def test_watermark_only_moves_forward():
    assert watermark.next_watermark(None, None) is None
    assert watermark.next_watermark(None, "2026-12-02T23:17:00Z") == "2026-12-02T23:17:00Z"
    assert watermark.next_watermark("2026-12-09T00:00:00Z", "2026-12-02T00:00:00Z") == (
        "2026-12-09T00:00:00Z"
    )
    assert watermark.next_watermark("2026-12-02T00:00:00Z", None) == "2026-12-02T00:00:00Z"


def test_record_run_escapes_values():
    executed = []

    class Cur:
        def execute(self, sql):
            executed.append(sql)

    watermark.record_run(Cur(), load_id="L'1", mode="incremental", status="success",
                         rows_fetched=3, is_full_snapshot=True)  # fmt: skip
    assert "'L''1'" in executed[0]
    assert ", 3," in executed[0] and "true" in executed[0]
