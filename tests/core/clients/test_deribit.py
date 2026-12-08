import aiohttp
import pytest

from app.core.clients import deribit
from app.core.clients.deribit import DeribitClient
from app.core.config import Settings
from app.core.errors import DeribitClientError


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def json(self):
        return self.body


class FakeClientSession:
    closed = False

    def request(self, method, url, *, params, headers, json, data):
        assert method == "GET"
        assert url.endswith("/get_index_price")
        ticker = params["index_name"]
        assert ticker in {"btc_usd", "eth_usd"}
        return FakeResponse({"result": {"index_price": 61234.5 if ticker == "btc_usd" else 2000}})


@pytest.mark.asyncio
async def test_fetch_index_price_reads_result_index_price():
    async with DeribitClient(FakeClientSession()) as client:
        assert await client.fetch_index_price("btc_usd") == 61234.5


@pytest.mark.asyncio
async def test_fetch_wraps_http_errors_after_retry(monkeypatch):
    monkeypatch.setattr(deribit, "get_settings", lambda: Settings(deribit_retry_attempts=1))

    class FailedClient:
        closed = False

        def request(self, *args, **kwargs):
            raise aiohttp.ClientError("network unavailable")

    async with DeribitClient(FailedClient()) as client:
        with pytest.raises(DeribitClientError) as error:
            await client.fetch_index_price("btc_usd")
    assert isinstance(error.value.__cause__, aiohttp.ClientError)


@pytest.mark.asyncio
async def test_fetch_wraps_unexpected_errors():
    class UnexpectedClient:
        closed = False

        def request(self, *args, **kwargs):
            raise RuntimeError("unexpected failure")

    async with DeribitClient(UnexpectedClient()) as client:
        with pytest.raises(DeribitClientError) as error:
            await client.fetch_index_price("btc_usd")
    assert isinstance(error.value.__cause__, RuntimeError)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "value",
    [True, False, "123", None, 0, -1, float("nan"), float("inf"), float("-inf")],
)
async def test_fetch_rejects_invalid_price(monkeypatch, value):
    monkeypatch.setattr(deribit, "get_settings", lambda: Settings(deribit_retry_attempts=1))

    class InvalidPriceClient:
        closed = False

        def request(self, *args, **kwargs):
            return FakeResponse({"result": {"index_price": value}})

    async with DeribitClient(InvalidPriceClient()) as client:
        with pytest.raises(DeribitClientError) as error:
            await client.fetch_index_price("btc_usd")
    assert isinstance(error.value.__cause__, ValueError)


@pytest.mark.parametrize(
    "status, retryable", [(400, False), (401, False), (429, True), (503, True)]
)
def test_http_retry_classification(status, retryable):
    error = aiohttp.ClientResponseError(None, (), status=status)
    assert deribit.is_retryable_error(error) is retryable


@pytest.mark.asyncio
async def test_request_requires_an_open_session():
    client = DeribitClient()
    with pytest.raises(RuntimeError, match="async context manager"):
        await client.fetch_with_retry("https://example.test")


@pytest.mark.asyncio
async def test_request_rejects_json_and_form_data_together():
    async with DeribitClient(FakeClientSession()) as client:
        with pytest.raises(ValueError, match="either JSON or form"):
            await client.fetch_with_retry("https://example.test", json={}, data={})


@pytest.mark.asyncio
async def test_fetch_retries_after_transient_error(monkeypatch):
    monkeypatch.setattr(
        deribit,
        "get_settings",
        lambda: Settings(deribit_retry_attempts=3, deribit_retry_backoff_seconds=0.01),
    )

    class FlakyClient:
        closed = False
        calls = 0

        def request(self, *args, **kwargs):
            self.calls += 1
            if self.calls == 1:
                raise aiohttp.ClientConnectionError("temporary network issue")
            return FakeResponse({"result": {"index_price": 61234.5}})

    client = FlakyClient()
    async with DeribitClient(client) as deribit_client:
        assert await deribit_client.fetch_index_price("btc_usd") == 61234.5
    assert client.calls == 2


@pytest.mark.asyncio
async def test_fetch_with_retry_supports_headers_and_form_data():
    class CapturingClient:
        closed = False
        request_args = None

        def request(self, *args, **kwargs):
            self.request_args = (args, kwargs)
            return FakeResponse({"ok": True})

    client = CapturingClient()
    async with DeribitClient(client) as deribit_client:
        result = await deribit_client.fetch_with_retry(
            "https://example.test/submit",
            method="POST",
            params={"mode": "test"},
            headers={"Authorization": "Bearer token"},
            data={"ticker": "btc_usd"},
        )

    args, kwargs = client.request_args
    assert args == ("POST", "https://example.test/submit")
    assert kwargs["params"] == {"mode": "test"}
    assert kwargs["headers"] == {"Authorization": "Bearer token"}
    assert kwargs["data"] == {"ticker": "btc_usd"}
    assert result == {"ok": True}


@pytest.mark.asyncio
async def test_fetch_creates_and_closes_its_own_session(monkeypatch):
    client = FakeClientSession()
    client.closed = False

    async def close():
        client.closed = True

    client.close = close
    monkeypatch.setattr(deribit.aiohttp, "ClientSession", lambda timeout: client)

    async with DeribitClient() as deribit_client:
        assert await deribit_client.fetch_index_price("eth_usd") == 2000.0
    assert client.closed
