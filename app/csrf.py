import secrets

from fastapi import Request
from fastapi.responses import JSONResponse

# What is CSRF ("Cross-Site Request Forgery")?
# The browser sends our session cookie with EVERY request to our site, even a
# request started by another, evil website (for example a hidden form that
# POSTs to /api/posts/1 with method DELETE). Without protection, that request
# would run as the logged-in student.
#
# The fix: the server gives our pages a random secret token (stored in the
# session). Our JavaScript sends it back in the "X-CSRF-Token" header for
# every request that changes data. Another website cannot read our token,
# so it cannot send the right header, and we refuse its request with 403.

# Methods that change data. GET only reads, so it is not checked.
UNSAFE_METHODS = ("POST", "PUT", "PATCH", "DELETE")

# Routes used before the visitor has a session: no token needed.
EXEMPT_PATHS = ("/api/auth/register", "/api/auth/login")


# Return the CSRF token of this session, creating it the first time.
def get_csrf_token(request: Request):
    token = request.session.get("csrf_token")
    if token is None:
        token = secrets.token_urlsafe(32)
        request.session["csrf_token"] = token
    return token


# True if the request sent the same token as the one in the session.
# compare_digest compares in constant time, so an attacker cannot guess
# the token character by character by measuring the answer time.
def has_valid_csrf_token(request: Request):
    expected = request.session.get("csrf_token")
    received = request.headers.get("X-CSRF-Token")
    if expected is None or received is None:
        return False
    return secrets.compare_digest(expected.encode(), received.encode())


# Middleware: check the token on every unsafe request to the API.
async def check_csrf(request: Request, call_next):
    path = request.url.path
    needs_check = (
        path.startswith("/api/")
        and request.method in UNSAFE_METHODS
        and path not in EXEMPT_PATHS
    )
    if needs_check and not has_valid_csrf_token(request):
        return JSONResponse(
            status_code=403,
            content={"detail": "Invalid or missing CSRF token. Reload the page."},
        )
    return await call_next(request)
