"""Response caps and pagination on the list endpoints (SEC-10).

Every list endpoint keeps its bare-array body so the dashboard needs no change;
the window, the total and the next link are advertised in headers.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from xray import pipeline
from xray.api.app import create_app

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"
LISTS = ("/api/dead", "/api/rules", "/api/programs")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    snapshot = tmp_path_factory.mktemp("limits-snap")
    pipeline.analyze(FX, snapshot)
    return TestClient(create_app(snapshot))


@pytest.fixture(scope="module")
def totals(client) -> dict[str, int]:
    totals = {}
    for path in LISTS:
        response = client.get(path)
        assert response.status_code == 200
        totals[path] = len(response.json())
    return totals


@pytest.mark.parametrize("path", LISTS)
def test_defaults_return_every_row_for_a_small_snapshot(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert isinstance(response.json(), list)
    assert response.headers["x-total-count"] == str(len(response.json()))
    assert response.headers["x-offset"] == "0"
    assert response.headers["x-limit"] == "500"
    assert "link" not in response.headers


@pytest.mark.parametrize("path", LISTS)
def test_limit_windows_the_list_and_points_at_the_next_page(client, totals, path):
    total = totals[path]
    response = client.get(path, params={"limit": 1})
    assert response.status_code == 200
    assert len(response.json()) == min(1, total)
    assert response.headers["x-total-count"] == str(total)
    assert response.headers["x-limit"] == "1"
    assert response.headers["x-offset"] == "0"
    if total > 1:
        assert response.headers["link"] == f'<{path}?limit=1&offset=1>; rel="next"'
    else:
        assert "link" not in response.headers


@pytest.mark.parametrize("path", LISTS)
def test_a_page_is_the_matching_slice_of_the_full_list(client, path):
    full = client.get(path).json()
    page = client.get(path, params={"limit": 2, "offset": 1}).json()
    assert page == full[1:3]


@pytest.mark.parametrize("path", LISTS)
def test_offset_past_the_end_is_empty_but_reports_the_total(client, totals, path):
    response = client.get(path, params={"offset": 10_000})
    assert response.status_code == 200
    assert response.json() == []
    assert response.headers["x-total-count"] == str(totals[path])
    assert response.headers["x-offset"] == "10000"
    assert "link" not in response.headers


@pytest.mark.parametrize("path", LISTS)
def test_the_maximum_page_size_is_accepted(client, path):
    response = client.get(path, params={"limit": 1000})
    assert response.status_code == 200
    assert response.headers["x-limit"] == "1000"
    assert "link" not in response.headers


@pytest.mark.parametrize("path", LISTS)
@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 1001},
        {"limit": "many"},
        {"offset": -1},
    ],
)
def test_out_of_range_windows_are_rejected(client, path, params):
    assert client.get(path, params=params).status_code == 422
