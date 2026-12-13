import logging

import bcrypt
import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request

from .csrf import get_csrf_token
from .db import get_db
from .rate_limit import (
    clear_failed_logins,
    delete_old_attempts,
    record_failed_login,
    too_many_failed_logins,
)
from .models import LoginIn, RegisterIn, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger(__name__)


@router.post("/register", status_code=201, response_model=UserOut)
def register(data: RegisterIn, conn=Depends(get_db)):
    username = data.username.strip()
    if not username:
        raise HTTPException(status_code=422, detail="Username is required.")
    hashed = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()
    try:
        user = conn.execute(
            "INSERT INTO users (username, password_hash) VALUES (%s, %s) "
            "RETURNING id, username",
            (username, hashed),
        ).fetchone()
        conn.commit()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=400, detail=f"User {username} is already registered."
        )
    logger.info("New user registered: %s (id %s)", user["username"], user["id"])
    return user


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
        "SELECT id, username, password_hash FROM users WHERE username = %s",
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


# Dependency: return the logged-in user (id, username), or None for a visitor.
# We read the user again from the database so a deleted user is not "logged in".
def get_current_user(request: Request, conn=Depends(get_db)):
    user_id = request.session.get("user_id")
    if user_id is None:
        return None
    user = conn.execute(
        "SELECT id, username FROM users WHERE id = %s",
        (user_id,),
    ).fetchone()
    return user


# Dependency: same as get_current_user, but answers 401 if nobody is logged in.
# Routes that need a logged-in user use this one.
def require_user(user=Depends(get_current_user)):
    if user is None:
        raise HTTPException(status_code=401, detail="You must be logged in.")
    return user


# Tell the page who is logged in (401 if nobody).
@router.get("/me", response_model=UserOut)
def me(user=Depends(require_user)):
    return user
