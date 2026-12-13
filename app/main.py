import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.sessions import SessionMiddleware
from .auth import router as auth_router
from .categories import router as categories_router
from .csrf import check_csrf
from .errors import register_error_handlers
from .events import router as events_router
from .follows import router as follows_router
from .logging_config import log_requests, setup_logging
from .messages import router as messages_router
from .notifications import router as notifications_router
from .polls import router as polls_router
from .posts import comments_router
from .posts import router as posts_router
from .programmes import router as programmes_router
from .tags import router as tags_router
from .uploads import UPLOAD_DIR
from .users import router as users_router

# Folder that holds the HTML, CSS and JavaScript files (app/static).
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

setup_logging()

app = FastAPI(title="EST Connect")

# Same JSON error shape {"detail": "..."} for every error (see errors.py).
register_error_handlers(app)

# Middlewares: the LAST one added runs FIRST on each request.
# 1. check_csrf needs request.session, so it is added BEFORE SessionMiddleware
#    (it runs after it).
# 2. SessionMiddleware reads the session cookie (request.session).
# 3. log_requests is added last so it measures the whole request.
app.add_middleware(BaseHTTPMiddleware, dispatch=check_csrf)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ["SECRET_KEY"],
    same_site="lax",
    # Local development uses plain HTTP. When the site is deployed with
    # HTTPS, this must be True so the cookie is only sent over HTTPS.
    https_only=False,
)
app.add_middleware(BaseHTTPMiddleware, dispatch=log_requests)

app.include_router(auth_router)
app.include_router(posts_router)
app.include_router(comments_router)
app.include_router(categories_router)
app.include_router(polls_router)
app.include_router(events_router)
app.include_router(users_router)
# follows.py also uses /api/users/..., but only with /{username}/follow(ers|ing),
# which the single-segment /{username} route of users.py does not match.
app.include_router(follows_router)
app.include_router(messages_router)
app.include_router(programmes_router)
app.include_router(tags_router)
app.include_router(notifications_router)

@app.get("/api/hello")
def hello():
    return {"message": "Hello, blog!"}

# Serve the uploaded images at /uploads/<file name>.
# The folder is created if it does not exist yet.
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# Serve the pages from the same server as the API, so the session cookie
# works without CORS. html=True makes "/" open index.html.
# This must come LAST: a mount on "/" would otherwise hide the /api routes.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
