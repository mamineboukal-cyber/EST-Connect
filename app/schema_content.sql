-- Content features: post categories, polls and events with RSVP.
-- Like schema.sql, this file is safe to run many times: every statement
-- either does nothing or brings an old table up to date.
--
-- init_db runs schema.sql first, then every app/schema_*.sql file in
-- alphabetical order. Each developer keeps their own tables in their file.

-- Category of a post. Existing posts get the default "campus" and keep
-- working; PostIn checks the value against app/categories.py.
ALTER TABLE posts ADD COLUMN IF NOT EXISTS category TEXT NOT NULL DEFAULT 'campus';

-- The home page can filter by category, so this index keeps that fast.
CREATE INDEX IF NOT EXISTS posts_category_idx ON posts (category);

-- Likes did not have a date before. The "trending" sort needs it to count
-- only the likes of the last 7 days. Old likes get the current date.
ALTER TABLE likes ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT now();


-- The possible answers of a poll. A poll belongs to one post and is deleted
-- with it (ON DELETE CASCADE).
CREATE TABLE IF NOT EXISTS poll_options (
    id       INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    post_id  INTEGER NOT NULL REFERENCES posts (id) ON DELETE CASCADE,
    text     TEXT NOT NULL CHECK (char_length(text) BETWEEN 1 AND 80),
    position INTEGER NOT NULL
);

-- One vote per user per post: voting again replaces the vote (the API does
-- an "ON CONFLICT DO UPDATE"). Deleting the user, the post or the option
-- deletes the vote too.
CREATE TABLE IF NOT EXISTS poll_votes (
    user_id   INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    post_id   INTEGER NOT NULL REFERENCES posts (id) ON DELETE CASCADE,
    option_id INTEGER NOT NULL REFERENCES poll_options (id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, post_id)
);

-- Load the options of one post in order.
CREATE INDEX IF NOT EXISTS poll_options_post_idx ON poll_options (post_id, position);


-- An event created by a student. Deleting the creator deletes their events.
CREATE TABLE IF NOT EXISTS events (
    id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    creator_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title       TEXT NOT NULL CHECK (char_length(title) BETWEEN 1 AND 120),
    description TEXT NOT NULL DEFAULT '',
    location    TEXT NOT NULL DEFAULT '',
    starts_at   TIMESTAMPTZ NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Who goes to which event. One row per user per event.
CREATE TABLE IF NOT EXISTS event_rsvps (
    user_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    event_id INTEGER NOT NULL REFERENCES events (id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, event_id)
);

-- The events page sorts by date.
CREATE INDEX IF NOT EXISTS events_starts_at_idx ON events (starts_at);
