# EST Connect

EST Connect is a small blog for the students of **EST Tétouan**. Students can create an account, write posts, comment on posts and like them.

## Features

- Register, log in and log out (passwords hashed with bcrypt, session cookie)
- Posts: create, read, edit and delete. Only the author can edit or delete a post.
- Comments on posts. Only the author can delete a comment.
- Likes: like or unlike a post, with a like count
- Pagination on the home page (5 posts per page, Newer / Older links)

## Architecture

```
Browser
  │  HTML pages + JavaScript (fetch)
  ▼
FastAPI  ──  /api/...  (JSON)       also serves the pages in app/static
  │  SQL with %s placeholders (psycopg)
  ▼
PostgreSQL  (tables: users, posts, comments, likes)
```

FastAPI serves the pages and the API from the same address, so the session cookie works without CORS.

## Tech stack

| Part      | Technology                                 |
|-----------|--------------------------------------------|
| Backend   | Python, FastAPI, Uvicorn                   |
| Database  | PostgreSQL 16, psycopg 3 (no ORM)          |
| Auth      | bcrypt, Starlette SessionMiddleware        |
| Frontend  | Plain HTML, CSS and JavaScript (no framework) |
| Deploy    | Docker, Docker Compose                     |

## API

"Logged in" means any logged-in user. "Author" means the person who wrote the post or comment: anyone else gets `403`. Not logged in gives `401`. A post or comment that does not exist gives `404`.

| Method | Route                          | Who can call it | Success |
|--------|--------------------------------|-----------------|---------|
| POST   | `/api/auth/register`           | Anyone          | 201 |
| POST   | `/api/auth/login`              | Anyone          | 200 |
| POST   | `/api/auth/logout`             | Anyone          | 204 |
| GET    | `/api/auth/me`                 | Logged in       | 200 |
| GET    | `/api/posts?page=N`            | Anyone          | 200 |
| GET    | `/api/posts/{id}`              | Anyone          | 200 |
| POST   | `/api/posts`                   | Logged in       | 201 |
| PUT    | `/api/posts/{id}`              | Author          | 200 |
| DELETE | `/api/posts/{id}`              | Author          | 204 |
| POST   | `/api/posts/{id}/like`         | Logged in       | 200 |
| DELETE | `/api/posts/{id}/like`         | Logged in       | 200 |
| GET    | `/api/posts/{id}/comments`     | Anyone          | 200 |
| POST   | `/api/posts/{id}/comments`     | Logged in       | 201 |
| DELETE | `/api/comments/{id}`           | Author          | 204 |

FastAPI also generates interactive docs at http://localhost:8000/docs.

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

When the `web` container starts, it creates the tables if they are missing (`python -m app.init_db`) and then starts the server. It waits until the database is healthy.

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

# 5. Create the tables (safe to run many times)
python -m app.init_db

# 6. Start the app with auto-reload
uvicorn app.main:app --reload --env-file .env
```

Then open http://localhost:8000.

## Stop

```bash
docker compose down        # stops and removes the containers, KEEPS the data
```

> ⚠️ `docker compose down -v` also deletes the `db_data` volume: **all users, posts and comments are lost**.

## Troubleshooting

- **"port is already allocated" / address already in use (8000 or 5432)**: another program is using the port, for example a local `uvicorn` or a local PostgreSQL. Stop it (Ctrl+C in its terminal), or check what is running with `docker ps`.
- **"Cannot connect to the Docker daemon" / "error during connect"**: Docker Desktop is not running. Start it, wait until it says "running", then try again.
- **"connection refused" when running locally**: the database is not started. Run `docker compose up -d db` and check it with `docker compose ps`. Also check that `DATABASE_URL` in `.env` uses `localhost`.
- **"password authentication failed"**: the passwords in `.env` do not match the one the database was created with (see the note in "Run with Docker").
- **See the logs of the app**: `docker compose logs web`
