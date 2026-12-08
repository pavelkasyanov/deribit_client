import json

import pytest
from starlette.requests import Request

from app.api.exception_handlers import core_error_handler, unhandled_error_handler


@pytest.mark.asyncio
async def test_unhandled_error_returns_safe_500_response():
    request = Request({"type": "http", "method": "GET", "path": "/unexpected", "headers": []})
    response = await unhandled_error_handler(request, RuntimeError("secret detail"))

    assert response.status_code == 500
    body = json.loads(response.body)
    assert body == {
        "code": "internal_server_error",
        "detail": "An unexpected error occurred",
    }
    assert "secret detail" not in response.body.decode()


@pytest.mark.asyncio
async def test_core_handler_falls_back_safely_for_unexpected_errors():
    request = Request({"type": "http", "method": "GET", "path": "/unexpected", "headers": []})
    response = await core_error_handler(request, RuntimeError("secret detail"))
    assert response.status_code == 500
    assert "secret detail" not in response.body.decode()
