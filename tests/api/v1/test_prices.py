import asyncio
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_session_dependency
from app.api.main import create_app
from app.core.config import get_settings
from app.core.models import Price


def client_with_database(db_sessions):
    async def override_session():
        async with db_sessions() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_session_dependency] = override_session

    async def setup():
        async with db_sessions() as session:
            session.add_all(
                [
                    Price(
                        ticker="btc_usd", price=100.0, timestamp=datetime.fromtimestamp(100, UTC)
                    ),
                    Price(
                        ticker="btc_usd", price=110.0, timestamp=datetime.fromtimestamp(200, UTC)
                    ),
                ]
            )
            await session.commit()

    asyncio.run(setup())
    return TestClient(app)


@pytest.fixture
def client(db_sessions):
    client = client_with_database(db_sessions)
    yield client
    client.app.dependency_overrides.clear()


def test_all_prices_by_ticker(client):
    response = client.get("/api/v1/prices", params={"ticker": "btc_usd"})
    assert response.status_code == 200
    timestamps = {
        datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00")) for row in response.json()
    }
    assert timestamps == {datetime.fromtimestamp(100, UTC), datetime.fromtimestamp(200, UTC)}


def test_latest_price(client):
    response = client.get("/api/v1/prices/latest?ticker=btc_usd")
    assert response.status_code == 200
    assert response.json()["price"] == 110.0


def test_history_datetime_filter_is_inclusive(client):
    response = client.get(
        "/api/v1/prices/history",
        params={
            "ticker": "btc_usd",
            "from_time": "1970-01-01T00:01:40Z",
            "to_time": "1970-01-01T00:01:40Z",
        },
    )
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert datetime.fromisoformat(
        response.json()[0]["timestamp"].replace("Z", "+00:00")
    ) == datetime.fromtimestamp(100, UTC)


def test_ticker_required_and_validated(client):
    assert client.get("/api/v1/prices").status_code == 422
    normalized_ticker = client.get("/api/v1/prices?ticker=BTC_USD")
    assert normalized_ticker.status_code == 200
    invalid_ticker = client.get("/api/v1/prices?ticker=doge_usd")
    assert invalid_ticker.status_code == 422
    assert invalid_ticker.json()["code"] == "invalid_ticker"
    assert invalid_ticker.json()["detail"] == "ticker not supported"
    invalid_range = client.get(
        "/api/v1/prices/history",
        params={
            "ticker": "btc_usd",
            "from_time": "1970-01-01T00:00:02Z",
            "to_time": "1970-01-01T00:00:01Z",
        },
    )
    assert invalid_range.status_code == 422
    assert invalid_range.json()["code"] == "invalid_time_range"


def test_history_rejects_timezone_naive_datetime(client):
    response = client.get(
        "/api/v1/prices/history",
        params={"ticker": "btc_usd", "from_time": "2026-12-08T10:00:00"},
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "timezone_aware"


def test_latest_missing_data_returns_404(client):
    response = client.get("/api/v1/prices/latest?ticker=eth_usd")
    assert response.status_code == 404
    assert response.json()["code"] == "price_not_found"


@pytest.mark.parametrize("path", ["/api/v1/prices", "/api/v1/prices/history"])
def test_list_endpoints_accept_limit_and_offset(client, path):
    first = client.get(path, params={"ticker": "btc_usd", "limit": 1})
    second = client.get(path, params={"ticker": "btc_usd", "limit": 1, "offset": 1})
    beyond_end = client.get(path, params={"ticker": "btc_usd", "limit": 1, "offset": 2})

    assert first.status_code == second.status_code == beyond_end.status_code == 200
    assert [row["price"] for row in first.json()] == [100]
    assert [row["price"] for row in second.json()] == [110]
    assert beyond_end.json() == []


@pytest.mark.parametrize("path", ["/api/v1/prices", "/api/v1/prices/history"])
@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": -1},
        {"limit": "abc"},
        {"limit": "1.5"},
        {"offset": -1},
        {"offset": "abc"},
        {"offset": "1.5"},
        {"offset": 10**30},
        {"offset": 2**63},
    ],
)
def test_list_endpoints_reject_invalid_pagination(client, path, params):
    response = client.get(path, params={"ticker": "btc_usd", **params})

    assert response.status_code == 422


