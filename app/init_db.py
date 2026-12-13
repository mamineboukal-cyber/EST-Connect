from pathlib import Path

import psycopg
from dotenv import load_dotenv
import os

load_dotenv()

SCHEMA_DIR = Path(__file__).parent


# The schema files, in the order they must run:
# 1. schema.sql (the original tables);
# 2. every schema_*.sql, alphabetically (each developer has their own file).
# "sorted" on a list of Path objects sorts them by their full name.
def schema_files():
    files = [SCHEMA_DIR / "schema.sql"]
    files += sorted(SCHEMA_DIR.glob("schema_*.sql"))
    return files


# Run every schema file in one connection. All the files are idempotent,
# so running them again at each start is safe and keeps old data.
def init_db():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        for path in schema_files():
            conn.execute(path.read_text(encoding="utf-8"))
    print("Database initialised.")


if __name__ == "__main__":
    init_db()
