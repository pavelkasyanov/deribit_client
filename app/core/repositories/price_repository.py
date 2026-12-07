from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import Price


class PriceRepository:
    """Encapsulates persistence and SQL queries for prices."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def add_many(self, prices: list[Price]) -> None:
        self.session.add_all(prices)
        await self.session.commit()

    async def list_by_ticker(self, ticker: str) -> list[Price]:
        result = await self.session.scalars(
            select(Price)
            .where(Price.ticker == ticker)
            .order_by(Price.timestamp.asc(), Price.id.asc())
        )
        return list(result.all())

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
        from_ts: int | None = None,
        to_ts: int | None = None,
    ) -> list[Price]:
        query = select(Price).where(Price.ticker == ticker)
        if from_ts is not None:
            query = query.where(Price.timestamp >= from_ts)
        if to_ts is not None:
            query = query.where(Price.timestamp <= to_ts)
        result = await self.session.scalars(query.order_by(Price.timestamp.asc(), Price.id.asc()))
        return list(result.all())
