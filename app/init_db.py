from pathlib import Path

import psycopg
from dotenv import load_dotenv
import os

load_dotenv()

SCHEMA = Path(__file__).parent / "schema.sql"


def init_db():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute(SCHEMA.read_text(encoding="utf-8"))
    print("Database initialised.")


if __name__ == "__main__":
    init_db()