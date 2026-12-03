from unittest.mock import MagicMock

import pytest
import requests

from ingestion.src import extract
from ingestion.tests.conftest import FakeResponse, make_row


def test_paginates_until_short_page(paged_api):
    session = paged_api([make_row(i) for i in range(25)])
    pages = list(extract.fetch_pages(page_size=10, session=session))

    assert [len(p) for p in pages] == [10, 10, 5]
    offsets = [c.kwargs["params"]["$offset"] for c in session.get.call_args_list]
    assert offsets == ["0", "10", "20"]


def test_exact_multiple_ends_with_empty_page(paged_api):
    session = paged_api([make_row(i) for i in range(20)])
    pages = list(extract.fetch_pages(page_size=10, session=session))

    assert [len(p) for p in pages] == [10, 10]
    assert session.get.call_count == 3


def test_orders_by_id_and_selects_system_fields():
    params = extract.build_params(0, 100, None)
    assert params["$order"] == ":id"
    assert params["$select"] == "*,:id,:updated_at"
    assert "$where" not in params


def test_watermark_filters_rows(paged_api):
    rows = [make_row(i) for i in range(10)]
    session = paged_api(rows)
    fetched = [
        r for p in extract.fetch_pages(watermark=rows[6][":updated_at"], session=session) for r in p
    ]

    assert {r[":id"] for r in fetched} == {"row-000007", "row-000008", "row-000009"}
    assert session.get.call_args.kwargs["params"]["$where"] == (
        f":updated_at > '{rows[6][':updated_at']}'"
    )


def test_max_rows_caps_fetch(paged_api):
    session = paged_api([make_row(i) for i in range(25)])
    fetched = [
        r for p in extract.fetch_pages(page_size=10, max_rows=15, session=session) for r in p
    ]
    assert len(fetched) == 15


def test_retries_on_503_then_succeeds(monkeypatch):
    monkeypatch.setattr(extract.time, "sleep", lambda s: None)
    session = MagicMock()
    session.get.side_effect = [FakeResponse({}, 503), FakeResponse([make_row(1)])]
    pages = list(extract.fetch_pages(page_size=10, session=session))
    assert len(pages[0]) == 1
    assert session.get.call_count == 2


def test_does_not_retry_on_400(monkeypatch):
    monkeypatch.setattr(extract.time, "sleep", lambda s: None)
    session = MagicMock()
    session.get.return_value = FakeResponse({"message": "bad"}, 400)
    with pytest.raises(requests.HTTPError):
        list(extract.fetch_pages(session=session))
    assert session.get.call_count == 1
