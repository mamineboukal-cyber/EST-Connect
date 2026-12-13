import os

import psycopg
from psycopg.rows import dict_row

from .auth import DEV_USERNAMES, find_or_create_dev_user
from .init_db import init_db

# Fills the database with demo data, to try the app without Google.
# Run it with:  python -m app.seed_demo
# It is safe to run many times: every row is looked up before it is created.

# Demo posts: (author, title, body, category, poll options or None).
POSTS = [
    ("alice", "Welcome to EST Connect", "Say hello and introduce yourself!", "campus", None),
    ("alice", "Summer internship at a Tétouan startup", "They look for two web developers for July and August.", "internships", None),
    ("bob", "Where do we meet for the project?", "Which place do you prefer for our group work?", "projects", ["Library", "Cafeteria", "Online"]),
    ("carol", "Exam revision notes (GI)", "I shared my summaries for the networking course.", "resources", None),
    ("dave", "How do I install PostgreSQL?", "Does anyone have a simple guide for Windows?", "questions", None),
]

# Demo comments: (post title, author, text).
COMMENTS = [
    ("Welcome to EST Connect", "bob", "Hello everyone!"),
    ("Welcome to EST Connect", "carol", "Glad to be here."),
    ("How do I install PostgreSQL?", "alice", "Use the Docker image, it is easier."),
]

# Demo likes: (post title, user).
LIKES = [
    ("Welcome to EST Connect", "bob"),
    ("Welcome to EST Connect", "carol"),
    ("Welcome to EST Connect", "dave"),
    ("Exam revision notes (GI)", "alice"),
    ("Exam revision notes (GI)", "bob"),
]

# Demo poll votes: (post title, user, option text).
VOTES = [
    ("Where do we meet for the project?", "alice", "Library"),
    ("Where do we meet for the project?", "carol", "Library"),
    ("Where do we meet for the project?", "dave", "Online"),
]

# Demo follows: (follower, followed).
FOLLOWS = [
    ("alice", "bob"),
    ("alice", "carol"),
    ("bob", "alice"),
    ("carol", "alice"),
    ("dave", "alice"),
]

# Demo messages: (sender, recipient, text).
MESSAGES = [
    ("alice", "bob", "Hi Bob, are you free to work on the project tomorrow?"),
    ("bob", "alice", "Yes, after 2 pm at the library."),
    ("carol", "alice", "Can you send me the internship link?"),
]

EVENT_TITLE = "Welcome day for new students"
EVENT_GOING = ["alice", "bob", "carol"]


# Return the id of a row, or None. query must select one "id" column.
def find_id(conn, query, params):
    row = conn.execute(query, params).fetchone()
    if row is None:
        return None
    return row["id"]


# Create the 4 demo users (if missing) and return {username: id}.
def seed_users(conn):
    ids = {}
    for username in DEV_USERNAMES:
        ids[username] = find_or_create_dev_user(conn, username)["id"]
    return ids


# Create the posts and their poll options. Returns {title: post id}.
def seed_posts(conn, users):
    posts = {}
    for author, title, body, category, poll in POSTS:
        post_id = find_id(
            conn,
            "SELECT id FROM posts WHERE author_id = %s AND title = %s",
            (users[author], title),
        )
        if post_id is None:
            post_id = conn.execute(
                "INSERT INTO posts (author_id, title, body, category) "
                "VALUES (%s, %s, %s, %s) RETURNING id",
                (users[author], title, body, category),
            ).fetchone()["id"]
            for position, text in enumerate(poll or []):
                conn.execute(
                    "INSERT INTO poll_options (post_id, text, position) "
                    "VALUES (%s, %s, %s)",
                    (post_id, text, position),
                )
        posts[title] = post_id
    return posts


# Comments, likes and poll votes on the demo posts.
def seed_reactions(conn, users, posts):
    for title, author, text in COMMENTS:
        exists = find_id(
            conn,
            "SELECT id FROM comments WHERE post_id = %s AND author_id = %s AND body = %s",
            (posts[title], users[author], text),
        )
        if exists is None:
            conn.execute(
                "INSERT INTO comments (post_id, author_id, body) VALUES (%s, %s, %s)",
                (posts[title], users[author], text),
            )

    for title, username in LIKES:
        conn.execute(
            "INSERT INTO likes (user_id, post_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (users[username], posts[title]),
        )

    for title, username, option_text in VOTES:
        option_id = find_id(
            conn,
            "SELECT id FROM poll_options WHERE post_id = %s AND text = %s",
            (posts[title], option_text),
        )
        conn.execute(
            "INSERT INTO poll_votes (user_id, post_id, option_id) VALUES (%s, %s, %s) "
            "ON CONFLICT DO NOTHING",
            (users[username], posts[title], option_id),
        )


# Follows between the demo users.
def seed_follows(conn, users):
    for follower, followed in FOLLOWS:
        conn.execute(
            "INSERT INTO follows (follower_id, followed_id) VALUES (%s, %s) "
            "ON CONFLICT DO NOTHING",
            (users[follower], users[followed]),
        )


# One event next week, with a few RSVPs.
def seed_event(conn, users):
    event_id = find_id(
        conn,
        "SELECT id FROM events WHERE creator_id = %s AND title = %s",
        (users["alice"], EVENT_TITLE),
    )
    if event_id is None:
        event_id = conn.execute(
            "INSERT INTO events (creator_id, title, description, location, starts_at) "
            "VALUES (%s, %s, %s, %s, now() + interval '7 days') RETURNING id",
            (
                users["alice"],
                EVENT_TITLE,
                "Meet the teachers and the other students.",
                "Amphi 1, EST Tétouan",
            ),
        ).fetchone()["id"]
    for username in EVENT_GOING:
        conn.execute(
            "INSERT INTO event_rsvps (user_id, event_id) VALUES (%s, %s) "
            "ON CONFLICT DO NOTHING",
            (users[username], event_id),
        )


# A few private messages (unread, so the badge shows a number).
def seed_messages(conn, users):
    for sender, recipient, text in MESSAGES:
        exists = find_id(
            conn,
            "SELECT id FROM messages WHERE sender_id = %s AND recipient_id = %s AND body = %s",
            (users[sender], users[recipient], text),
        )
        if exists is None:
            conn.execute(
                "INSERT INTO messages (sender_id, recipient_id, body) VALUES (%s, %s, %s)",
                (users[sender], users[recipient], text),
            )


def seed():
    # Make sure all the tables exist first (init_db is safe to repeat).
    init_db()
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
        users = seed_users(conn)
        posts = seed_posts(conn, users)
        seed_reactions(conn, users, posts)
        seed_follows(conn, users)
        seed_event(conn, users)
        seed_messages(conn, users)
        # "with" commits when the block ends without an error.
    print("Demo data ready. Demo users: " + ", ".join(DEV_USERNAMES))


if __name__ == "__main__":
    seed()
