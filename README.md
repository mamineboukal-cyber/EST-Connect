# EST Connect

EST Connect is a small blog for the students of **EST Tétouan**. Students sign in with Google, write posts, comment, like, and follow what happens on their posts.

## Features

- **Accounts**: sign in with Google only (OAuth 2.0 Authorization Code flow with OpenID Connect). No password is used; the old `password_hash` column stays nullable for old test rows. The login uses a session cookie, and only email domains in `ALLOWED_EMAIL_DOMAINS` are accepted.
- **Posts**: create, read, edit and delete. Only the author can edit or delete a post. A post can have an image and up to 5 tags.
- **Comments and likes**: only the author can delete a comment. Liking twice is not an error.
- **Profiles**: display name, bio, programme (filière), avatar, and the user's posts. You can filter posts by programme.
- **Search and tags**: search in titles and bodies, filter by tag, and see the popular tags. Filters and pagination work together and stay in the URL, so you can share a filtered page.
- **Notifications**: you are notified when someone likes or comments on your post (🔔 in the nav bar).
- **Categories and sorting**: every post has one category (announcements, internships, projects, resources, questions, campus; the list is in `app/categories.py`). The home page has category chips and Latest / Trending / Popular tabs, kept in the URL. Trending = likes + 2 x comments of the last 7 days.
- **Polls**: when creating a post you can add a poll with 2 to 5 options. Each user has one vote per poll; voting again replaces it. Results are shown as bars.
- **Events**: students create events (title, place, date), everyone can browse upcoming and past events, and logged-in users can say they are going (RSVP).
- **Follow system**: follow / unfollow other students, see follower and following counts and lists on their profile, and get a notification when someone follows you.
- **Private messages**: one-to-one chats on `messages.html` (conversation list, chat, unread badge in the nav bar). The page asks for news every 5 seconds (no websockets); a sender can write at most 20 messages per minute.
- **Pagination**: 5 posts per page, with Newer / Older links.
- **Security**:
  - CSRF token on every request that changes data.
  - Google verifies the email address before we create or link an account.
  - The OAuth callback URL comes from `APP_URL`, never from the request's Host header.
  - Uploaded images are checked and re-saved with Pillow.
  - SQL always uses placeholders, and user text is shown with `textContent`.
- **Errors and logs**: every API error has the same shape, `{"detail": "..."}`. Every request is logged with its status and duration.

## Architecture

```
Browser
  │  HTML pages + JavaScript (fetch, X-CSRF-Token header)
  ▼
FastAPI  ──  /api/...              JSON API
         ──  /api/auth/google/...  OAuth redirect + callback
         ──  /uploads/...          uploaded images (UPLOAD_DIR)
         ──  /...                  pages from app/static
  │  SQL with placeholders (psycopg)
  ▼
PostgreSQL  (users, posts, comments, likes, tags, post_tags,
             notifications)

FastAPI also talks to Google over HTTPS to exchange the OAuth code for
tokens and read the signed ID token claims.
```

FastAPI serves the pages and the API from the same address, so the session cookie works without CORS.

| File in `app/`        | Role |
|-----------------------|------|
| `main.py`             | Creates the app, middlewares, routers, static files |
| `auth.py`             | Google login, logout, `get_current_user` / `require_user`, CSRF token, config |
| `posts.py`            | Posts, likes, comments, post images |
| `users.py`            | Profiles and avatars |
| `programmes.py`       | The list of programmes (the only place to edit it) |
| `tags.py`             | Saving tags, popular tags |
| `notifications.py`    | Creating and listing notifications |
| `uploads.py`          | Image checks, resizing and saving |
| `csrf.py`             | CSRF token and check |
| `errors.py`, `logging_config.py` | Error format and logging |
| `schema.sql`, `init_db.py` | Database tables, created or updated at each start |

## Tech stack

