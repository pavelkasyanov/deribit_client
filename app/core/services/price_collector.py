import asyncio
import logging

from app.core.clients.deribit import DeribitClient
from app.core.config import get_settings
from app.core.errors import PriceCollectionError
from app.core.models import Price
from app.core.repositories.price_repository import PriceRepository

logger = logging.getLogger(__name__)


class PriceCollector:
    """Business operations for collecting index prices."""

    def __init__(self, repository: PriceRepository, deribit_client: DeribitClient) -> None:
        self.repository = repository
        self.deribit_client = deribit_client

    async def collect_current_prices(self) -> None:
        tickers = get_settings().supported_tickers

        semaphore = asyncio.Semaphore(get_settings().deribit_max_concurrent_requests)

        async def fetch(ticker: str) -> float:
            async with semaphore:
                return await self.deribit_client.fetch_index_price(ticker)

        fetched_prices = await asyncio.gather(
            *(fetch(ticker) for ticker in tickers),
            return_exceptions=True,
        )

        prices: list[Price] = []

        for ticker, result in zip(tickers, fetched_prices, strict=True):
            if isinstance(result, BaseException):
                if not isinstance(result, Exception):
                    raise result

                logger.error(
                    "Failed to collect index price for %s: %s",
                    ticker,
                    result,
                    exc_info=result,
                )
                continue

            prices.append(Price(ticker=ticker, price=result))

        if not prices:
            raise PriceCollectionError(f"Failed to collect prices for all {len(tickers)} tickers")

        await self.repository.add_many(prices)

        failed_count = len(tickers) - len(prices)

        if failed_count:
            logger.warning(
                "Price collection partially completed: saved=%d, failed=%d",
                len(prices),
                failed_count,
            )
        else:
            logger.info(
                "Price collection completed: saved=%d",
                len(prices),
            )
