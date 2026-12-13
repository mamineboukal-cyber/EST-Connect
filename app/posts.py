import logging

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile

from .auth import get_current_user, require_user
from .categories import category_name, is_valid_category
from .db import get_db
from .models import CommentIn, CommentOut, PostIn, PostOut
from .notifications import notify
from .polls import get_poll, save_poll_options
from .tags import save_post_tags
from .uploads import delete_upload, save_post_image, upload_url

# Number of posts shown on one page of the home page.
PAGE_SIZE = 5

router = APIRouter(prefix="/api/posts", tags=["posts"])
comments_router = APIRouter(prefix="/api/comments", tags=["comments"])
logger = logging.getLogger(__name__)


# ---------- Helper functions ----------


# Return the id of the user, or None for a visitor who is not logged in.
def user_id_or_none(user):
    if user is None:
        return None
    return user["id"]


# An empty text (for example "?programme=" from a form) means "no filter".
def empty_to_none(value):
    if value == "":
        return None
    return value


# Turn the search text into a pattern for ILIKE ("contains, any case").
# In ILIKE, % means "any text" and _ means "any character". If the student
# searches for "100%", the % must be a normal character: we put a backslash
# before it (and before a backslash itself) so PostgreSQL does not treat it
# as a wildcard. Returns None when there is nothing to search.
def search_pattern(text):
    if text is None or text.strip() == "":
        return None
    text = text.strip()
    text = text.replace("\\", "\\\\")
    text = text.replace("%", "\\%")
    text = text.replace("_", "\\_")
    return "%" + text + "%"


# The ONE query that reads posts, used for the list AND for a single post.
# It uses named placeholders like %(author)s: psycopg fills them from a dict.
# Each filter is optional: "%(author)s::text IS NULL OR ..." means
# "if no author was given, this line lets every post through".
# (The ::text / ::integer casts tell PostgreSQL the type of an empty value.)
#
# "{order}" is replaced by one of the ORDER BY texts in SORT_ORDERS below.
# The text comes from our own dict, never from the URL, so it is safe.
POSTS_QUERY = """
    SELECT p.id, p.title, p.body, p.created_at, p.author_id, p.image_path,
           p.category,
           u.username AS author,
           u.programme AS author_programme,
           u.avatar_path AS author_avatar_path,
           (SELECT COUNT(*) FROM likes l WHERE l.post_id = p.id) AS like_count,
           EXISTS (
               SELECT 1 FROM likes l
               WHERE l.post_id = p.id AND l.user_id = %(me)s
           ) AS liked_by_me,
           (SELECT COUNT(*) FROM likes l
            WHERE l.post_id = p.id
              AND l.created_at >= now() - interval '7 days')
           + 2 * (SELECT COUNT(*) FROM comments c
                  WHERE c.post_id = p.id
                    AND c.created_at >= now() - interval '7 days')
           AS trending_score,
           ARRAY(
               SELECT t.name FROM post_tags pt
               JOIN tags t ON t.id = pt.tag_id
               WHERE pt.post_id = p.id
               ORDER BY t.name
           ) AS tags
    FROM posts p
    JOIN users u ON u.id = p.author_id
    WHERE (%(post_id)s::integer IS NULL OR p.id = %(post_id)s)
      AND (%(programme)s::text IS NULL OR u.programme = %(programme)s)
      AND (%(author)s::text IS NULL OR u.username = %(author)s)
      AND (%(category)s::text IS NULL OR p.category = %(category)s)
      AND (%(pattern)s::text IS NULL
           OR p.title ILIKE %(pattern)s
           OR p.body ILIKE %(pattern)s)
      AND (%(tag)s::text IS NULL OR EXISTS (
               SELECT 1 FROM post_tags pt
               JOIN tags t ON t.id = pt.tag_id
               WHERE pt.post_id = p.id AND t.name = %(tag)s
           ))
    ORDER BY {order}
    LIMIT %(limit)s OFFSET %(offset)s
"""


# The three ways to sort the list of posts:
# latest   = newest first (the default);
# popular  = the most likes first;
# trending = likes plus 2 x comments of the last 7 days, then newest first.
# "like_count" and "trending_score" are the names of columns computed above.
SORT_ORDERS = {
    "latest": "p.created_at DESC, p.id DESC",
    "popular": "like_count DESC, p.created_at DESC, p.id DESC",
    "trending": "trending_score DESC, p.created_at DESC, p.id DESC",
}