| Part      | Technology |
|-----------|------------|
| Backend   | Python, FastAPI, Uvicorn |
| Database  | PostgreSQL 16, psycopg 3 (no ORM) |
| Login     | Google OAuth 2.0 / OpenID Connect, Authlib, httpx |
| Session   | Starlette SessionMiddleware |
| Images    | Pillow, python-multipart (file uploads) |
| Frontend  | Plain HTML, CSS and JavaScript (no framework) |
| Deploy    | Docker, Docker Compose |

## Login flow

1. The student clicks **Sign in with Google** on `login.html`, which opens `GET /api/auth/google/login`.
2. Authlib saves a random `state` in the session and redirects the browser to Google with the scopes `openid email profile`.
3. Google sends the browser back to `GET /api/auth/google/callback` with a code.
4. Authlib checks the `state`, exchanges the code for tokens, and reads the ID token claims (`sub`, `email`, `email_verified`, `name`).
5. The callback refuses the login if:
   - `email_verified` is not true (403);
   - the email domain after the last `@` is not in `ALLOWED_EMAIL_DOMAINS` (redirect to `login.html?error=domain`).
6. The user is found by `google_sub`. If there is no such user, an account with the same email is linked by storing `google_sub` on it. Otherwise a new account is created:
   - username: the part of the email before `@`, lowercase letters and digits only, with a number added if it is already taken;
   - display name: the name from Google.
7. The session is cleared (this also creates a fresh CSRF token), `user_id` is stored, and the browser is redirected to `/`.
8. Any OAuth error is logged, and the browser is redirected to `login.html?error=google`.

If `GOOGLE_CLIENT_ID` or `GOOGLE_CLIENT_SECRET` is missing, the app still starts. The login route then answers `503 Google login is not configured` and writes a clear message to the log.

Old password-only accounts without an email cannot log in any more; they are treated as test data.

## API

- "Logged in" means any logged-in user.
- "Author" means the person who wrote the post or comment. Anyone else gets `403`.
- Not logged in gives `401`. Something that does not exist gives `404`. Invalid data gives `422`.
- Every `POST`, `PUT` and `DELETE` needs the header `X-CSRF-Token`. A request without it gets `403`.
- `GET /api/auth/google/login` and the callback are normal browser redirects, not JSON.

| Method | Route                                   | Who can call it | Success |
|--------|-----------------------------------------|-----------------|---------|
| GET    | `/api/auth/google/login`                | Anyone          | 302 |
| GET    | `/api/auth/google/callback`             | Anyone (Google redirects here) | 302 |
| POST   | `/api/auth/logout`                      | Anyone          | 204 |
| GET    | `/api/auth/me`                          | Logged in       | 200 |
| GET    | `/api/auth/csrf`                        | Anyone          | 200 |
| GET    | `/api/auth/config`                      | Anyone          | 200 |
| GET    | `/api/posts?page=&q=&tag=&programme=&author=` | Anyone    | 200 |
| GET    | `/api/posts/{id}`                       | Anyone          | 200 |
| POST   | `/api/posts`                            | Logged in       | 201 |
| PUT    | `/api/posts/{id}`                       | Author          | 200 |
| DELETE | `/api/posts/{id}`                       | Author          | 204 |
| POST   | `/api/posts/{id}/image`                 | Author (multipart, field `file`) | 200 |
| DELETE | `/api/posts/{id}/image`                 | Author          | 200 |
| POST   | `/api/posts/{id}/like`                  | Logged in       | 200 |
| DELETE | `/api/posts/{id}/like`                  | Logged in       | 200 |
| GET    | `/api/posts/{id}/comments`              | Anyone          | 200 |
| POST   | `/api/posts/{id}/comments`              | Logged in       | 201 |
| DELETE | `/api/comments/{id}`                    | Author          | 204 |
| GET    | `/api/users/{username}`                 | Anyone          | 200 |
| PUT    | `/api/users/me`                         | Logged in       | 200 |
| POST   | `/api/users/me/avatar`                  | Logged in (multipart, field `file`) | 200 |
| GET    | `/api/programmes`                       | Anyone          | 200 |
| GET    | `/api/tags`                             | Anyone          | 200 |
| GET    | `/api/notifications`                    | Logged in       | 200 |
| GET    | `/api/notifications/unread-count`       | Logged in       | 200 |
| POST   | `/api/notifications/read`               | Logged in       | 204 |

