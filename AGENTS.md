# AGENTS.md

EST Connect: a small FastAPI + PostgreSQL blog. Single app, no frontend build step, no ORM.
`README.md` is the source for the API table, env vars, and Docker details; this file covers what is easy to get wrong.

## Commands

There is **no test suite, linter, formatter, typecheck, or CI**. Do not invent `pytest`/`ruff`/`npm` commands; verify changes against a running server.

```powershell
# Full stack (rebuild after changing app/ — Docker COPYs it into the image)
docker compose up -d --build

# Local development (DB in Docker, app on host, auto-reload)
docker compose up -d db
python -m app.init_db
uvicorn app.main:app --reload --env-file .env
```

- `python -m app.init_db` loads `.env` itself; `uvicorn` does **not** — omitting `--env-file .env` raises `KeyError: SECRET_KEY`.
- Docker image uses Python 3.12 (`python:3.12-slim`); README supports 3.11/3.12. Match that when adding syntax.
- Manual API checks need a session cookie and, for POST/PUT/DELETE, `X-CSRF-Token` from `GET /api/auth/csrf`. There are no CSRF exemptions; the Google login routes are GET redirects. `other.txt` is a stray tracked curl cookie jar, not configuration.
- Google login needs `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`; without them startup still works but `/api/auth/google/login` returns 503. `APP_URL` must match the redirect URI registered in Google Cloud.

## Wiring

- `app/main.py` creates the app, registers routers, mounts `/uploads` from `UPLOAD_DIR`, then mounts `/` to `app/static` **last**. That final mount hides anything registered after it.
- Middleware order is reversed: the last `add_middleware` runs first. CSRF is added before `SessionMiddleware` so it runs after the session exists. Logging is added last so it measures the whole request.
- `app/db.py` yields a new psycopg connection per request with `dict_row` and **no autocommit**. Any write route/helper must call `conn.commit()`; read-only routes need not.
- SQL uses raw psycopg: `%s` placeholders normally, named `%(name)s` for the shared `POSTS_QUERY` in `app/posts.py`. It is used for both list and single-post reads — extend it rather than duplicating post queries.
- `PostOut` is built from raw dict rows; every SELECT alias (`author`, `like_count`, `image_url`, …) must match the Pydantic model fields in `app/models.py`.
- `app/programmes.py` is the only place to edit programmes; the API and all dropdowns read from it.
- `UPLOAD_DIR` is outside `app/static` (default `uploads/`, ignored by Git/Docker). The DB stores only filenames; `upload_url()` builds `/uploads/...`. Keep that split when touching images.

## Database changes

- No migrations. Edit `app/schema.sql` so it stays **idempotent** (`CREATE TABLE/INDEX IF NOT EXISTS`, `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`); it runs on every container start and on each `python -m app.init_db`.
- Existing data must keep working: new user/post columns are added nullable or with a default (see `google_sub`, `email_verified`, profile columns).
- Password login, `login_attempts` and `email_verifications` were removed. `schema.sql` drops those tables; `password_hash` stays nullable for old rows and is unused.
- `db_data` keeps PostgreSQL data across restarts. Changing `POSTGRES_PASSWORD` later does not change the existing volume's password; `docker compose down -v` erases all users, posts, and images.

## Auth conventions

- Google OAuth uses Authlib's Starlette integration in `app/auth.py`; the OAuth `state` lives in the session. Build the callback from `APP_URL` + `/api/auth/google/callback`, never from the request Host header.
- Identity comes from the ID token: require `email_verified is True`, lowercase the email, check the domain against `ALLOWED_EMAIL_DOMAINS`, then look up by `google_sub`, then by email (link it), then create a user.
- Use only `get_current_user` and `require_user`; `require_verified_user` was removed. All Google users are verified.
- All API errors must be `{"detail": "one sentence"}`; handlers live in `app/errors.py` and Pydantic messages are reduced to the first problem.
- CSRF applies to every `/api/` POST/PUT/PATCH/DELETE. There is no exemption list in `app/csrf.py`; Google login and callback are GET redirects.

## Frontend

- Plain HTML/CSS/JS served directly from `app/static`; no bundler or modules. Each page includes `js/api.js` first, then `js/nav.js` (which calls `loadNav()` on load), then page-specific scripts. Keep that order.
- Use the global `api(path, {method, body})` helper: it adds the CSRF header, JSON encoding, FormData handling, and extracts `detail` from errors. Return `null` for 204.
- Render user text with `textContent`/`append` (never `innerHTML`). `cards.js` and `programmes.js` hold shared rendering and programme helpers.

## Style

The code is intentionally beginner-readable: small plain functions, long explanatory comments, no ORM or extra abstraction layers. Match that style rather than introducing frameworks or indirection.
