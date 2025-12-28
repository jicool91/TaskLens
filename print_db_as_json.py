import json
import os
import sqlite3

try:
    import psycopg2
    import psycopg2.extras
except Exception:  # pragma: no cover
    psycopg2 = None

DB_NAME = os.getenv("DB_PATH", "bot_database.db")
DATABASE_URL = os.getenv("DATABASE_URL")
USE_POSTGRES = bool(DATABASE_URL)


def get_table_data(table_name):
    if USE_POSTGRES:
        if psycopg2 is None:
            raise RuntimeError("psycopg2 is not installed")
        conn = psycopg2.connect(DATABASE_URL)
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute(f"SELECT * FROM {table_name}")
                return cursor.fetchall()
        finally:
            conn.close()

    conn = sqlite3.connect(DB_NAME)
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(f"SELECT * FROM {table_name}")
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


db_data = {
    "users": get_table_data("users"),
    "daily_stats": get_table_data("daily_stats"),
    "group_messages": get_table_data("group_messages"),
}

print(json.dumps(db_data, indent=4, ensure_ascii=False, default=str))
