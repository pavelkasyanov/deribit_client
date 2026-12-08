from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from app import healthcheck
from app.core.config import Settings


@pytest.mark.asyncio
async def test_healthcheck_uses_configured_url_and_timeout(monkeypatch):
    settings = Settings(
        _env_file=None,
        healthcheck_url="http://localhost:9000/health/ready",
        healthcheck_timeout_seconds=2,
    )
    monkeypatch.setattr(healthcheck, "get_settings", lambda: settings)
    response = MagicMock()
    response.__aenter__ = AsyncMock(return_value=response)
    response.__aexit__ = AsyncMock(return_value=None)
    session = MagicMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)
    session.get.return_value = response
    factory = MagicMock(return_value=session)
    monkeypatch.setattr(healthcheck.aiohttp, "ClientSession", factory)

    await healthcheck.check()

    session.get.assert_called_once_with(settings.healthcheck_url)
    response.raise_for_status.assert_called_once()
    assert factory.call_args.kwargs["timeout"].total == 2


@pytest.mark.parametrize("error", [None, aiohttp.ClientConnectionError("offline"), TimeoutError()])
def test_healthcheck_exit_status(monkeypatch, error):
    check = AsyncMock(side_effect=error)
    monkeypatch.setattr(healthcheck, "check", check)
    if error is None:
        healthcheck.main()
    else:
        with pytest.raises(SystemExit) as exit_info:
            healthcheck.main()
        assert exit_info.value.code == 1
    check.assert_awaited_once()
