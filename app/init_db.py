from pathlib import Path

import psycopg
from dotenv import load_dotenv
import os

load_dotenv()

APP_DIR = Path(__file__).parent


# schema.sql first (the base tables), then every schema_*.sql file in
# alphabetical order (for example schema_social.sql).
def schema_files():
    files = [APP_DIR / "schema.sql"]
    files.extend(sorted(APP_DIR.glob("schema_*.sql")))
    return files


def init_db():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        for schema in schema_files():
            conn.execute(schema.read_text(encoding="utf-8"))
    print("Database initialised.")


if __name__ == "__main__":
    init_db()
