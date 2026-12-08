import asyncio

from app.core.clients.deribit import DeribitClient
from app.core.database import make_engine, make_session_factory
from app.core.repositories.price_repository import PriceRepository
from app.core.services.price_collector import PriceCollector
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.collect_index_prices")
def collect_index_prices() -> None:
    asyncio.run(_collect())


async def _collect() -> None:
    task_engine = make_engine()

    try:
        sessions = make_session_factory(task_engine)

        async with sessions() as session:
            async with DeribitClient() as client:
                service = PriceCollector(
                    repository=PriceRepository(session),
                    deribit_client=client,
                )
                await service.collect_current_prices()
    finally:
        await task_engine.dispose()
