import pytest
from fastapi.testclient import TestClient

from app.api.main import app
from app.core.database import get_session
from app.core.models import Price


def client_with_database(db_sessions):
    async def override_session():
        async with db_sessions() as session:
            yield session

    app.dependency_overrides[get_session] = override_session

    async def setup():
        async with db_sessions() as session:
            session.add_all(
                [
                    Price(ticker="btc_usd", price=100.0, timestamp=100),
                    Price(ticker="btc_usd", price=110.0, timestamp=200),
                ]
            )
            await session.commit()

    import asyncio

    asyncio.run(setup())
    return TestClient(app)


@pytest.fixture
def client(db_sessions):
    client = client_with_database(db_sessions)
    yield client
    app.dependency_overrides.clear()


def test_all_prices_by_ticker(client):
    response = client.get("/api/v1/prices", params={"ticker": "btc_usd"})
    assert response.status_code == 200
    assert [row["timestamp"] for row in response.json()] == [100, 200]


def test_latest_price(client):
    response = client.get("/api/v1/prices/latest?ticker=btc_usd")
    assert response.status_code == 200
    assert response.json()["price"] == 110.0


def test_history_timestamp_filter_is_inclusive(client):
    response = client.get("/api/v1/prices/history?ticker=btc_usd&from_ts=100&to_ts=100")
    assert response.status_code == 200
    assert [row["timestamp"] for row in response.json()] == [100]


def test_ticker_required_and_validated(client):
    assert client.get("/api/v1/prices").status_code == 422
    invalid_ticker = client.get("/api/v1/prices?ticker=doge_usd")
    assert invalid_ticker.status_code == 422
    assert invalid_ticker.json()["code"] == "invalid_ticker"
    assert client.get("/api/v1/prices/history?ticker=btc_usd&from_ts=2&to_ts=1").status_code == 422


def test_latest_missing_data_returns_404(client):
    response = client.get("/api/v1/prices/latest?ticker=eth_usd")
    assert response.status_code == 404
    assert response.json()["code"] == "price_not_found"
