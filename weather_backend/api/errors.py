"""Application-specific HTTP errors and handlers."""

from typing import Any, cast

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class ControlledApiError(Exception):
    def __init__(self, *, code: str, message: str, clear_data: bool) -> None:
        self.code = code
        self.message = message
        self.clear_data = clear_data


async def controlled_api_error_handler(
    _: Request,
    error: ControlledApiError,
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "code": error.code,
            "message": error.message,
            "clear_data": error.clear_data,
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(
        ControlledApiError,
        cast(Any, controlled_api_error_handler),
    )
