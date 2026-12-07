from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.repositories.price_repository import PriceRepository
from app.core.services.price_service import PriceService


def get_price_service(session: AsyncSession = Depends(get_session)) -> PriceService:
    return PriceService(PriceRepository(session))
