import aiohttp
import pytest

from app.core.clients import deribit
from app.core.clients.deribit import fetch_index_price
from app.core.errors import DeribitClientError, InvalidTickerError


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        return None

    async def json(self):
        return self.body


class FakeClientSession:
    async def get(self, url, *, params):
        assert url.endswith("/get_index_price")
        ticker = params["index_name"]
        assert ticker in {"btc_usd", "eth_usd"}
        return FakeResponse({"result": {"index_price": 61234.5 if ticker == "btc_usd" else 2000}})


@pytest.mark.asyncio
async def test_fetch_index_price_reads_result_index_price():
    assert await fetch_index_price("btc_usd", FakeClientSession()) == 61234.5


@pytest.mark.asyncio
async def test_fetch_rejects_unsupported_ticker():
    with pytest.raises(InvalidTickerError):
        await fetch_index_price("doge_usd")


@pytest.mark.asyncio
async def test_fetch_wraps_http_errors():
    class FailedClient:
        async def get(self, *args, **kwargs):
            raise aiohttp.ClientError("network unavailable")

    with pytest.raises(DeribitClientError):
        await fetch_index_price("btc_usd", FailedClient())


@pytest.mark.asyncio
async def test_fetch_rejects_non_numeric_price():
    class InvalidPriceClient:
        async def get(self, *args, **kwargs):
            return FakeResponse({"result": {"index_price": True}})

    with pytest.raises(DeribitClientError):
        await fetch_index_price("btc_usd", InvalidPriceClient())


@pytest.mark.asyncio
async def test_fetch_creates_and_closes_its_own_session(monkeypatch):
    client = FakeClientSession()
    client.closed = False

    async def close():
        client.closed = True

    client.close = close
    monkeypatch.setattr(deribit.aiohttp, "ClientSession", lambda timeout: client)

    assert await fetch_index_price("eth_usd") == 2000.0
    assert client.closed
