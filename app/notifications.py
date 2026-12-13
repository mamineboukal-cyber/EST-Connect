from fastapi import APIRouter, Depends

from .auth import require_user
from .db import get_db
from .models import NotificationOut

router = APIRouter(prefix="/api/notifications", tags=["notifications"])

# LEFT JOIN: a "follow" notification has no post (post_id and post_title
# are NULL), so it must not disappear from the list.

# How many notifications we show at most.
MAX_NOTIFICATIONS = 30


# True if this actor already has a "like" notification for this post.
# (Like, unlike, like again must not notify the author twice.)
def like_notification_exists(conn, receiver_id, actor_id, post_id):
    row = conn.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM notifications"
        "  WHERE user_id = %s AND actor_id = %s AND post_id = %s AND type = 'like'"
        ") AS found",
        (receiver_id, actor_id, post_id),
    ).fetchone()
    return row["found"]


# Create a notification for receiver_id: actor_id did kind ("like" or
# "comment") on post_id. Called by the like and comment routes.
# The caller commits the transaction.
def notify(conn, receiver_id, actor_id, kind, post_id):
    # Never notify someone about their own action.
    if receiver_id == actor_id:
        return
    if kind == "like" and like_notification_exists(conn, receiver_id, actor_id, post_id):
        return
    conn.execute(
        "INSERT INTO notifications (user_id, actor_id, type, post_id) "
        "VALUES (%s, %s, %s, %s)",
        (receiver_id, actor_id, kind, post_id),
    )


# My latest notifications, newest first, with who did it and on which post.
@router.get("", response_model=list[NotificationOut])
def list_notifications(user=Depends(require_user), conn=Depends(get_db)):
    return conn.execute(
        """
        SELECT n.id, n.type, n.post_id, n.is_read, n.created_at,
               a.username AS actor,
               p.title AS post_title
        FROM notifications n
        JOIN users a ON a.id = n.actor_id
        LEFT JOIN posts p ON p.id = n.post_id
        WHERE n.user_id = %s
        ORDER BY n.created_at DESC, n.id DESC
        LIMIT %s
        """,
        (user["id"], MAX_NOTIFICATIONS),
    ).fetchall()


# How many of my notifications are not read yet (for the bell in the nav).
@router.get("/unread-count")
def unread_count(user=Depends(require_user), conn=Depends(get_db)):
    row = conn.execute(
        "SELECT COUNT(*) AS count FROM notifications "
        "WHERE user_id = %s AND NOT is_read",
        (user["id"],),
    ).fetchone()
    return {"count": row["count"]}


# Mark all my notifications as read.
@router.post("/read", status_code=204)
def mark_all_read(user=Depends(require_user), conn=Depends(get_db)):
    conn.execute(
        "UPDATE notifications SET is_read = true WHERE user_id = %s AND NOT is_read",
        (user["id"],),
    )
    conn.commit()
