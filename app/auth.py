import bcrypt
import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request

from .db import get_db
from .models import LoginIn, RegisterIn, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])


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
    return user


@router.post("/login", response_model=UserOut)
def login(data: LoginIn, request: Request, conn=Depends(get_db)):
    user = conn.execute(
        "SELECT id, username, password_hash FROM users WHERE username = %s",
        (data.username.strip(),),
    ).fetchone()
    if user is None or not bcrypt.checkpw(
        data.password.encode(), user["password_hash"].encode()
    ):
        raise HTTPException(
            status_code=401, detail="Incorrect username or password."
        )
    request.session.clear()
    request.session["user_id"] = user["id"]
    return user

# Log out: forget the logged-in user by emptying the session cookie.
@router.post("/logout", status_code=204)
def logout(request: Request):
    request.session.clear()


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
