import time

import aiohttp

from app.core.clients.deribit import SUPPORTED_TICKERS, fetch_index_price
from app.core.config import settings
from app.core.errors import InvalidTickerError, InvalidTimeRangeError, PriceNotFoundError
from app.core.models import Price
from app.core.repositories.price_repository import PriceRepository


class PriceService:
    """Business operations for reading and collecting index prices."""

    def __init__(self, repository: PriceRepository):
        self.repository = repository

    @staticmethod
    def normalize_ticker(ticker: str) -> str:
        normalized = ticker.lower()
        if normalized not in SUPPORTED_TICKERS:
            raise InvalidTickerError("ticker must be btc_usd or eth_usd")
        return normalized

    async def list_prices(self, ticker: str) -> list[Price]:
        return await self.repository.list_by_ticker(self.normalize_ticker(ticker))

    async def get_latest_price(self, ticker: str) -> Price:
        price = await self.repository.get_latest(self.normalize_ticker(ticker))
        if price is None:
            raise PriceNotFoundError("No prices found for ticker")
        return price

    async def get_history(
        self,
        ticker: str,
        from_ts: int | None = None,
        to_ts: int | None = None,
    ) -> list[Price]:
        normalized = self.normalize_ticker(ticker)
        if from_ts is not None and to_ts is not None and from_ts > to_ts:
            raise InvalidTimeRangeError("from_ts must be less than or equal to to_ts")
        return await self.repository.list_history(normalized, from_ts, to_ts)

    async def collect_current_prices(
        self,
        client: aiohttp.ClientSession | None = None,
        timestamp: int | None = None,
    ) -> None:
        owns_client = client is None
        timeout = aiohttp.ClientTimeout(total=settings.deribit_http_timeout_seconds)
        client = client or aiohttp.ClientSession(timeout=timeout)
        try:
            collected_at = int(time.time()) if timestamp is None else timestamp
            prices = [
                Price(
                    ticker=ticker,
                    price=await fetch_index_price(ticker, client),
                    timestamp=collected_at,
                )
                for ticker in SUPPORTED_TICKERS
            ]
            await self.repository.add_many(prices)
        finally:
            if owns_client:
                await client.close()
