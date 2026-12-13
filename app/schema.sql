-- EST Connect database schema. This file is safe to run many times:
-- every statement either does nothing or brings an old table up to date.

-- Users sign in with Google. password_hash stays in the table for old test
-- accounts, but it is nullable and no route uses it any more.
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username      TEXT UNIQUE NOT NULL,
    password_hash TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE users ALTER COLUMN password_hash DROP NOT NULL;

-- The Google subject ("sub" in the ID token) links a user to one Google
-- account. It is unique and nullable for accounts that never used Google.
ALTER TABLE users ADD COLUMN IF NOT EXISTS google_sub TEXT UNIQUE;

-- Emails are always stored lowercase, so this UNIQUE check is effectively
-- case-insensitive. Old accounts without an email keep NULL.
ALTER TABLE users ADD COLUMN IF NOT EXISTS email TEXT UNIQUE;

-- Google tells us whether it verified the email. The column stays because
-- the API still sends email_verified to the browser.
-- When this column is first added, existing accounts get "true": they were
-- created before this change, so we trust them. Right after, the default
-- becomes "false" for every new account.
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT true;
ALTER TABLE users ALTER COLUMN email_verified SET DEFAULT false;

-- Profiles. All optional, so existing users keep working.
-- The list of valid programmes is in app/programmes.py.
ALTER TABLE users ADD COLUMN IF NOT EXISTS display_name TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS bio TEXT CHECK (char_length(bio) <= 300);
ALTER TABLE users ADD COLUMN IF NOT EXISTS programme TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_path TEXT;


CREATE TABLE IF NOT EXISTS posts (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    author_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title      TEXT NOT NULL CHECK (char_length(title) <= 120),
    body       TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    post_id    INTEGER NOT NULL REFERENCES posts (id) ON DELETE CASCADE,
    author_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    body       TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS likes (
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    post_id INTEGER NOT NULL REFERENCES posts (id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, post_id)
);


-- Tags. Names are always lowercase (checked by PostIn too).
CREATE TABLE IF NOT EXISTS tags (
    id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT UNIQUE NOT NULL CHECK (name = lower(name))
);

-- Which post has which tag. Deleting a post (or a tag) deletes its rows here.
CREATE TABLE IF NOT EXISTS post_tags (
    post_id INTEGER NOT NULL REFERENCES posts (id) ON DELETE CASCADE,
    tag_id  INTEGER NOT NULL REFERENCES tags (id) ON DELETE CASCADE,
    PRIMARY KEY (post_id, tag_id)
);


-- Optional image of a post: the file name in UPLOAD_DIR.
ALTER TABLE posts ADD COLUMN IF NOT EXISTS image_path TEXT;


-- Notifications: user_id receives it, actor_id did the action.
-- Deleting a user or a post deletes its notifications too.
CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    actor_id   INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    type       TEXT NOT NULL CHECK (type IN ('like', 'comment')),
    post_id    INTEGER NOT NULL REFERENCES posts (id) ON DELETE CASCADE,
    is_read    BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Makes "my latest notifications" fast.
CREATE INDEX IF NOT EXISTS notifications_user_idx
    ON notifications (user_id, created_at);


-- Password login, failed-login counting and email verification were removed.
-- Dropping these tables also removes their data on the next start.
DROP TABLE IF EXISTS login_attempts;
DROP TABLE IF EXISTS email_verifications;
