from fastapi import APIRouter, Depends

from .db import get_db

router = APIRouter(prefix="/api/tags", tags=["tags"])


# Replace all the tags of a post with tag_names (already cleaned by PostIn).
# A tag is created in the tags table the first time someone uses it.
def save_post_tags(conn, post_id, tag_names):
    conn.execute("DELETE FROM post_tags WHERE post_id = %s", (post_id,))
    for name in tag_names:
        conn.execute(
            "INSERT INTO tags (name) VALUES (%s) ON CONFLICT (name) DO NOTHING",
            (name,),
        )
        tag = conn.execute("SELECT id FROM tags WHERE name = %s", (name,)).fetchone()
        conn.execute(
            "INSERT INTO post_tags (post_id, tag_id) VALUES (%s, %s)",
            (post_id, tag["id"]),
        )


# The 20 most used tags, with the number of posts for each one.
@router.get("")
def popular_tags(conn=Depends(get_db)):
    return conn.execute(
        """
        SELECT t.name, COUNT(*) AS count
        FROM tags t
        JOIN post_tags pt ON pt.tag_id = t.id
        GROUP BY t.name
        ORDER BY count DESC, t.name
        LIMIT 20
        """
    ).fetchall()
