import pytest

from app.core.errors import InvalidTickerError
from app.core.services.price_service import PriceService


def test_ticker_is_normalized():
    assert PriceService.normalize_ticker("BTC_USD") == "btc_usd"


def test_unsupported_ticker_is_rejected():
    with pytest.raises(InvalidTickerError):
        PriceService.normalize_ticker("doge_usd")


@pytest.mark.asyncio
async def test_collect_uses_one_timestamp_and_closes_owned_client(monkeypatch):
    import app.core.services.price_service as module

    class FakeClient:
        closed = False

        async def close(self):
            self.closed = True

    class FakeRepository:
        saved = None

        async def add_many(self, prices):
            self.saved = prices

    fake_client = FakeClient()
    repository = FakeRepository()
    monkeypatch.setattr(module.aiohttp, "ClientSession", lambda timeout: fake_client)
    monkeypatch.setattr(module.time, "time", lambda: 1234.9)

    async def fetch(ticker, client):
        assert client is fake_client
        return 60000.0 if ticker == "btc_usd" else 3000.0

    monkeypatch.setattr(module, "fetch_index_price", fetch)
    await PriceService(repository).collect_current_prices()

    assert [(price.ticker, price.price, price.timestamp) for price in repository.saved] == [
        ("btc_usd", 60000.0, 1234),
        ("eth_usd", 3000.0, 1234),
    ]
    assert fake_client.closed


@pytest.mark.asyncio
async def test_collect_keeps_caller_owned_client_open(monkeypatch):
    import app.core.services.price_service as module

    class FakeRepository:
        async def add_many(self, prices):
            self.saved = prices

    class FakeClient:
        closed = False

        async def close(self):
            self.closed = True

    client = FakeClient()
    repository = FakeRepository()

    async def fetch(ticker, used_client):
        assert used_client is client
        return 1.0

    monkeypatch.setattr(module, "fetch_index_price", fetch)
    await PriceService(repository).collect_current_prices(client=client, timestamp=42)

    assert all(price.timestamp == 42 for price in repository.saved)
    assert not client.closed