# Run POSTS_QUERY with the given filters and return the list of posts.
def fetch_posts(
    conn,
    user,
    post_id=None,
    programme=None,
    author=None,
    category=None,
    q=None,
    tag=None,
    sort="latest",
    limit=1,
    offset=0,
):
    params = {
        "me": user_id_or_none(user),
        "post_id": post_id,
        "programme": programme,
        "author": author,
        "category": category,
        "pattern": search_pattern(q),
        "tag": tag,
        "limit": limit,
        "offset": offset,
    }
    # .format only replaces {order}; the %(...)s placeholders stay for psycopg.
    query = POSTS_QUERY.format(order=SORT_ORDERS[sort])
    posts = conn.execute(query, params).fetchall()

    # The database stores file names; the browser needs addresses.
    for post in posts:
        post["image_url"] = upload_url(post["image_path"])
        post["author_avatar_url"] = upload_url(post["author_avatar_path"])
        post["category_name"] = category_name(post["category"])
        post["poll"] = get_poll(conn, post["id"], user)
    return posts


# Load one post with its author, like count and "liked by me".
# Raise 404 if the post does not exist. Used by almost every route below.
def load_post(conn, post_id, user):
    posts = fetch_posts(conn, user, post_id=post_id)
    if len(posts) == 0:
        raise HTTPException(status_code=404, detail="Post not found.")
    return posts[0]


# Load one comment with its author name. Raise 404 if it does not exist.
def load_comment(conn, comment_id):
    comment = conn.execute(
        """
        SELECT c.id, c.post_id, c.body, c.created_at, c.author_id,
               u.username AS author
        FROM comments c
        JOIN users u ON u.id = c.author_id
        WHERE c.id = %s
        """,
        (comment_id,),
    ).fetchone()
    if comment is None:
        raise HTTPException(status_code=404, detail="Comment not found.")
    return comment


# Check that the logged-in user wrote this post or comment. Raise 403 if not.
def check_owner(item, user):
    if item["author_id"] != user["id"]:
        raise HTTPException(
            status_code=403, detail="You can only change your own content."
        )


# Count the likes of one post.
def count_likes(conn, post_id):
    row = conn.execute(
        "SELECT COUNT(*) AS like_count FROM likes WHERE post_id = %s",
        (post_id,),
    ).fetchone()
    return row["like_count"]


# ---------- Posts ----------


# List posts, newest first, PAGE_SIZE per page.
# Optional filters, which can be combined: ?programme=GI (author's
# programme), ?author=username, ?q=text (search), ?tag=python,
# ?category=projects. ?sort=latest|popular|trending changes the order.
# We ask for one extra post: if it comes back, there is a next page.
# The filters are in the SQL query itself, so has_next stays correct.
@router.get("")
def list_posts(
    page: int = Query(default=1, ge=1),
    programme: str | None = Query(default=None, max_length=10),
    author: str | None = Query(default=None, max_length=40),
    category: str | None = Query(default=None, max_length=30),
    q: str | None = Query(default=None, max_length=100),
    tag: str | None = Query(default=None, max_length=30),
    sort: str = Query(default="latest", max_length=10),
    user=Depends(get_current_user),
    conn=Depends(get_db),
):
    if tag is not None:
        tag = tag.strip().lower()
    category = empty_to_none(category)
    if category is not None and not is_valid_category(category):
        raise HTTPException(status_code=422, detail="Unknown category.")
    # An empty "?sort=" (for example from the search form) means latest.
    sort = empty_to_none(sort) or "latest"
    if sort not in SORT_ORDERS:
        raise HTTPException(status_code=422, detail="Unknown sort.")
    rows = fetch_posts(
        conn,
        user,
        programme=empty_to_none(programme),
        author=empty_to_none(author),
        category=category,
        q=q,
        tag=empty_to_none(tag),
        sort=sort,
        limit=PAGE_SIZE + 1,
        offset=(page - 1) * PAGE_SIZE,
    )

    has_next = len(rows) > PAGE_SIZE
    posts = [PostOut(**row) for row in rows[:PAGE_SIZE]]
    return {"posts": posts, "has_next": has_next}


# Show one post.
@router.get("/{post_id}", response_model=PostOut)
def get_post(post_id: int, user=Depends(get_current_user), conn=Depends(get_db)):
    return load_post(conn, post_id, user)


# Create a post for the logged-in user.
# A poll can only be added here, when the post is created.
@router.post("", status_code=201, response_model=PostOut)
def create_post(
    data: PostIn, user=Depends(require_user), conn=Depends(get_db)
):
    row = conn.execute(
        "INSERT INTO posts (author_id, title, body, category) "
        "VALUES (%s, %s, %s, %s) RETURNING id",
        (user["id"], data.title, data.body, data.category),
    ).fetchone()
    save_post_tags(conn, row["id"], data.tags)
    if data.poll_options is not None:
        save_poll_options(conn, row["id"], data.poll_options)
    conn.commit()
    logger.info("Post %s created by user %s", row["id"], user["id"])
    return load_post(conn, row["id"], user)


