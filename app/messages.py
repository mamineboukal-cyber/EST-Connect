import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from .auth import require_user
from .db import get_db
from .models_social import ChatOut, ConversationOut, MessageIn, MessageOut
from .uploads import upload_url

router = APIRouter(prefix="/api/messages", tags=["messages"])
logger = logging.getLogger(__name__)

# How many messages one request loads.
CHAT_PAGE_SIZE = 30

# Anti-spam: at most this many messages per sender in one minute.
MAX_MESSAGES_PER_MINUTE = 20

# How many characters of the last message the conversation list shows.
PREVIEW_LENGTH = 80


# Find the other user by username. Raise 404 if there is none.
def get_other_user(conn, username):
    row = conn.execute(
        "SELECT id, username, display_name, avatar_path FROM users "
        "WHERE username = %s",
        (username,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return row


# Keep only the start of a long text.
def make_preview(text):
    if len(text) <= PREVIEW_LENGTH:
        return text
    return text[:PREVIEW_LENGTH] + "..."


# One entry per person I talked with: their name, my last message with them,
# and how many of their messages I have not read. Newest conversation first.
@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(user=Depends(require_user), conn=Depends(get_db)):
    # DISTINCT ON keeps one row per other user: the one with the highest id,
    # which is the last message of that conversation.
    rows = conn.execute(
        """
        SELECT latest.other_id, latest.body, latest.created_at,
               u.username, u.display_name, u.avatar_path,
               (SELECT COUNT(*) FROM messages m
                WHERE m.sender_id = latest.other_id
                  AND m.recipient_id = %(me)s
                  AND m.read_at IS NULL) AS unread_count
        FROM (
            SELECT DISTINCT ON (other_id) *
            FROM (
                SELECT id, body, created_at,
                       CASE WHEN sender_id = %(me)s THEN recipient_id
                            ELSE sender_id END AS other_id
                FROM messages
                WHERE sender_id = %(me)s OR recipient_id = %(me)s
            ) mine
            ORDER BY other_id, id DESC
        ) latest
        JOIN users u ON u.id = latest.other_id
        ORDER BY latest.id DESC
        """,
        {"me": user["id"]},
    ).fetchall()

    conversations = []
    for row in rows:
        conversations.append(
            {
                "username": row["username"],
                "display_name": row["display_name"],
                "avatar_url": upload_url(row["avatar_path"]),
                "last_message": make_preview(row["body"]),
                "last_message_at": row["created_at"],
                "unread_count": row["unread_count"],
            }
        )
    return conversations


# How many messages I received and have not read (for the badge in the nav).
@router.get("/unread-count")
def unread_count(user=Depends(require_user), conn=Depends(get_db)):
    row = conn.execute(
        "SELECT COUNT(*) AS count FROM messages "
        "WHERE recipient_id = %s AND read_at IS NULL",
        (user["id"],),
    ).fetchone()
    return {"count": row["count"]}


# Open the chat with one user: the latest 30 messages, oldest first.
# With ?before_id=N we load the 30 messages older than message N.
# The query only looks at messages between ME and the other user, so nobody
# can read a conversation they are not part of.
# The messages I received in this chat are marked as read.
@router.get("/with/{username}", response_model=ChatOut)
def get_chat(
    username: str,
    before_id: int | None = Query(default=None, ge=1),
    user=Depends(require_user),
    conn=Depends(get_db),
):
    other = get_other_user(conn, username)

    # Newest first and one extra row: an extra row means there are older ones.
    rows = conn.execute(
        """
        SELECT id, body, created_at, (sender_id = %(me)s) AS mine
        FROM messages
        WHERE ((sender_id = %(me)s AND recipient_id = %(other)s)
            OR (sender_id = %(other)s AND recipient_id = %(me)s))
          AND (%(before)s::int IS NULL OR id < %(before)s::int)
        ORDER BY id DESC
        LIMIT %(limit)s
        """,
        {
            "me": user["id"],
            "other": other["id"],
            "before": before_id,
            "limit": CHAT_PAGE_SIZE + 1,
        },
    ).fetchall()
    has_more = len(rows) > CHAT_PAGE_SIZE
    messages = list(reversed(rows[:CHAT_PAGE_SIZE]))

    conn.execute(
        "UPDATE messages SET read_at = now() "
        "WHERE sender_id = %s AND recipient_id = %s AND read_at IS NULL",
        (other["id"], user["id"]),
    )
    conn.commit()

    return {
        "username": other["username"],
        "display_name": other["display_name"],
        "avatar_url": upload_url(other["avatar_path"]),
        "messages": messages,
        "has_more": has_more,
    }


# True if I already sent the maximum number of messages in the last minute.
# We count in the database, so it works even with several server processes.
def sent_too_many(conn, sender_id):
    row = conn.execute(
        "SELECT COUNT(*) AS count FROM messages "
        "WHERE sender_id = %s AND created_at > now() - interval '1 minute'",
        (sender_id,),
    ).fetchone()
    return row["count"] >= MAX_MESSAGES_PER_MINUTE


# Send a message to a user.
@router.post("/with/{username}", response_model=MessageOut, status_code=201)
def send_message(
    username: str,
    data: MessageIn,
    user=Depends(require_user),
    conn=Depends(get_db),
):
    other = get_other_user(conn, username)
    if other["id"] == user["id"]:
        raise HTTPException(status_code=400, detail="You cannot message yourself.")
    if sent_too_many(conn, user["id"]):
        raise HTTPException(
            status_code=429, detail="You are sending messages too fast. Wait a minute."
        )

    message = conn.execute(
        "INSERT INTO messages (sender_id, recipient_id, body) "
        "VALUES (%s, %s, %s) "
        "RETURNING id, body, created_at, true AS mine",
        (user["id"], other["id"], data.body),
    ).fetchone()
    conn.commit()
    logger.info("User %s sent a message to user %s", user["id"], other["id"])
    return message
