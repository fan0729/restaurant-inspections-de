from __future__ import annotations

from unittest.mock import MagicMock

import pytest


def make_row(i: int, **overrides) -> dict:
    row = {
        ":id": f"row-{i:06d}",
        ":updated_at": f"2026-12-02T23:17:{i % 60:02d}.000Z",
        "camis": str(50000000 + i),
        "dba": f"Restaurant {i}",
        "boro": "Brooklyn",
        "inspection_date": "2026-02-10T00:00:00.000",
        "inspection_type": "Cycle Inspection / Initial Inspection",
        "violation_code": "10D",
        "score": "12",
        "grade": "A",
        "record_date": "2026-12-02T06:00:19.000",
        "location": {"type": "Point", "coordinates": [-74.0, 40.6]},
    }
    row.update(overrides)
    return row


class FakeResponse:
    def __init__(self, payload, status: int = 200):
        self._payload = payload
        self.status_code = status

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"{self.status_code}", response=self)


@pytest.fixture
def paged_api():
    """A fake requests.Session serving `rows` honouring $limit / $offset / $where."""

    def _factory(rows: list[dict]):
        session = MagicMock()

        def get(url, params=None, headers=None, timeout=None):
            data = sorted(rows, key=lambda r: r[":id"])
            where = params.get("$where")
            if where:
                wm = where.split("'")[1]
                data = [r for r in data if r[":updated_at"] > wm]
            off, lim = int(params["$offset"]), int(params["$limit"])
            return FakeResponse(data[off : off + lim])

        session.get.side_effect = get
        return session

    return _factory