### Content routes (categories, polls, events)

The tables are in `app/schema_content.sql`. `init_db` runs `schema.sql`, then every `schema_*.sql` file in alphabetical order. `GET /api/posts` also accepts `?category=` and `?sort=latest|popular|trending`, together with the other filters and pagination. A post has `category`, `category_name` and `poll` (`null` or `{options: [{id, text, votes}], total_votes, my_vote}`); `POST /api/posts` accepts an optional `poll_options` (2 to 5 texts, creation only).

| Method | Path                                    | Who             | Success |
|--------|-----------------------------------------|-----------------|---------|
| GET    | `/api/categories`                       | Anyone          | 200 |
| POST   | `/api/posts/{id}/vote` (`{"option_id": N}`) | Logged in   | 200 |
| GET    | `/api/events?when=upcoming\|past&page=` | Anyone          | 200 |
| GET    | `/api/events/{id}`                      | Anyone          | 200 |
| POST   | `/api/events`                           | Logged in (date in the future) | 201 |
| PUT    | `/api/events/{id}`                      | Creator         | 200 |
| DELETE | `/api/events/{id}`                      | Creator         | 204 |
| POST   | `/api/events/{id}/rsvp`                 | Logged in       | 200 |
| DELETE | `/api/events/{id}/rsvp`                 | Logged in       | 200 |

### Social routes (follows and messages)

The tables are in `app/schema_social.sql`. `init_db` runs `schema.sql`, then every `schema_*.sql` file in alphabetical order. `GET /api/users/{username}` also returns `follower_count`, `following_count` and `followed_by_me`.

| Method | Path                                    | Who             | Success |
|--------|-----------------------------------------|-----------------|---------|
| POST   | `/api/users/{username}/follow`          | Logged in (400 on yourself, 404 unknown user) | 200 |
| DELETE | `/api/users/{username}/follow`          | Logged in       | 200 |
| GET    | `/api/users/{username}/followers?page=` | Anyone          | 200 |
| GET    | `/api/users/{username}/following?page=` | Anyone          | 200 |
| GET    | `/api/messages/conversations`           | Logged in       | 200 |
| GET    | `/api/messages/with/{username}?before_id=` | Logged in (latest 30 messages, marks them read) | 200 |
| POST   | `/api/messages/with/{username}`         | Logged in (body max 2000; 400 yourself, 404 unknown, 429 over 20 per minute) | 201 |
| GET    | `/api/messages/unread-count`            | Logged in       | 200 |

FastAPI also generates interactive docs at http://localhost:8000/docs.

## Try the app without Google

For local testing you can sign in as a demo user, without Google. Keep `APP_URL=http://localhost:8000` in `.env`.

**With Docker Compose**

1. In `.env`, set `DEV_LOGIN=true`.
2. Start the stack: `docker compose up -d --build`
3. Fill the database with demo users, posts, polls, follows, an event and messages (safe to run many times):
   ```bash
   docker compose exec web python -m app.seed_demo
   ```
4. Open http://localhost:8000/login.html: a box **Dev login (local only)** shows one button for each demo user (alice, bob, carol, dave).

**Alternative: uvicorn on your computer**

Set `DEV_LOGIN=true` in `.env`, run `python -m app.seed_demo`, start the app with `uvicorn app.main:app --reload --env-file .env`, and open `login.html`.

The dev login answers 404 (as if it did not exist) unless **all** of this is true: `DEV_LOGIN` is exactly `true`, `APP_URL` starts with `http://localhost` or `http://127.0.0.1`, and the request comes from this computer or a private network address (inside Docker, your browser arrives through the Docker network). The address is the real connection address; headers such as `X-Forwarded-For` are never trusted. **Keep `DEV_LOGIN=false` everywhere else**, especially on a deployed site.

