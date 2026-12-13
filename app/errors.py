import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

# All API errors are sent with the same JSON shape: {"detail": "one sentence"}.
# So the JavaScript only has to read data.detail to show the message.


# Errors we raise ourselves (HTTPException) and Starlette's own errors
# (for example 404 for an unknown URL, 405 for a wrong method).
async def handle_http_error(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=exc.headers,
    )


# Turn Pydantic's list of problems into one readable sentence.
# We keep only the first problem, e.g. "password: String should have at least
# 8 characters". "loc" is where the problem is, like ("body", "password").
def validation_message(exc: RequestValidationError):
    first_error = exc.errors()[0]

    field_name = "request"
    for part in first_error["loc"]:
        if isinstance(part, str):
            field_name = part

    # Our own validators raise ValueError("..."): Pydantic adds this prefix.
    message = first_error["msg"].removeprefix("Value error, ")
    return field_name + ": " + message


# Data sent by the browser is not valid (wrong type, too long, missing...).
async def handle_validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422, content={"detail": validation_message(exc)}
    )


# A bug or a crash we did not expect. We log the full error with its
# traceback for us, but we never show the details to the visitor.
async def handle_unexpected_error(request: Request, exc: Exception):
    logger.error(
        "Unexpected error on %s %s",
        request.method,
        request.url.path,
        exc_info=exc,
    )
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# Connect the three handlers above to the app (called from main.py).
def register_error_handlers(app):
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
