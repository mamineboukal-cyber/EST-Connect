import ipaddress
import logging
import os

from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse

from .csrf import get_csrf_token
from .db import get_db
from .models import UserOut
from .programmes import PROGRAMMES

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger(__name__)

# The email domains that may sign in. The env variable is a comma separated
# list; the default lets the school and Gmail accounts in.
DEFAULT_ALLOWED_DOMAINS = "etu.uae.ac.ma,gmail.com"

# Characters allowed in a generated username. We keep it simple: lowercase
# ASCII letters and digits only.
USERNAME_CHARACTERS = "abcdefghijklmnopqrstuvwxyz0123456789"
MAX_USERNAME_LENGTH = 40


# Read ALLOWED_EMAIL_DOMAINS and return a clean list of lowercase domains.
def allowed_domains():
    raw = os.environ.get("ALLOWED_EMAIL_DOMAINS", DEFAULT_ALLOWED_DOMAINS)
    domains = []
    for part in raw.split(","):
        domain = part.strip().lower()
        if domain != "":
            domains.append(domain)
    return domains


# The address Google sends the browser back to. It must be built from APP_URL,
# never from the request's Host header, so an attacker cannot change it.
def google_callback_url():
    app_url = os.environ.get("APP_URL", "http://localhost:8000").rstrip("/")
    return app_url + "/api/auth/google/callback"


# Google login needs a client id and a client secret. When they are missing,
# the app still starts; only the login route answers 503.
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")


# True when both Google settings are present.
def google_is_configured():
    return GOOGLE_CLIENT_ID != "" and GOOGLE_CLIENT_SECRET != ""


# Authlib does the OAuth 2.0 and OpenID Connect work for us: it builds the
# Google URL, stores the "state" in the session, and exchanges the code.
oauth = OAuth()
if google_is_configured():
    oauth.register(
        name="google",
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        server_metadata_url=(
            "https://accounts.google.com/.well-known/openid-configuration"
        ),
        client_kwargs={"scope": "openid email profile"},
    )
else:
    logger.warning(
        "Google login is not configured: set GOOGLE_CLIENT_ID and "
        "GOOGLE_CLIENT_SECRET in the environment."
    )


# ---------- Dependencies (used by the other routers too) ----------


# Dependency: return the logged-in user, or None for a visitor.
# We read the user again from the database so a deleted user is not "logged in".
def get_current_user(request: Request, conn=Depends(get_db)):
    user_id = request.session.get("user_id")
    if user_id is None:
        return None
    user = conn.execute(
        "SELECT id, username, email, email_verified FROM users WHERE id = %s",
        (user_id,),
    ).fetchone()
    return user


# Dependency: same as get_current_user, but answers 401 if nobody is logged in.
# Routes that need a logged-in user use this one.
def require_user(user=Depends(get_current_user)):
    if user is None:
        raise HTTPException(status_code=401, detail="You must be logged in.")
    return user


# ---------- Google login ----------


# Step 1: send the browser to Google. Authlib saves a random "state" in the
# session; the callback checks it, which protects against forged login replies.
@router.get("/google/login")
async def google_login(request: Request):
    if not google_is_configured():
        logger.error(
            "Google login is not configured: set GOOGLE_CLIENT_ID and "
            "GOOGLE_CLIENT_SECRET in the environment."
        )
        raise HTTPException(status_code=503, detail="Google login is not configured")

    try:
        return await oauth.google.authorize_redirect(request, google_callback_url())
    except Exception:
        logger.exception("Could not start the Google login")
        return RedirectResponse("/login.html?error=google", status_code=302)


