from fastapi import APIRouter, Depends, HTTPException

from .auth import require_user
from .db import get_db
from .models_content import PollVoteIn

# The route lives under /api/posts, like the like and comment routes,
# so it is in a separate file without mixing up posts.py.
router = APIRouter(prefix="/api/posts", tags=["polls"])


# Load the poll of one post, or None when the post has no poll.
# Each option comes with its number of votes. my_vote is the id of the
# option the logged-in user chose (None for a visitor or before voting).
def get_poll(conn, post_id, user):
    options = conn.execute(
        """
        SELECT o.id, o.text,
               (SELECT COUNT(*) FROM poll_votes v WHERE v.option_id = o.id) AS votes
        FROM poll_options o
        WHERE o.post_id = %s
        ORDER BY o.position, o.id
        """,
        (post_id,),
    ).fetchall()

    # A post without options has no poll: the API sends null.
    if len(options) == 0:
        return None

    my_vote = None
    if user is not None:
        row = conn.execute(
            "SELECT option_id FROM poll_votes WHERE post_id = %s AND user_id = %s",
            (post_id, user["id"]),
        ).fetchone()
        if row is not None:
            my_vote = row["option_id"]

    total_votes = 0
    for option in options:
        total_votes += option["votes"]

    return {"options": options, "total_votes": total_votes, "my_vote": my_vote}


# Save the poll of a new post. "texts" is already cleaned by PostIn
# (2 to 5 options). The caller commits the transaction.
# position keeps the order chosen in the form.
def save_poll_options(conn, post_id, texts):
    for position, text in enumerate(texts):
        conn.execute(
            "INSERT INTO poll_options (post_id, text, position) VALUES (%s, %s, %s)",
            (post_id, text, position),
        )


# Vote for one option of a poll. Only logged-in users may vote.
# Voting again replaces the previous vote (one vote per user per post).
@router.post("/{post_id}/vote")
def vote(
    post_id: int,
    data: PollVoteIn,
    user=Depends(require_user),
    conn=Depends(get_db),
):
    post = conn.execute("SELECT id FROM posts WHERE id = %s", (post_id,)).fetchone()
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found.")

    # The option must exist AND belong to this post, so a visitor cannot
    # vote for an option of another post.
    option = conn.execute(
        "SELECT id FROM poll_options WHERE id = %s AND post_id = %s",
        (data.option_id, post_id),
    ).fetchone()
    if option is None:
        raise HTTPException(status_code=404, detail="Poll option not found.")

    conn.execute(
        "INSERT INTO poll_votes (user_id, post_id, option_id) VALUES (%s, %s, %s) "
        "ON CONFLICT (user_id, post_id) DO UPDATE SET option_id = EXCLUDED.option_id",
        (user["id"], post_id, data.option_id),
    )
    conn.commit()

    # Send the fresh results back, so the page can redraw the bars.
    return get_poll(conn, post_id, user)
