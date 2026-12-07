from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_price_service
from app.core.schemas import PriceOut
from app.core.services.price_service import PriceService

router = APIRouter(prefix="/prices", tags=["prices"])


@router.get("", response_model=list[PriceOut])
async def get_prices(
    ticker: str = Query(..., description="Currency index: btc_usd or eth_usd"),
    service: PriceService = Depends(get_price_service),
):
    return await service.list_prices(ticker)


@router.get("/latest", response_model=PriceOut)
async def get_latest_price(
    ticker: str = Query(..., description="Currency index: btc_usd or eth_usd"),
    service: PriceService = Depends(get_price_service),
):
    return await service.get_latest_price(ticker)


@router.get("/history", response_model=list[PriceOut])
async def get_price_history(
    ticker: str = Query(..., description="Currency index: btc_usd or eth_usd"),
    from_ts: int | None = Query(None, ge=0, description="Inclusive UNIX timestamp"),
    to_ts: int | None = Query(None, ge=0, description="Inclusive UNIX timestamp"),
    service: PriceService = Depends(get_price_service),
):
    return await service.get_history(ticker, from_ts, to_ts)
