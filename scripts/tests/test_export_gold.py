from datetime import UTC, datetime

from scripts.export_gold import build_status, dbt_test_summary


def test_dbt_summary_passes_when_nothing_failed():
    results = {"results": [{"status": "success"}, {"status": "pass"}, {"status": "warn"}]}
    summary = dbt_test_summary(results)
    assert summary["result"] == "passed"
    assert summary["counts"] == {"success": 1, "pass": 1, "warn": 1}


def test_dbt_summary_fails_on_error_or_fail():
    assert dbt_test_summary({"results": [{"status": "fail"}]})["result"] == "failed"
    assert dbt_test_summary({"results": [{"status": "error"}]})["result"] == "failed"


def test_status_contains_refresh_time_tables_and_ingestion(monkeypatch):
    monkeypatch.setenv("GITHUB_RUN_ID", "42")
    monkeypatch.setenv("GITHUB_REPOSITORY", "owner/repo")
    status = build_status(
        exported={"export_restaurants": 10},
        ingest={"load_id": "x", "rows_inserted": 5, "rows_fetched": 7, "secret": "no"},
        dbt={"result": "passed", "counts": {"pass": 3}},
        now=datetime(2026, 12, 7, 13, 0, tzinfo=UTC),
    )
    assert status["last_refreshed_at"] == "2026-12-07T13:00:00+00:00"
    assert status["tables"] == {"export_restaurants": 10}
    assert status["ingestion"]["rows_inserted"] == 5
    assert "secret" not in status["ingestion"]
    assert status["run_url"] == "https://github.com/owner/repo/actions/runs/42"
    assert status["dbt_build"]["result"] == "passed"
