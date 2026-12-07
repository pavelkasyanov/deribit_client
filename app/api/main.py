from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.exception_handlers import register_exception_handlers
from app.api.v1.router import router as v1_router
from app.core.database import Base, engine
from app.core.models import Price  # noqa: F401 - register model metadata


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(title="Deribit Index Price API", version="1.0.0", lifespan=lifespan)
register_exception_handlers(app)
app.include_router(v1_router, prefix="/api/v1")
