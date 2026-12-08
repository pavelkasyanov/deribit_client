from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime

from app.api.dependencies import Pagination, get_pagination, get_price_service
from app.api.validators import validate_ticker, validate_time_range
from app.core.models import Price
from app.core.schemas import PriceOut
from app.core.services.price_service import PriceService

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get("", response_model=list[PriceOut])
async def get_prices(
    ticker: str = Depends(validate_ticker),
    pagination: Pagination = Depends(get_pagination),
    service: PriceService = Depends(get_price_service),
) -> list[Price]:
    return await service.list_prices(ticker, limit=pagination.limit, offset=pagination.offset)


@router.get("/latest", response_model=PriceOut)
async def get_latest_price(
    ticker: str = Depends(validate_ticker),
    service: PriceService = Depends(get_price_service),
) -> Price:
    return await service.get_latest_price(ticker)


@router.get("/history", response_model=list[PriceOut])
async def get_price_history(
    ticker: str = Depends(validate_ticker),
    from_time: Annotated[
        AwareDatetime | None,
        Query(description="Inclusive ISO 8601 date-time with timezone, e.g. 2026-12-08T10:00:00Z"),
    ] = None,
    to_time: Annotated[
        AwareDatetime | None,
        Query(description="Inclusive ISO 8601 date-time with timezone, e.g. 2026-12-08T10:00:00Z"),
    ] = None,
    pagination: Pagination = Depends(get_pagination),
    service: PriceService = Depends(get_price_service),
) -> list[Price]:
    validate_time_range(from_time, to_time)
    return await service.get_history(
        ticker, from_time, to_time, limit=pagination.limit, offset=pagination.offset
    )
