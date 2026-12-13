import os

import psycopg
from psycopg.rows import dict_row


def get_db():
    conn = psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()