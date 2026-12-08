import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.errors import CoreError

logger = logging.getLogger(__name__)


async def core_error_handler(request: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, CoreError):
        return await unhandled_error_handler(request, error)
    return JSONResponse(
        status_code=error.status_code,
        content={"code": error.code, "detail": str(error)},
    )


async def unhandled_error_handler(request: Request, error: Exception) -> JSONResponse:
    logger.exception(
        "Unhandled application error on %s %s",
        request.method,
        request.url.path,
        exc_info=error,
    )
    return JSONResponse(
        status_code=500,
        content={
            "code": "internal_server_error",
            "detail": "An unexpected error occurred",
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(CoreError, core_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)
