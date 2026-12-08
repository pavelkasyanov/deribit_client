import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError
from app.core.models import Price
from app.core.repositories.price_repository import PriceRepository
from app.core.services import health_service as module


@pytest.fixture
def service(monkeypatch):
    settings = Settings(
        _env_file=None,
        supported_tickers=["btc_usd", "eth_usd"],
        healthcheck_timeout_seconds=0.01,
        price_staleness_threshold_seconds=180,
    )
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    return module.HealthService(AsyncMock(spec=PriceRepository))


@pytest.mark.asyncio
async def test_fresh_prices_are_ready(service):
    timestamp = datetime.now(UTC) - timedelta(seconds=10)
    service.repository.get_latest.return_value = Price(
        ticker="btc_usd", price=100, timestamp=timestamp
    )

    report = await service.check_readiness()

    assert report.status == "ok"
    assert set(report.prices) == {"btc_usd", "eth_usd"}
    assert all(not price.stale and 10 <= price.age_seconds < 20 for price in report.prices.values())


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", [False, True])
async def test_missing_or_stale_prices_are_degraded(service, missing):
    stale_price = Price(
        ticker="btc_usd", price=100, timestamp=datetime.now(UTC) - timedelta(seconds=300)
    )
    service.repository.get_latest.return_value = None if missing else stale_price

    report = await service.check_readiness()

    assert report.status == "degraded"
    assert all(price.stale for price in report.prices.values())
    if missing:
        assert all(
            price.timestamp is None and price.age_seconds is None
            for price in report.prices.values()
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("error_type", [SQLAlchemyError, ConnectionRefusedError])
async def test_database_errors_are_wrapped_without_exposing_details(service, error_type):
    service.repository.get_latest.side_effect = error_type("secret connection details")

    with pytest.raises(ServiceUnavailableError, match="Database is unavailable") as error:
        await service.check_readiness()
    assert "secret" not in str(error.value)


@pytest.mark.asyncio
async def test_database_check_has_a_deadline(service):
    async def wait_forever(ticker):
        await asyncio.Event().wait()

    service.repository.get_latest.side_effect = wait_forever
    with pytest.raises(ServiceUnavailableError) as error:
        await service.check_readiness()
    assert isinstance(error.value.__cause__, TimeoutError)
