from datetime import datetime

from app.core.errors import PriceNotFoundError
from app.core.models import Price
from app.core.repositories.price_repository import PriceRepository


class PriceService:
    """Business operations for reading index prices."""

    def __init__(self, repository: PriceRepository) -> None:
        self.repository = repository

    async def list_prices(self, ticker: str, *, limit: int, offset: int = 0) -> list[Price]:
        return await self.repository.list_by_ticker(ticker, limit=limit, offset=offset)

    async def get_latest_price(self, ticker: str) -> Price:
        price = await self.repository.get_latest(ticker)
        if price is None:
            raise PriceNotFoundError("No prices found for ticker")

        return price

    async def get_history(
        self,
        ticker: str,
        from_time: datetime | None = None,
        to_time: datetime | None = None,
        *,
        limit: int,
        offset: int = 0,
    ) -> list[Price]:
        return await self.repository.list_history(
            ticker, from_time, to_time, limit=limit, offset=offset
        )
