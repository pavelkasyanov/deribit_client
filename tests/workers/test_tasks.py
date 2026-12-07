import pytest

from app.workers import tasks
from app.workers.celery_app import celery_app


def test_celery_schedule_registers_collection_task():
    schedule = celery_app.conf.beat_schedule["collect-index-prices-every-minute"]
    assert schedule["task"] == "app.workers.tasks.collect_index_prices"
    assert schedule["schedule"] > 0


def test_task_entrypoint_runs_async_collection(monkeypatch):
    was_called = False

    async def fake_collect():
        nonlocal was_called
        was_called = True

    monkeypatch.setattr(tasks, "_collect", fake_collect)
    tasks.collect_index_prices()
    assert was_called


@pytest.mark.asyncio
async def test_async_task_builds_service_and_collects(monkeypatch):
    calls = []

    class FakeSession:
        async def __aenter__(self):
            calls.append("session-open")
            return self

        async def __aexit__(self, *args):
            calls.append("session-close")

    class FakeService:
        def __init__(self, repository):
            calls.append(("service", repository))

        async def collect_current_prices(self):
            calls.append("collect")

    monkeypatch.setattr(tasks, "SessionLocal", FakeSession)
    monkeypatch.setattr(tasks, "PriceService", FakeService)

    await tasks._collect()

    assert calls[0] == "session-open"
    assert calls[1][0] == "service"
    assert calls[2:] == ["collect", "session-close"]
