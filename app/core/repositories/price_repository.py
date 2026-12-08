from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Price


class PriceRepository:
    """Encapsulates persistence and SQL queries for prices."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_many(self, prices: list[Price]) -> None:
        self.session.add_all(prices)
        await self.session.commit()

    async def list_by_ticker(self, ticker: str, *, limit: int, offset: int = 0) -> list[Price]:
        return await self.list_history(ticker, limit=limit, offset=offset)

    async def get_latest(self, ticker: str) -> Price | None:
        return await self.session.scalar(
            select(Price)
            .where(Price.ticker == ticker)
            .order_by(Price.timestamp.desc(), Price.id.desc())
            .limit(1)
        )

    async def list_history(
        self,
        ticker: str,
        from_time: datetime | None = None,
        to_time: datetime | None = None,
        *,
        limit: int,
        offset: int = 0,
    ) -> list[Price]:
        query = select(Price).where(Price.ticker == ticker)
        if from_time is not None:
            query = query.where(Price.timestamp >= from_time)
        if to_time is not None:
            query = query.where(Price.timestamp <= to_time)
        result = await self.session.scalars(
            query.order_by(Price.timestamp.asc(), Price.id.asc()).limit(limit).offset(offset)
        )
        return list(result.all())
