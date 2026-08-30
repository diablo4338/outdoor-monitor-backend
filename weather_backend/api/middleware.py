"""HTTP middleware used by the API application."""

import logging
from time import perf_counter

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from weather_backend.api.request_timing import (
    format_request_timings,
    reset_request_timings,
    start_request_timings,
)

logger = logging.getLogger("uvicorn.error.access")


class AccessLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        started_at = perf_counter()
        timing_token = start_request_timings()
        try:
            response = await call_next(request)
            elapsed_ms = (perf_counter() - started_at) * 1000
            request_client = request.client
            client = request_client.host if request_client is not None else "-"
            details = format_request_timings()
            logger.info(
                '%s "%s %s" %s %.1fms%s',
                client,
                request.method,
                request.url.path,
                response.status_code,
                elapsed_ms,
                f" [{details}]" if details else "",
            )
            return response
        finally:
            reset_request_timings(timing_token)
