import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings
from app.core.models import Price
from app.core.services import price_collector
from app.workers import tasks
from app.workers.celery_app import celery_app


def test_celery_schedule_registers_collection_task():
    schedule = celery_app.conf.beat_schedule["collect-index-prices-every-minute"]
    assert schedule["task"] == "app.workers.tasks.collect_index_prices"
    assert schedule["schedule"] > 0
    assert schedule["options"]["expires"] == schedule["schedule"]


def test_periodic_task_does_not_store_rpc_results():
    assert celery_app.conf.result_backend is None
    assert tasks.collect_index_prices.ignore_result is True


def test_task_entrypoint_runs_async_collection(monkeypatch):
    was_called = False

    async def fake_collect():
        nonlocal was_called
        was_called = True

    monkeypatch.setattr(tasks, "_collect", fake_collect)
    tasks.collect_index_prices()
    assert was_called


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [False, True])
async def test_async_task_closes_resources_and_disposes_engine(monkeypatch, fail):
    calls = []
    engine = SimpleNamespace(dispose=AsyncMock())
    session = object()
    client = object()

    @asynccontextmanager
    async def session_context():
        calls.append("session-open")
        try:
            yield session
        finally:
            calls.append("session-close")

    @asynccontextmanager
    async def client_context():
        calls.append("client-open")
        try:
            yield client
        finally:
            calls.append("client-close")

    class FakeCollector:
        def __init__(self, repository, deribit_client):
            assert repository.session is session
            assert deribit_client is client

        async def collect_current_prices(self):
            calls.append("collect")
            if fail:
                raise RuntimeError("collection failed")

    def sessions_for_engine(actual):
        assert actual is engine
        return session_context

    monkeypatch.setattr(tasks, "make_engine", lambda: engine)
    monkeypatch.setattr(tasks, "make_session_factory", sessions_for_engine)
    monkeypatch.setattr(tasks, "DeribitClient", client_context)
    monkeypatch.setattr(tasks, "PriceCollector", FakeCollector)

    if fail:
        with pytest.raises(RuntimeError, match="collection failed"):
            await tasks._collect()
    else:
        await tasks._collect()

    assert calls == ["session-open", "client-open", "collect", "client-close", "session-close"]
    engine.dispose.assert_awaited_once()


def test_repeated_tasks_persist_prices_on_separate_event_loops(
    db_sessions, postgres_engine, monkeypatch
):
    engines = []
    settings = Settings(_env_file=None, supported_tickers=["btc_usd", "eth_usd"])
    monkeypatch.setattr(price_collector, "get_settings", lambda: settings)

    def make_engine():
        engine = create_async_engine(postgres_engine.url, pool_pre_ping=True)
        engines.append(engine)
        return engine

    class FakeClient:
        async def fetch_index_price(self, ticker):
            return 60000.0 if ticker == "btc_usd" else 3000.0

    @asynccontextmanager
    async def client_context():
        yield FakeClient()

    monkeypatch.setattr(tasks, "make_engine", make_engine)
    monkeypatch.setattr(tasks, "DeribitClient", client_context)
    tasks.collect_index_prices()
    tasks.collect_index_prices()

    async def read_prices():
        async with db_sessions() as session:
            return list(await session.scalars(select(Price).order_by(Price.id)))

    prices = asyncio.run(read_prices())
    assert len(engines) == 2 and engines[0] is not engines[1]
    assert [(price.ticker, price.price) for price in prices] == [
        ("btc_usd", 60000),
        ("eth_usd", 3000),
        ("btc_usd", 60000),
        ("eth_usd", 3000),
    ]
    assert all(price.timestamp.tzinfo is not None for price in prices)
