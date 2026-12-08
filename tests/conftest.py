import asyncio
import os

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.database import Base
from app.core.models import Price
from tests.database_safety import validate_test_database_url

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5433/deribit_test",
)


@pytest.fixture(scope="session")
def postgres_engine():
    try:
        url = validate_test_database_url(TEST_DATABASE_URL, os.getenv("TEST_DATABASE_CONFIRM_NAME"))
    except ValueError as error:
        pytest.fail(str(error), pytrace=False)
    engine = create_async_engine(url, poolclass=NullPool)

    async def create_schema():
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(create_schema())
    yield engine

    async def drop_schema():
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await engine.dispose()

    asyncio.run(drop_schema())


@pytest.fixture
def db_sessions(postgres_engine):
    sessions = async_sessionmaker(postgres_engine, expire_on_commit=False)

    async def clear_data():
        async with sessions() as session:
            await session.execute(delete(Price))
            await session.commit()

    asyncio.run(clear_data())
    return sessions