@pytest.mark.parametrize("path", ["/api/v1/prices", "/api/v1/prices/history"])
def test_list_endpoints_enforce_maximum_page_size(client, path):
    maximum = get_settings().api_max_page_size
    valid = client.get(path, params={"ticker": "btc_usd", "limit": maximum})
    invalid = client.get(path, params={"ticker": "btc_usd", "limit": maximum + 1})

    assert valid.status_code == 200
    assert invalid.status_code == 422


@pytest.mark.parametrize("path", ["/api/v1/prices", "/api/v1/prices/history"])
def test_list_endpoints_enforce_maximum_offset(client, path):
    maximum = get_settings().api_max_offset
    valid = client.get(path, params={"ticker": "btc_usd", "offset": maximum})
    invalid = client.get(path, params={"ticker": "btc_usd", "offset": maximum + 1})
    assert valid.status_code == 200
    assert valid.json() == []
    assert invalid.status_code == 422


@pytest.mark.parametrize("path", ["/api/v1/prices", "/api/v1/prices/history"])
def test_list_endpoints_bound_default_page_size(client, db_sessions, path):
    default = get_settings().api_default_page_size

    async def insert_prices():
        async with db_sessions() as session:
            session.add_all(
                [
                    Price(
                        ticker="btc_usd",
                        price=1000 + index,
                        timestamp=datetime.fromtimestamp(1000 + index, UTC),
                    )
                    for index in reversed(range(default + 1))
                ]
            )
            await session.commit()

    asyncio.run(insert_prices())
    first = client.get(path, params={"ticker": "btc_usd"})
    second = client.get(path, params={"ticker": "btc_usd", "offset": default})

    assert first.status_code == second.status_code == 200
    expected = [100, 110, *range(1000, 1000 + default + 1)]
    assert [row["price"] for row in first.json()] == expected[:default]
    assert [row["price"] for row in second.json()] == expected[default : default * 2]


@pytest.mark.parametrize("path", ["/api/v1/prices", "/api/v1/prices/history"])
def test_list_endpoints_break_timestamp_ties_by_id(client, db_sessions, path):
    async def insert_prices():
        async with db_sessions() as session:
            session.add_all(
                [
                    Price(ticker="btc_usd", price=101, timestamp=datetime.fromtimestamp(100, UTC)),
                    Price(ticker="btc_usd", price=102, timestamp=datetime.fromtimestamp(100, UTC)),
                    Price(ticker="eth_usd", price=999, timestamp=datetime.fromtimestamp(100, UTC)),
                ]
            )
            await session.commit()

    asyncio.run(insert_prices())
    pages = [
        client.get(path, params={"ticker": "btc_usd", "limit": 1, "offset": offset})
        for offset in range(4)
    ]

    assert all(response.status_code == 200 for response in pages)
    assert [response.json()[0]["price"] for response in pages] == [100, 101, 102, 110]


def test_history_filters_are_applied_before_pagination(client):
    response = client.get(
        "/api/v1/prices/history",
        params={
            "ticker": "btc_usd",
            "from_time": "1970-01-01T00:03:20Z",
            "to_time": "1970-01-01T00:03:20Z",
            "limit": 1,
            "offset": 1,
        },
    )

    assert response.status_code == 200
    assert response.json() == []


def test_openapi_documents_pagination_on_list_endpoints():
    schema = create_app().openapi()
    settings = get_settings()

    for path in ["/api/v1/prices", "/api/v1/prices/history"]:
        parameters = {
            parameter["name"]: parameter["schema"]
            for parameter in schema["paths"][path]["get"]["parameters"]
        }
        assert parameters["limit"]["default"] == settings.api_default_page_size
        assert parameters["limit"]["minimum"] == 1
        assert parameters["limit"]["maximum"] == settings.api_max_page_size
        assert parameters["offset"]["default"] == 0
        assert parameters["offset"]["minimum"] == 0
        assert parameters["offset"]["maximum"] == settings.api_max_offset

    latest = schema["paths"]["/api/v1/prices/latest"]["get"]["parameters"]
    assert {parameter["name"] for parameter in latest} == {"ticker"}
