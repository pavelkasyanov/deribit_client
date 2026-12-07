import asyncio

from app.core.database import SessionLocal
from app.core.repositories.price_repository import PriceRepository
from app.core.services.price_service import PriceService
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.collect_index_prices")
def collect_index_prices() -> None:
    asyncio.run(_collect())


async def _collect() -> None:
    async with SessionLocal() as session:
        service = PriceService(PriceRepository(session))
        await service.collect_current_prices()