# Edit a post. Only its author may do it.
# The category can change; a poll cannot (it is only set at creation).
@router.put("/{post_id}", response_model=PostOut)
def update_post(
    post_id: int, data: PostIn, user=Depends(require_user), conn=Depends(get_db)
):
    post = load_post(conn, post_id, user)
    check_owner(post, user)
    conn.execute(
        "UPDATE posts SET title = %s, body = %s, category = %s WHERE id = %s",
        (data.title, data.body, data.category, post_id),
    )
    save_post_tags(conn, post_id, data.tags)
    conn.commit()
    return load_post(conn, post_id, user)


# Delete a post. Only its author may do it.
# Its likes and comments are deleted too (ON DELETE CASCADE in schema.sql).
@router.delete("/{post_id}", status_code=204)
def delete_post(post_id: int, user=Depends(require_user), conn=Depends(get_db)):
    post = load_post(conn, post_id, user)
    check_owner(post, user)
    conn.execute("DELETE FROM posts WHERE id = %s", (post_id,))
    conn.commit()
    delete_upload(post["image_path"])
    logger.info("Post %s deleted by user %s", post_id, user["id"])


# ---------- Post image ----------


# Add or replace the image of a post (author only). The old file is deleted.
@router.post("/{post_id}/image", response_model=PostOut)
def upload_post_image(
    post_id: int, file: UploadFile, user=Depends(require_user), conn=Depends(get_db)
):
    post = load_post(conn, post_id, user)
    check_owner(post, user)
    filename = save_post_image(file)
    conn.execute("UPDATE posts SET image_path = %s WHERE id = %s", (filename, post_id))
    conn.commit()
    delete_upload(post["image_path"])
    return load_post(conn, post_id, user)


# Remove the image of a post (author only).
@router.delete("/{post_id}/image", response_model=PostOut)
def remove_post_image(post_id: int, user=Depends(require_user), conn=Depends(get_db)):
    post = load_post(conn, post_id, user)
    check_owner(post, user)
    conn.execute("UPDATE posts SET image_path = NULL WHERE id = %s", (post_id,))
    conn.commit()
    delete_upload(post["image_path"])
    return load_post(conn, post_id, user)


# ---------- Likes ----------


# Like a post.
# "ON CONFLICT DO NOTHING" means liking twice is not an error.
@router.post("/{post_id}/like")
def like_post(
    post_id: int, user=Depends(require_user), conn=Depends(get_db)
):
    post = load_post(conn, post_id, user)
    conn.execute(
        "INSERT INTO likes (user_id, post_id) VALUES (%s, %s) "
        "ON CONFLICT DO NOTHING",
        (user["id"], post_id),
    )
    notify(conn, post["author_id"], user["id"], "like", post_id)
    conn.commit()
    return {"like_count": count_likes(conn, post_id)}


# Remove my like from a post (nothing happens if I had not liked it).
@router.delete("/{post_id}/like")
def unlike_post(post_id: int, user=Depends(require_user), conn=Depends(get_db)):
    load_post(conn, post_id, user)
    conn.execute(
        "DELETE FROM likes WHERE user_id = %s AND post_id = %s",
        (user["id"], post_id),
    )
    conn.commit()
    return {"like_count": count_likes(conn, post_id)}


# ---------- Comments ----------


# List the comments of a post, oldest first.
@router.get("/{post_id}/comments", response_model=list[CommentOut])
def list_comments(post_id: int, conn=Depends(get_db)):
    load_post(conn, post_id, None)
    rows = conn.execute(
        """
        SELECT c.id, c.post_id, c.body, c.created_at, c.author_id,
               u.username AS author
        FROM comments c
        JOIN users u ON u.id = c.author_id
        WHERE c.post_id = %s
        ORDER BY c.created_at ASC, c.id ASC
        """,
        (post_id,),
    ).fetchall()
    return rows


# Add a comment to a post, as the logged-in user.
@router.post("/{post_id}/comments", status_code=201, response_model=CommentOut)
def create_comment(
    post_id: int,
    data: CommentIn,
    user=Depends(require_user),
    conn=Depends(get_db),
):
    post = load_post(conn, post_id, user)
    row = conn.execute(
        "INSERT INTO comments (post_id, author_id, body) VALUES (%s, %s, %s) "
        "RETURNING id",
        (post_id, user["id"], data.body),
    ).fetchone()
    notify(conn, post["author_id"], user["id"], "comment", post_id)
    conn.commit()
    return load_comment(conn, row["id"])


# Delete a comment. Only its author may do it.
@comments_router.delete("/{comment_id}", status_code=204)
def delete_comment(comment_id: int, user=Depends(require_user), conn=Depends(get_db)):
    comment = load_comment(conn, comment_id)
    check_owner(comment, user)
    conn.execute("DELETE FROM comments WHERE id = %s", (comment_id,))
    conn.commit()
