import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.api import main
from app.api.dependencies import get_session_dependency
from app.core.models import Price


def test_liveness_has_no_database_dependency():
    app = main.create_app()

    async def unavailable_session():
        raise AssertionError("Liveness must not use PostgreSQL")

    app.dependency_overrides[get_session_dependency] = unavailable_session
    with TestClient(app) as client:
        assert client.get("/health/live").json() == {"status": "ok"}


@pytest.mark.parametrize("age", [None, 10, 300])
def test_readiness_checks_database_and_price_freshness(db_sessions, age):
    app = main.create_app()

    async def session_dependency():
        async with db_sessions() as session:
            yield session

    app.dependency_overrides[get_session_dependency] = session_dependency

    async def insert_prices():
        async with db_sessions() as session:
            session.add_all(
                [
                    Price(
                        ticker=ticker,
                        price=100,
                        timestamp=datetime.now(UTC) - timedelta(seconds=age),
                    )
                    for ticker in ("btc_usd", "eth_usd")
                ]
            )
            await session.commit()

    if age is not None:
        asyncio.run(insert_prices())
    with TestClient(app) as client:
        response = client.get("/health/ready")
    assert response.status_code == (200 if age == 10 else 503)
    assert response.json()["status"] == ("ok" if age == 10 else "degraded")
    assert set(response.json()["prices"]) == {"btc_usd", "eth_usd"}


def test_unavailable_database_returns_safe_503():
    session = SimpleNamespace(scalar=AsyncMock(side_effect=SQLAlchemyError("secret")))
    app = main.create_app()

    async def unavailable_session():
        yield session

    app.dependency_overrides[get_session_dependency] = unavailable_session
    with TestClient(app) as client:
        response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"code": "service_unavailable", "detail": "Database is unavailable"}


def test_application_shutdown_disposes_api_engine(monkeypatch):
    engine = SimpleNamespace(dispose=AsyncMock())
    monkeypatch.setattr(main, "engine", engine)
    with TestClient(main.create_app()):
        engine.dispose.assert_not_awaited()
    engine.dispose.assert_awaited_once()
