# EST Connect

EST Connect is a small blog for the students of **EST Tétouan**. Students sign up with their school email, write posts, comment, like, and follow what happens on their posts.

## Features

- **Accounts**: register with a school email (verified by email), log in, log out. Passwords are hashed with bcrypt; the login uses a session cookie.
- **Posts**: create, read, edit and delete. Only the author can edit or delete a post. A post can have an image and up to 5 tags.
- **Comments and likes**: only the author can delete a comment. Liking twice is not an error.
- **Profiles**: display name, bio, programme (filière), avatar, and the user's posts. You can filter posts by programme.
- **Search and tags**: search in titles and bodies, filter by tag, and see the popular tags. Filters and pagination work together and stay in the URL, so you can share a filtered page.
- **Notifications**: you are notified when someone likes or comments on your post (🔔 in the nav bar).
- **Pagination**: 5 posts per page, with Newer / Older links.
- **Security**:
  - CSRF token on every request that changes data.
  - Login rate limiting: after 5 failed tries in 15 minutes, logins are blocked for a while.
  - Uploaded images are checked and re-saved with Pillow.
  - SQL always uses placeholders, and user text is shown with `textContent`.
- **Errors and logs**: every API error has the same shape, `{"detail": "..."}`. Every request is logged with its status and duration.

## Architecture

```
Browser
  │  HTML pages + JavaScript (fetch, X-CSRF-Token header)
  ▼
FastAPI  ──  /api/...      JSON API
         ──  /uploads/...  uploaded images (UPLOAD_DIR)
         ──  /...          pages from app/static
  │  SQL with placeholders (psycopg)
  ▼
PostgreSQL  (users, posts, comments, likes, tags, post_tags,
             notifications, email_verifications, login_attempts)
```

FastAPI serves the pages and the API from the same address, so the session cookie works without CORS.

| File in `app/`        | Role |
|-----------------------|------|
| `main.py`             | Creates the app, middlewares, routers, static files |
| `auth.py`             | Register, login, logout, email verification, `get_current_user` / `require_user` / `require_verified_user` |
| `posts.py`            | Posts, likes, comments, post images |
| `users.py`            | Profiles and avatars |
| `programmes.py`       | The list of programmes (the only place to edit it) |
| `tags.py`             | Saving tags, popular tags |
| `notifications.py`    | Creating and listing notifications |
| `uploads.py`          | Image checks, resizing and saving |
| `csrf.py`             | CSRF token and check |
| `rate_limit.py`       | Failed login counting |
| `verification.py`, `mailer.py` | Verification tokens and sending emails |
| `errors.py`, `logging_config.py` | Error format and logging |
| `schema.sql`, `init_db.py` | Database tables, created or updated at each start |

## Tech stack

| Part      | Technology                                      |
|-----------|-------------------------------------------------|
| Backend   | Python, FastAPI, Uvicorn                        |
| Database  | PostgreSQL 16, psycopg 3 (no ORM)               |
| Auth      | bcrypt, Starlette SessionMiddleware             |
| Images    | Pillow, python-multipart (file uploads)         |
| Email     | Python `smtplib`                                |
| Frontend  | Plain HTML, CSS and JavaScript (no framework)   |
| Deploy    | Docker, Docker Compose                          |

## API

- "Logged in" means any logged-in user.
- "Verified" means a logged-in user whose email is verified. Others get `403 Verify your email first`.
- "Author" means the person who wrote the post or comment. Anyone else gets `403`.
- Not logged in gives `401`. Something that does not exist gives `404`. Invalid data gives `422`.
- Every `POST`, `PUT` and `DELETE` needs the header `X-CSRF-Token`, except register and login. A request without it gets `403`.

| Method | Route                                   | Who can call it | Success |
|--------|-----------------------------------------|-----------------|---------|
| POST   | `/api/auth/register`                    | Anyone          | 201 |
| POST   | `/api/auth/login`                       | Anyone (429 after 5 failures) | 200 |
| POST   | `/api/auth/logout`                      | Anyone          | 204 |
| GET    | `/api/auth/me`                          | Logged in       | 200 |
| GET    | `/api/auth/csrf`                        | Anyone          | 200 |
| GET    | `/api/auth/verify?token=...`            | Anyone (link in the email, HTML page) | 200 |
| POST   | `/api/auth/resend-verification`         | Logged in (1 per minute) | 200 |
| GET    | `/api/posts?page=&q=&tag=&programme=&author=` | Anyone    | 200 |
| GET    | `/api/posts/{id}`                       | Anyone          | 200 |
| POST   | `/api/posts`                            | Verified        | 201 |
| PUT    | `/api/posts/{id}`                       | Author          | 200 |
| DELETE | `/api/posts/{id}`                       | Author          | 204 |
| POST   | `/api/posts/{id}/image`                 | Author (multipart, field `file`) | 200 |
| DELETE | `/api/posts/{id}/image`                 | Author          | 200 |
| POST   | `/api/posts/{id}/like`                  | Verified        | 200 |
| DELETE | `/api/posts/{id}/like`                  | Logged in       | 200 |
| GET    | `/api/posts/{id}/comments`              | Anyone          | 200 |
| POST   | `/api/posts/{id}/comments`              | Verified        | 201 |
| DELETE | `/api/comments/{id}`                    | Author          | 204 |
| GET    | `/api/users/{username}`                 | Anyone          | 200 |
| PUT    | `/api/users/me`                         | Logged in       | 200 |
| POST   | `/api/users/me/avatar`                  | Logged in (multipart, field `file`) | 200 |
| GET    | `/api/programmes`                       | Anyone          | 200 |
| GET    | `/api/tags`                             | Anyone          | 200 |
| GET    | `/api/notifications`                    | Logged in       | 200 |
| GET    | `/api/notifications/unread-count`       | Logged in       | 200 |
| POST   | `/api/notifications/read`               | Logged in       | 204 |

