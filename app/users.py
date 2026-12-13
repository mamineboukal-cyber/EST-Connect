import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from .auth import get_current_user, require_user
from .db import get_db
from .models import ProfileIn, ProfileOut
from .models_social import SocialProfileOut
from .uploads import delete_upload, save_avatar, upload_url

router = APIRouter(prefix="/api/users", tags=["users"])
logger = logging.getLogger(__name__)


# Load the public profile of a user, with two counters:
# how many posts they wrote, and how many likes their posts received.
# Raise 404 if the username does not exist.
def load_profile(conn, username):
    profile = conn.execute(
        """
        SELECT u.username, u.display_name, u.bio, u.programme, u.created_at,
               u.avatar_path,
               (SELECT COUNT(*) FROM posts p WHERE p.author_id = u.id) AS post_count,
               (SELECT COUNT(*)
                FROM likes l
                JOIN posts p ON p.id = l.post_id
                WHERE p.author_id = u.id) AS like_count
        FROM users u
        WHERE u.username = %s
        """,
        (username,),
    ).fetchone()
    if profile is None:
        raise HTTPException(status_code=404, detail="User not found.")
    profile["avatar_url"] = upload_url(profile["avatar_path"])
    return profile


# Update my own profile. The user comes from the session, never from the
# URL, so nobody can change the profile of someone else.
@router.put("/me", response_model=ProfileOut)
def update_my_profile(data: ProfileIn, user=Depends(require_user), conn=Depends(get_db)):
    conn.execute(
        "UPDATE users SET display_name = %s, bio = %s, programme = %s WHERE id = %s",
        (data.display_name, data.bio, data.programme, user["id"]),
    )
    conn.commit()
    logger.info("Profile updated by user %s", user["id"])
    return load_profile(conn, user["username"])


# Upload a new avatar for me. The old file is deleted from the disk.
@router.post("/me/avatar", response_model=ProfileOut)
def upload_my_avatar(file: UploadFile, user=Depends(require_user), conn=Depends(get_db)):
    filename = save_avatar(file)
    old = conn.execute(
        "SELECT avatar_path FROM users WHERE id = %s", (user["id"],)
    ).fetchone()
    conn.execute(
        "UPDATE users SET avatar_path = %s WHERE id = %s", (filename, user["id"])
    )
    conn.commit()
    delete_upload(old["avatar_path"])
    logger.info("Avatar updated by user %s", user["id"])
    return load_profile(conn, user["username"])


# Public profile of any user (no login needed).
# It also returns the follower / following counts, and whether I follow them.
@router.get("/{username}", response_model=SocialProfileOut)
def get_profile(username: str, user=Depends(get_current_user), conn=Depends(get_db)):
    profile = load_profile(conn, username)
    counts = conn.execute(
        """
        SELECT
          (SELECT COUNT(*) FROM follows f
           JOIN users u ON u.id = f.followed_id
           WHERE u.username = %s) AS follower_count,
          (SELECT COUNT(*) FROM follows f
           JOIN users u ON u.id = f.follower_id
           WHERE u.username = %s) AS following_count
        """,
        (username, username),
    ).fetchone()
    profile["follower_count"] = counts["follower_count"]
    profile["following_count"] = counts["following_count"]

    # A visitor who is not logged in follows nobody.
    profile["followed_by_me"] = False
    if user is not None:
        row = conn.execute(
            "SELECT EXISTS ("
            "  SELECT 1 FROM follows f JOIN users u ON u.id = f.followed_id"
            "  WHERE f.follower_id = %s AND u.username = %s"
            ") AS found",
            (user["id"], username),
        ).fetchone()
        profile["followed_by_me"] = row["found"]
    return profile
