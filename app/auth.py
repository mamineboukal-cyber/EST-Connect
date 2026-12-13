import logging

import bcrypt
import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse

from .csrf import get_csrf_token
from .db import get_db
from .rate_limit import (
    clear_failed_logins,
    delete_old_attempts,
    record_failed_login,
    too_many_failed_logins,
)
from .models import LoginIn, RegisterIn, UserOut
from .verification import (
    allowed_email_domain,
    create_verification_token,
    email_sent_recently,
    find_user_for_token,
    is_allowed_email,
    mark_email_verified,
    result_page,
    send_verification_email,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger(__name__)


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


# Dependency: a logged-in user whose email is verified (403 if not).
# Used to create posts, comments and likes.
def require_verified_user(user=Depends(require_user)):
    if not user["email_verified"]:
        raise HTTPException(status_code=403, detail="Verify your email first.")
    return user


# ---------- Register ----------


# Create an account. Only school emails are accepted. The account starts
# "not verified" and we email a link to verify it.
@router.post("/register", status_code=201, response_model=UserOut)
def register(data: RegisterIn, conn=Depends(get_db)):
    username = data.username.strip()
    if not username:
        raise HTTPException(status_code=422, detail="Username is required.")
    if not is_allowed_email(data.email):
        raise HTTPException(
            status_code=400,
            detail="Use your school email address (ending with @"
            + allowed_email_domain()
            + ").",
        )

    hashed = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()
    try:
        user = conn.execute(
            "INSERT INTO users (username, email, password_hash, email_verified) "
            "VALUES (%s, %s, %s, false) "
            "RETURNING id, username, email, email_verified",
            (username, data.email, hashed),
        ).fetchone()
        token = create_verification_token(conn, user["id"])
        conn.commit()
    except psycopg.errors.UniqueViolation as error:
        # The database refuses a username or an email that already exists.
        if error.diag.constraint_name == "users_email_key":
            detail = "This email is already registered."
        else:
            detail = f"User {username} is already registered."
        raise HTTPException(status_code=400, detail=detail)

    logger.info("New user registered: %s (id %s)", user["username"], user["id"])
    send_verification_email(user["email"], token)
    return user


# ---------- Email verification ----------


# The link in the email opens this route. It shows a small HTML page.
@router.get("/verify", response_class=HTMLResponse)
def verify_email(token: str = "", conn=Depends(get_db)):
    user_id = find_user_for_token(conn, token)
    if user_id is None:
        page = result_page(
            "Link not valid",
            "This link is wrong or has expired. Log in and ask for a new email.",
        )
        return HTMLResponse(page, status_code=400)

    mark_email_verified(conn, user_id)
    conn.commit()
    logger.info("Email verified for user %s", user_id)
    page = result_page(
        "Email verified",
        "Thank you! You can now write posts, comments and likes.",
    )
    return HTMLResponse(page)


# Send a new verification email (at most one per minute per user).
@router.post("/resend-verification")
def resend_verification(user=Depends(require_user), conn=Depends(get_db)):
    if user["email_verified"]:
        raise HTTPException(status_code=400, detail="Your email is already verified.")
    if user["email"] is None:
        raise HTTPException(status_code=400, detail="Your account has no email.")
    if email_sent_recently(conn, user["id"]):
        raise HTTPException(
            status_code=429, detail="Please wait one minute before asking again."
        )

    token = create_verification_token(conn, user["id"])
    conn.commit()
    send_verification_email(user["email"], token)
    return {"message": "Verification email sent."}


# ---------- Login / logout ----------


# Return the IP address of the visitor (None if unknown).
def client_ip(request: Request):
    if request.client is None:
        return None
    return request.client.host


# Log in. After 5 failed tries for a username in 15 minutes we answer 429.
# The error message is the same for "unknown user" and "wrong password",
# so an attacker cannot find out which usernames exist.
@router.post("/login", response_model=UserOut)
def login(data: LoginIn, request: Request, conn=Depends(get_db)):
    username = data.username.strip()

    delete_old_attempts(conn)
    if too_many_failed_logins(conn, username):
        conn.commit()
        logger.warning("Login blocked (too many attempts) for %r", username)
        raise HTTPException(
            status_code=429, detail="Too many attempts, try again later."
        )

    user = conn.execute(
        "SELECT id, username, email, email_verified, password_hash "
        "FROM users WHERE username = %s",
        (username,),
    ).fetchone()
    if user is None or not bcrypt.checkpw(
        data.password.encode(), user["password_hash"].encode()
    ):
        record_failed_login(conn, username, client_ip(request))
        conn.commit()
        logger.warning("Failed login for username %r", username)
        raise HTTPException(
            status_code=401, detail="Incorrect username or password."
        )

    clear_failed_logins(conn, username)
    conn.commit()
    request.session.clear()
    request.session["user_id"] = user["id"]
    logger.info("User logged in: %s (id %s)", user["username"], user["id"])
    return user


# Give the page its CSRF token (see csrf.py). The JavaScript sends it back
# in the X-CSRF-Token header for every POST, PUT and DELETE.
@router.get("/csrf")
def csrf_token(request: Request):
    return {"csrf_token": get_csrf_token(request)}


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