# Step 2: Google sends the browser back here with a code. We exchange the code
# for tokens, then read the signed ID token claims (sub, email, name, ...).
@router.get("/google/callback")
async def google_callback(request: Request, conn=Depends(get_db)):
    if not google_is_configured():
        logger.error(
            "Google login is not configured: set GOOGLE_CLIENT_ID and "
            "GOOGLE_CLIENT_SECRET in the environment."
        )
        raise HTTPException(status_code=503, detail="Google login is not configured")

    try:
        token = await oauth.google.authorize_access_token(request)
    except Exception:
        logger.exception("Google login failed while exchanging the code")
        return RedirectResponse("/login.html?error=google", status_code=302)

    userinfo = token.get("userinfo")
    if userinfo is None:
        logger.error("Google login failed: the ID token has no user information")
        return RedirectResponse("/login.html?error=google", status_code=302)

    # Authlib checked the ID token's signature and nonce, and put its claims
    # in "userinfo". We only need the email, the subject and the name.

    # Google says whether it has verified this email address. We refuse
    # unverified addresses because we use the email to find the account.
    if userinfo.get("email_verified") is not True:
        raise HTTPException(
            status_code=403, detail="Your Google email address is not verified."
        )

    email = (userinfo.get("email") or "").strip().lower()
    google_sub = userinfo.get("sub")
    if email == "" or not google_sub:
        logger.error("Google login failed: the ID token has no email or subject")
        return RedirectResponse("/login.html?error=google", status_code=302)

    # Only the domains in ALLOWED_EMAIL_DOMAINS may sign in. We take the part
    # after the last "@" and compare it to the lowercase list.
    domain = email.rsplit("@", 1)[-1]
    if domain not in allowed_domains():
        logger.warning("Google login refused for email domain %r", domain)
        return RedirectResponse("/login.html?error=domain", status_code=302)

    try:
        user = find_or_create_user(conn, google_sub, email, userinfo.get("name"))
        conn.commit()
    except Exception:
        conn.rollback()
        logger.exception("Google login failed while saving the user")
        return RedirectResponse("/login.html?error=google", status_code=302)

    # A new session gives a fresh CSRF token. Then we remember who is logged in.
    request.session.clear()
    request.session["user_id"] = user["id"]
    logger.info("User logged in with Google: %s (id %s)", user["username"], user["id"])
    return RedirectResponse("/", status_code=302)


# ---------- Finding or creating the user ----------


# Return the user linked to this Google subject, or None.
def find_user_by_google_sub(conn, google_sub):
    return conn.execute(
        "SELECT id, username, google_sub FROM users WHERE google_sub = %s",
        (google_sub,),
    ).fetchone()


# Find the account for a Google login:
# 1. by Google subject (the normal case, after the first login);
# 2. by email (an older account: we link it to this Google account);
# 3. otherwise create a new account with a generated username.
def find_or_create_user(conn, google_sub, email, display_name):
    user = find_user_by_google_sub(conn, google_sub)
    if user is not None:
        return user

    user = conn.execute(
        "SELECT id, username, google_sub FROM users WHERE email = %s",
        (email,),
    ).fetchone()
    if user is not None:
        if user["google_sub"] is not None:
            raise ValueError("This email is already linked to another Google account.")
        conn.execute(
            "UPDATE users SET google_sub = %s WHERE id = %s",
            (google_sub, user["id"]),
        )
        return user

    username = make_unique_username(conn, email)
    return conn.execute(
        "INSERT INTO users (username, display_name, email, google_sub, email_verified) "
        "VALUES (%s, %s, %s, %s, true) "
        "RETURNING id, username",
        (username, display_name, email, google_sub),
    ).fetchone()


# True if another user already has this username.
def username_is_taken(conn, username):
    row = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM users WHERE username = %s) AS taken",
        (username,),
    ).fetchone()
    return row["taken"]


# Build a username from the part of the email before "@": lowercase letters
# and digits only. If it is taken, add 1, 2, 3, ... until it is free.
def make_unique_username(conn, email):
    local_part = email.split("@")[0].lower()
    base = "".join(
        character for character in local_part if character in USERNAME_CHARACTERS
    )
    if base == "":
        base = "user"
    base = base[:MAX_USERNAME_LENGTH]

    username = base
    number = 1
    while username_is_taken(conn, username):
        suffix = str(number)
        username = base[: MAX_USERNAME_LENGTH - len(suffix)] + suffix
        number += 1
    return username


