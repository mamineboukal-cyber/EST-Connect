import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from .auth import require_user
from .db import get_db
from .models_social import UserListOut
from .uploads import upload_url

router = APIRouter(prefix="/api/users", tags=["follows"])
logger = logging.getLogger(__name__)

# How many people one page of a followers / following list has.
PAGE_SIZE = 20


# Find a user by username and return their id. Raise 404 if there is none.
def get_user_id(conn, username):
    row = conn.execute(
        "SELECT id FROM users WHERE username = %s", (username,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return row["id"]


# How many people follow this user.
def count_followers(conn, user_id):
    row = conn.execute(
        "SELECT COUNT(*) AS count FROM follows WHERE followed_id = %s", (user_id,)
    ).fetchone()
    return row["count"]


# True if this follower already has a "follow" notification for this user.
# (Follow, unfollow, follow again must not notify twice.)
def follow_notification_exists(conn, followed_id, follower_id):
    row = conn.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM notifications"
        "  WHERE user_id = %s AND actor_id = %s AND type = 'follow'"
        ") AS found",
        (followed_id, follower_id),
    ).fetchone()
    return row["found"]


# Tell the followed user that someone followed them (once per follower).
# The caller commits the transaction.
def notify_follow(conn, followed_id, follower_id):
    if follow_notification_exists(conn, followed_id, follower_id):
        return
    conn.execute(
        "INSERT INTO notifications (user_id, actor_id, type) "
        "VALUES (%s, %s, 'follow')",
        (followed_id, follower_id),
    )


# Follow a user. Following someone twice does nothing (no error, no second
# notification).
@router.post("/{username}/follow")
def follow_user(username: str, user=Depends(require_user), conn=Depends(get_db)):
    followed_id = get_user_id(conn, username)
    if followed_id == user["id"]:
        raise HTTPException(status_code=400, detail="You cannot follow yourself.")

    # ON CONFLICT DO NOTHING: if the row exists, nothing is inserted.
    conn.execute(
        "INSERT INTO follows (follower_id, followed_id) VALUES (%s, %s) "
        "ON CONFLICT DO NOTHING",
        (user["id"], followed_id),
    )
    notify_follow(conn, followed_id, user["id"])
    conn.commit()
    logger.info("User %s followed user %s", user["id"], followed_id)
    return {"followed_by_me": True, "follower_count": count_followers(conn, followed_id)}


# Unfollow a user. Unfollowing someone I do not follow does nothing.
@router.delete("/{username}/follow")
def unfollow_user(username: str, user=Depends(require_user), conn=Depends(get_db)):
    followed_id = get_user_id(conn, username)
    conn.execute(
        "DELETE FROM follows WHERE follower_id = %s AND followed_id = %s",
        (user["id"], followed_id),
    )
    conn.commit()
    logger.info("User %s unfollowed user %s", user["id"], followed_id)
    return {"followed_by_me": False, "follower_count": count_followers(conn, followed_id)}


# Turn database rows into the list the API sends (adds the avatar address).
# We read PAGE_SIZE + 1 rows: an extra row means there is a next page.
def make_user_list(rows):
    has_next = len(rows) > PAGE_SIZE
    users = []
    for row in rows[:PAGE_SIZE]:
        row["avatar_url"] = upload_url(row["avatar_path"])
        users.append(row)
    return {"users": users, "has_next": has_next}


# The people who follow this user, newest follower first.
@router.get("/{username}/followers", response_model=UserListOut)
def list_followers(username: str, page: int = Query(default=1, ge=1), conn=Depends(get_db)):
    user_id = get_user_id(conn, username)
    rows = conn.execute(
        """
        SELECT u.username, u.display_name, u.programme, u.avatar_path
        FROM follows f
        JOIN users u ON u.id = f.follower_id
        WHERE f.followed_id = %s
        ORDER BY f.created_at DESC, u.id DESC
        LIMIT %s OFFSET %s
        """,
        (user_id, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE),
    ).fetchall()
    return make_user_list(rows)


# The people this user follows, newest first.
@router.get("/{username}/following", response_model=UserListOut)
def list_following(username: str, page: int = Query(default=1, ge=1), conn=Depends(get_db)):
    user_id = get_user_id(conn, username)
    rows = conn.execute(
        """
        SELECT u.username, u.display_name, u.programme, u.avatar_path
        FROM follows f
        JOIN users u ON u.id = f.followed_id
        WHERE f.follower_id = %s
        ORDER BY f.created_at DESC, u.id DESC
        LIMIT %s OFFSET %s
        """,
        (user_id, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE),
    ).fetchall()
    return make_user_list(rows)