FastAPI also generates interactive docs at http://localhost:8000/docs.

## Configuration (`.env`)

Copy `.env.example` to `.env`. Never commit `.env`.

| Variable | Meaning |
|----------|---------|
| `SECRET_KEY` | Signs the session cookie. Use a long random value. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Database account, used by the `db` container |
| `DATABASE_URL` | How the app connects to PostgreSQL (`localhost` for local runs; Docker replaces it with `db`) |
| `ALLOWED_EMAIL_DOMAIN` | Only emails ending with `@` + this domain can register (default `etu.uae.ac.ma`) |
| `APP_URL` | Address of the site, used in the link of the verification email (default `http://localhost:8000`) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | Email server. Port 587 uses STARTTLS. |
| `UPLOAD_DIR` | Folder for uploaded images (default `uploads`) |

### Email verification in development

If `SMTP_HOST` is empty, **no email is sent**. The verification link is written in the server log instead:

```
WARNING app.mailer: SMTP_HOST is not set, email NOT sent.
...
http://localhost:8000/api/auth/verify?token=...
```

Copy the link into your browser to verify the account. With Docker, read the log with `docker compose logs web`.

Until their email is verified, a user can log in and read, but cannot create posts, comments or likes. A yellow bar under the nav lets them resend the email (at most once per minute). Accounts created before email verification existed are treated as verified.

## Prerequisites

- Git
- Python 3.11 or 3.12 (only for local development)
- Docker Desktop (it must be running)

## Run with Docker (easiest)

```bash
git clone <repo-url>
cd <repo-folder>
cp .env.example .env
docker compose up -d --build
```

Then open http://localhost:8000.

When the `web` container starts, it creates or updates the tables (`python -m app.init_db`), then starts the server. It waits until the database is healthy. The data survives when the containers are recreated, thanks to two named volumes:

- `db_data` holds the database.
- `uploads_data` holds the uploaded images.

> **Important:** in `.env`, the password inside `DATABASE_URL` must be the same as `POSTGRES_PASSWORD`. PostgreSQL only reads `POSTGRES_PASSWORD` the **first** time the data volume is created. If you change it later, the old password stays active. Change it back, or delete the data with `docker compose down -v`.

## Run locally (for development)

These commands use Git Bash on Windows. Here, only the database runs in Docker, and the app runs on your computer with auto-reload.

```bash
# 1. Create and activate a virtual environment
python -m venv venv
source venv/Scripts/activate        # on macOS/Linux: source venv/bin/activate

# 2. Install the Python packages
pip install -r requirements.txt

# 3. Create your .env (if not done yet)
cp .env.example .env

# 4. Start only the database
docker compose up -d db

# 5. Create or update the tables (safe to run many times)
python -m app.init_db

# 6. Start the app with auto-reload
uvicorn app.main:app --reload --env-file .env
```

Then open http://localhost:8000. Locally, uploaded images go to the `uploads/` folder of the project (ignored by Git).

## Stop

```bash
docker compose down        # stops and removes the containers, KEEPS the data
```

> ⚠️ `docker compose down -v` also deletes the `db_data` and `uploads_data` volumes: **all users, posts, comments and images are lost**.

## Troubleshooting

- **"port is already allocated" / address already in use (8000 or 5432)**: another program is using the port, for example a local `uvicorn` or a local PostgreSQL. Stop it (Ctrl+C in its terminal), or check what is running with `docker ps`.
- **"Cannot connect to the Docker daemon" / "error during connect"**: Docker Desktop is not running. Start it, wait until it says "running", then try again.
- **"connection refused" when running locally**: the database is not started. Run `docker compose up -d db` and check it with `docker compose ps`. Also check that `DATABASE_URL` in `.env` uses `localhost`.
- **"password authentication failed"**: the passwords in `.env` do not match the one the database was created with (see the note in "Run with Docker").
- **"Invalid or missing CSRF token"**: reload the page. After logging in or out, the session (and its token) is new.
- **"Too many attempts, try again later"**: 5 wrong passwords in 15 minutes for this username. Wait 15 minutes.
- **No verification email**: without `SMTP_HOST`, the link is in the server log (see "Email verification in development").
- **See the logs of the app**: `docker compose logs web`