# ---------- Development login (OFF by default) ----------

# The demo users the dev login can sign in as.
DEV_USERNAMES = ["alice", "bob", "carol", "dave"]


# True if the address is this computer (loopback) or a private network
# address (10.x, 172.16-31.x, 192.168.x). Inside Docker, a browser on your
# computer reaches the container through the Docker network, so its address
# is a private one. A public address (like 8.8.8.8) is never accepted.
def is_local_address(host):
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private


# True only if the dev login may be used by THIS request. All four rules
# must be true, so it can never work on a real (deployed) site:
# 1. DEV_LOGIN is exactly "true" in the environment;
# 2. APP_URL points to this computer (http://localhost... or http://127.0.0.1...),
#    so an https site is never accepted;
# 3. the request itself comes from this computer or a private network.
# We use the real connection address (request.client), and never trust
# headers like X-Forwarded-For, because anybody can write them.
def dev_login_allowed(request: Request):
    if os.environ.get("DEV_LOGIN") != "true":
        return False
    app_url = os.environ.get("APP_URL", "http://localhost:8000")
    if not app_url.startswith(("http://localhost", "http://127.0.0.1")):
        return False
    if request.client is None or not is_local_address(request.client.host):
        return False
    return True


# Find the demo user, or create it: fake email, no Google account,
# a display name made from the username, and a programme from programmes.py.
# We look it up by its fake email, so a real user who happens to be called
# "alice" is never taken over.
def find_or_create_dev_user(conn, username):
    email = username + "@dev.local"
    user = conn.execute(
        "SELECT id, username FROM users WHERE email = %s", (email,)
    ).fetchone()
    if user is not None:
        return user

    programme = PROGRAMMES[DEV_USERNAMES.index(username) % len(PROGRAMMES)]["code"]
    return conn.execute(
        "INSERT INTO users (username, display_name, email, email_verified, programme) "
        "VALUES (%s, %s, %s, true, %s) RETURNING id, username",
        (make_unique_username(conn, email), username.title(), email, programme),
    ).fetchone()


# Log in as one of the demo users, then go to the home page.
# When the dev login is not allowed, the route answers 404 as if it did
# not exist.
@router.get("/dev-login")
def dev_login(request: Request, username: str = "", conn=Depends(get_db)):
    if not dev_login_allowed(request):
        raise HTTPException(status_code=404, detail="Not Found")
    if username not in DEV_USERNAMES:
        raise HTTPException(status_code=400, detail="Unknown demo user.")

    user = find_or_create_dev_user(conn, username)
    conn.commit()

    # Same as the Google callback: a fresh session (so a fresh CSRF token),
    # then we remember who is logged in.
    request.session.clear()
    request.session["user_id"] = user["id"]
    logger.warning("DEV LOGIN used: %s (id %s)", user["username"], user["id"])
    return RedirectResponse("/index.html", status_code=302)


# ---------- Logout / current user / CSRF ----------


# Log out: forget the logged-in user by emptying the session cookie.
@router.post("/logout", status_code=204)
def logout(request: Request):
    user_id = request.session.get("user_id")
    request.session.clear()
    logger.info("User logged out (id %s)", user_id)


# Tell the page who is logged in (401 if nobody).
@router.get("/me", response_model=UserOut)
def me(user=Depends(require_user)):
    return user


# Give the page its CSRF token (see csrf.py). The JavaScript sends it back
# in the X-CSRF-Token header for every POST, PUT and DELETE.
@router.get("/csrf")
def csrf_token(request: Request):
    return {"csrf_token": get_csrf_token(request)}


# Public settings the login page needs: which email domains are accepted.
@router.get("/config")
# dev_login tells the login page whether to show the demo buttons.
def config(request: Request):
    return {
        "allowed_domains": allowed_domains(),
        "dev_login": dev_login_allowed(request),
        "dev_usernames": DEV_USERNAMES,
    }
