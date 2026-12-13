# Small official Python image (Debian "slim": fewer extra packages).
FROM python:3.12-slim

# All the next commands run inside /code in the container.
WORKDIR /code

# Copy requirements.txt alone first and install it.
# Docker caches this step, so packages are not reinstalled
# every time we only change our own code.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy our application code (Python files, SQL and static pages).
COPY app ./app

# The app listens on port 8000.
EXPOSE 8000

# On start: create the tables if needed (safe to run many times),
# then start the web server. 0.0.0.0 makes it reachable from outside
# the container. No --reload: that is only for development.
CMD ["sh", "-c", "python -m app.init_db && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
