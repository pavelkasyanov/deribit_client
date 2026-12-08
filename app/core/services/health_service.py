import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.errors import ServiceUnavailableError
from app.core.repositories.price_repository import PriceRepository
from app.core.schemas import HealthOut, PriceHealth

logger = logging.getLogger(__name__)


class HealthService:
    def __init__(self, repository: PriceRepository) -> None:
        self.repository = repository

    async def check_readiness(self) -> HealthOut:
        settings = get_settings()
        prices: dict[str, PriceHealth] = {}
        try:
            async with asyncio.timeout(settings.healthcheck_timeout_seconds):
                for ticker in settings.supported_tickers:
                    price = await self.repository.get_latest(ticker)
                    age = (
                        max(0.0, (datetime.now(UTC) - price.timestamp).total_seconds())
                        if price is not None
                        else None
                    )
                    prices[ticker] = PriceHealth(
                        timestamp=price.timestamp if price is not None else None,
                        age_seconds=age,
                        stale=age is None or age > settings.price_staleness_threshold_seconds,
                    )
        except (SQLAlchemyError, OSError) as error:
            logger.warning("Readiness database check failed", exc_info=True)
            raise ServiceUnavailableError("Database is unavailable") from error

        return HealthOut(
            status="degraded" if any(price.stale for price in prices.values()) else "ok",
            prices=prices,
        )
