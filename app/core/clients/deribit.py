import aiohttp

from app.core.config import settings
from app.core.errors import DeribitClientError, InvalidTickerError

SUPPORTED_TICKERS = ("btc_usd", "eth_usd")


async def fetch_index_price(ticker: str, client: aiohttp.ClientSession | None = None) -> float:
    if ticker not in SUPPORTED_TICKERS:
        raise InvalidTickerError(f"Unsupported ticker: {ticker}")
    owns_client = client is None
    timeout = aiohttp.ClientTimeout(total=settings.deribit_http_timeout_seconds)
    client = client or aiohttp.ClientSession(timeout=timeout)
    try:
        try:
            response = await client.get(
                settings.deribit_index_price_url,
                params={"index_name": ticker},
            )
            response.raise_for_status()
            result = (await response.json())["result"]
            value = result["index_price"]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("Deribit returned an invalid index_price")
            return float(value)
        except (aiohttp.ClientError, KeyError, TypeError, ValueError) as error:
            raise DeribitClientError("Failed to fetch a valid index price from Deribit") from error
    finally:
        if owns_client:
            await client.close()
