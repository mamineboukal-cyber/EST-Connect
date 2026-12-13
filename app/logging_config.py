import logging
import time

from fastapi import Request

logger = logging.getLogger("est_connect.requests")


# Set up Python logging once, for the whole app.
# Every log line shows: time, level (INFO, WARNING, ERROR), logger name, message.
def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


# Middleware: log every request with its method, path, status and duration.
# call_next(request) runs the rest of the app (the route) and gives the response.
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # The route crashed. The 500 handler in errors.py logs the details;
        # here we only write the usual one-line summary, then let it continue.
        duration_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s -> 500 (%.1f ms)", request.method, request.url.path, duration_ms
        )
        raise
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "%s %s -> %s (%.1f ms)",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response
