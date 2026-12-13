-- Social features: follows and private messages.
-- Safe to run many times, like schema.sql (init_db runs it right after).

-- Who follows whom. The primary key stops following the same person twice.
-- The CHECK stops a user from following themselves.
CREATE TABLE IF NOT EXISTS follows (
    follower_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    followed_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (follower_id, followed_id),
    CHECK (follower_id <> followed_id)
);

-- Makes "who follows X" fast (the primary key already covers "who X follows").
CREATE INDEX IF NOT EXISTS follows_followed_idx ON follows (followed_id);


-- Notifications of type 'follow' have no post, so post_id may now be NULL.
-- Old rows keep their post_id.
ALTER TABLE notifications ALTER COLUMN post_id DROP NOT NULL;

-- The old CHECK only allowed 'like' and 'comment'. We drop it and add it back
-- with 'follow' too. The name below is the one PostgreSQL gave it.
ALTER TABLE notifications DROP CONSTRAINT IF EXISTS notifications_type_check;
ALTER TABLE notifications ADD CONSTRAINT notifications_type_check
    CHECK (type IN ('like', 'comment', 'follow'));


-- Private messages. read_at is NULL until the recipient opens the chat.
CREATE TABLE IF NOT EXISTS messages (
    id           INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sender_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    recipient_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    body         TEXT NOT NULL CHECK (char_length(body) <= 2000),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    read_at      TIMESTAMPTZ,
    CHECK (sender_id <> recipient_id)
);

-- Makes "my unread messages" fast.
CREATE INDEX IF NOT EXISTS messages_recipient_read_idx
    ON messages (recipient_id, read_at);

-- Makes "the chat between two users" fast.
CREATE INDEX IF NOT EXISTS messages_pair_idx
    ON messages (sender_id, recipient_id, id);
