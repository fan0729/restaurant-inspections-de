from unittest.mock import MagicMock

from ingestion.src import smoke_check


def test_fetch_sample_requests_system_fields():
    session = MagicMock()
    session.get.return_value.json.return_value = [{":id": "row-1", ":updated_at": "x"}]
    rows = smoke_check.fetch_sample(1, session=session)

    assert rows == [{":id": "row-1", ":updated_at": "x"}]
    params = session.get.call_args.kwargs["params"]
    assert params["$select"] == "*,:id,:updated_at"
    assert params["$order"] == ":id"
    assert params["$limit"] == "1"
