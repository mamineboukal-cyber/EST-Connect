CREATE TABLE IF NOT EXISTS users (
    id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username      TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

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

-- Failed logins, used to block password guessing (see app/rate_limit.py).
CREATE TABLE IF NOT EXISTS login_attempts (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username   TEXT NOT NULL,
    ip         TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Makes "count the recent failures of this username" fast.
CREATE INDEX IF NOT EXISTS login_attempts_username_idx
    ON login_attempts (username, created_at);


-- Email verification (feature 3).
-- email can be NULL in the database so old accounts keep working,
-- but the API requires it for every new account.
ALTER TABLE users ADD COLUMN IF NOT EXISTS email TEXT UNIQUE;

-- When this column is first added, existing accounts get "true": they were
-- created before verification existed, so we trust them. Right after, the
-- default becomes "false" for every new account.
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified BOOLEAN NOT NULL DEFAULT true;
ALTER TABLE users ALTER COLUMN email_verified SET DEFAULT false;

-- One row per verification link. We store only the hash of the token.
CREATE TABLE IF NOT EXISTS email_verifications (
    id         INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    token_hash TEXT UNIQUE NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);


-- Profiles (feature 4). All optional, so existing users keep working.
-- The list of valid programmes is in app/programmes.py.
ALTER TABLE users ADD COLUMN IF NOT EXISTS display_name TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS bio TEXT CHECK (char_length(bio) <= 300);
ALTER TABLE users ADD COLUMN IF NOT EXISTS programme TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar_path TEXT;


-- Tags (feature 5). Names are always lowercase (checked by PostIn too).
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


-- Optional image of a post (feature 6): the file name in UPLOAD_DIR.
ALTER TABLE posts ADD COLUMN IF NOT EXISTS image_path TEXT;


-- Notifications (feature 7): user_id receives it, actor_id did the action.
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
