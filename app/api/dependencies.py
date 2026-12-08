from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session
from app.core.repositories.price_repository import PriceRepository
from app.core.services.health_service import HealthService
from app.core.services.price_service import PriceService


@dataclass(frozen=True)
class Pagination:
    limit: int
    offset: int


def get_pagination(
    limit: Annotated[
        int,
        Query(ge=1, le=get_settings().api_max_page_size, description="Maximum records to return"),
    ] = get_settings().api_default_page_size,
    offset: Annotated[
        int,
        Query(ge=0, le=get_settings().api_max_offset, description="Matching records to skip"),
    ] = 0,
) -> Pagination:
    return Pagination(limit=limit, offset=offset)


async def get_session_dependency() -> AsyncIterator[AsyncSession]:
    async with get_session() as session:
        yield session


async def get_price_service(
    session: AsyncSession = Depends(get_session_dependency),
) -> PriceService:
    return PriceService(PriceRepository(session))


async def get_health_service(
    session: AsyncSession = Depends(get_session_dependency),
) -> HealthService:
    return HealthService(PriceRepository(session))