## Configuration (`.env`)

Copy `.env.example` to `.env`. Never commit `.env`.

| Variable | Meaning |
|----------|---------|
| `SECRET_KEY` | Signs the session cookie. Use a long random value. |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Database account, used by the `db` container |
| `DATABASE_URL` | How the app connects to PostgreSQL (`localhost` for local runs; Docker replaces it with `db`) |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | OAuth client created in the Google Cloud console |
| `ALLOWED_EMAIL_DOMAINS` | Comma separated email domains allowed to sign in (default `etu.uae.ac.ma,gmail.com`) |
| `DEV_LOGIN` | `true` enables the local demo login (see "Try the app without Google"). Default `false`; never true in production |
| `APP_URL` | Address of the site. Used to build the OAuth callback URL, so it must match the redirect URI in Google Cloud (default `http://localhost:8000`) |
| `UPLOAD_DIR` | Folder for uploaded images (default `uploads`) |

## Google Cloud setup

1. Open https://console.cloud.google.com/ and create a project (for example `est-connect`).
2. Go to **APIs & Services → OAuth consent screen**. Choose **External**, fill in the app name and support email, and add the scopes `openid`, `email` and `profile`.
3. While the app is in **Testing** mode, only the test users you add on this screen can log in. Add your own Google account while developing. To let all students log in, publish the app (**In production**).
4. Go to **APIs & Services → Credentials → Create credentials → OAuth client ID**. Choose **Web application**.
5. Under **Authorized redirect URIs**, add exactly:

   ```
   http://localhost:8000/api/auth/google/callback
   ```

   For a deployed site, add `APP_URL` + `/api/auth/google/callback` as well (for example `https://est-connect.example.com/api/auth/google/callback`).
6. Copy the **Client ID** and **Client secret** into `.env`:

   ```bash
   GOOGLE_CLIENT_ID=...
   GOOGLE_CLIENT_SECRET=...
   ```

7. Restart the app. The **Sign in with Google** button now works.

Google's own documentation: https://developers.google.com/identity/protocols/oauth2/web-server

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

> **Google login** needs `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`. Without them the site starts, but the login button returns 503.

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

- **"Google login is not configured" (503)**: `GOOGLE_CLIENT_ID` or `GOOGLE_CLIENT_SECRET` is missing in `.env`, or the app was not restarted after changing `.env`.
- **"Error 400: redirect_uri_mismatch"**: the redirect URI in Google Cloud does not exactly match `APP_URL` + `/api/auth/google/callback`. Check `http` vs `https`, the port, and the trailing slash.
- **"Access blocked" / "app not verified" from Google**: while the OAuth consent screen is in **Testing** mode, only the test users you added can log in. Add your account as a test user, or publish the app (**In production**).
- **`login.html?error=domain`**: the Google email domain is not in `ALLOWED_EMAIL_DOMAINS`. Add it to `.env` and restart.
- **`login.html?error=google`**: the OAuth exchange failed. Read the traceback in the server log (`docker compose logs web`).
- **"port is already allocated" / address already in use (8000 or 5432)**: another program is using the port, for example a local `uvicorn` or a local PostgreSQL. Stop it (Ctrl+C in its terminal), or check what is running with `docker ps`.
- **"Cannot connect to the Docker daemon" / "error during connect"**: Docker Desktop is not running. Start it, wait until it says "running", then try again.
- **"connection refused" when running locally**: the database is not started. Run `docker compose up -d db` and check it with `docker compose ps`. Also check that `DATABASE_URL` in `.env` uses `localhost`.
- **"password authentication failed"**: the passwords in `.env` do not match the one the database was created with (see the note in "Run with Docker").
- **"Invalid or missing CSRF token"**: reload the page. After logging in or out, the session (and its token) is new.
- **See the logs of the app**: `docker compose logs web`
