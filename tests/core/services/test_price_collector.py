import asyncio
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.core.clients.deribit import DeribitClient
from app.core.config import Settings
from app.core.errors import DeribitClientError, PriceCollectionError
from app.core.repositories.price_repository import PriceRepository
from app.core.services import price_collector as module


@pytest.fixture
def collector(monkeypatch):
    settings = Settings(_env_file=None, supported_tickers=["btc_usd", "eth_usd"])
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    repository = AsyncMock(spec=PriceRepository)
    client = AsyncMock(spec=DeribitClient)
    return module.PriceCollector(repository, client)


@pytest.mark.asyncio
async def test_collection_saves_all_prices_with_database_timestamps(collector, caplog):
    collector.deribit_client.fetch_index_price.side_effect = [60000.0, 3000.0]
    with caplog.at_level("INFO"):
        await collector.collect_current_prices()

    prices = collector.repository.add_many.call_args.args[0]
    assert [(price.ticker, price.price) for price in prices] == [
        ("btc_usd", 60000),
        ("eth_usd", 3000),
    ]
    assert all(price.timestamp is None for price in prices)
    collector.repository.add_many.assert_awaited_once()
    assert "Price collection completed: saved=2" in caplog.text


@pytest.mark.asyncio
async def test_partial_failure_saves_successes_and_logs_summary(collector, caplog):
    collector.deribit_client.fetch_index_price.side_effect = [
        60000.0,
        DeribitClientError("upstream unavailable"),
    ]
    await collector.collect_current_prices()

    prices = collector.repository.add_many.call_args.args[0]
    assert [(price.ticker, price.price) for price in prices] == [("btc_usd", 60000)]
    assert "Failed to collect index price for eth_usd" in caplog.text
    assert "saved=1, failed=1" in caplog.text


@pytest.mark.asyncio
async def test_complete_failure_raises_without_saving(collector):
    collector.deribit_client.fetch_index_price.side_effect = DeribitClientError("unavailable")

    with pytest.raises(PriceCollectionError, match="all 2 tickers"):
        await collector.collect_current_prices()
    collector.repository.add_many.assert_not_awaited()


@pytest.mark.asyncio
async def test_cancellation_is_propagated_without_saving(collector):
    collector.deribit_client.fetch_index_price.side_effect = [100, asyncio.CancelledError()]

    with pytest.raises(asyncio.CancelledError):
        await collector.collect_current_prices()
    collector.repository.add_many.assert_not_awaited()


@pytest.mark.asyncio
async def test_database_failure_is_not_reported_as_success(collector, caplog):
    collector.deribit_client.fetch_index_price.return_value = 100
    collector.repository.add_many.side_effect = SQLAlchemyError("write failed")

    with caplog.at_level("INFO"), pytest.raises(SQLAlchemyError):
        await collector.collect_current_prices()
    assert "Price collection completed" not in caplog.text


@pytest.mark.asyncio
async def test_collection_respects_configured_concurrency(collector, monkeypatch):
    settings = Settings(
        _env_file=None,
        supported_tickers=["btc_usd", "eth_usd"],
        deribit_max_concurrent_requests=1,
    )
    monkeypatch.setattr(module, "get_settings", lambda: settings)
    active = maximum = 0

    async def fetch(ticker):
        nonlocal active, maximum
        active += 1
        maximum = max(maximum, active)
        await asyncio.sleep(0)
        active -= 1
        return 100

    collector.deribit_client.fetch_index_price.side_effect = fetch
    await collector.collect_current_prices()
    assert maximum == 1
