import os
import sqlite3
import logging

import database

try:
    import psycopg2
except Exception:  # pragma: no cover
    psycopg2 = None


logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

DB_PATH = os.getenv("DB_PATH", "bot_database.db")
DATABASE_URL = os.getenv("DATABASE_URL")


def fetch_all(conn, query):
    cur = conn.cursor()
    cur.execute(query)
    return cur.fetchall()


def _sqlite_columns(conn, table: str) -> set[str]:
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table});")
    return {row[1] for row in cur.fetchall()}


def main():
    if not DATABASE_URL:
        raise SystemExit("DATABASE_URL is not set")
    if psycopg2 is None:
        raise SystemExit("psycopg2 is not installed")

    logging.info("Preparing Postgres schema...")
    database.setup_database()

    logging.info("Reading from SQLite: %s", DB_PATH)
    sqlite_conn = sqlite3.connect(DB_PATH)

    pg_conn = psycopg2.connect(DATABASE_URL)
    pg_conn.autocommit = False

    try:
        with pg_conn.cursor() as pg:
            # users
            user_cols = [
                "user_id",
                "username",
                "username_lower",
                "first_name",
                "status",
                "daily_requests",
                "last_request_date",
                "daily_requests_private",
                "last_request_date_private",
                "daily_requests_group",
                "last_request_date_group",
                "bonus_requests",
                "bonus_date",
                "subscribed_until",
                "created_at",
            ]
            available = _sqlite_columns(sqlite_conn, "users")
            select_cols = [c for c in user_cols if c in available]
            users = fetch_all(sqlite_conn, f"SELECT {', '.join(select_cols)} FROM users")
            if users:
                pg.executemany(
                    """
                    INSERT INTO users ({columns})
                    VALUES ({placeholders})
                    ON CONFLICT (user_id) DO NOTHING
                    """.format(
                        columns=", ".join(select_cols),
                        placeholders=", ".join(["%s"] * len(select_cols)),
                    ),
                    users,
                )

            # daily_stats
            stats_cols = [
                "date",
                "prompt_tokens",
                "completion_tokens",
                "total_cost",
                "paid_prompt_tokens",
                "paid_completion_tokens",
                "paid_cost",
                "free_prompt_tokens",
                "free_completion_tokens",
            ]
            stats_available = _sqlite_columns(sqlite_conn, "daily_stats")
            stats_select = [c for c in stats_cols if c in stats_available]
            daily = fetch_all(sqlite_conn, f\"SELECT {', '.join(stats_select)} FROM daily_stats\")
            if daily:
                pg.executemany(
                    """
                    INSERT INTO daily_stats ({columns})
                    VALUES ({placeholders})
                    ON CONFLICT (date) DO NOTHING
                    """.format(
                        columns=", ".join(stats_select),
                        placeholders=", ".join([\"%s\"] * len(stats_select)),
                    ),
                    daily,
                )

            # group_messages
            group_msgs = fetch_all(sqlite_conn, "SELECT message_id, chat_id, user_id, username, message_text, timestamp FROM group_messages")
            if group_msgs:
                pg.executemany(
                    """
                    INSERT INTO group_messages (message_id, chat_id, user_id, username, message_text, timestamp)
                    VALUES (%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (chat_id, message_id) DO NOTHING
                    """,
                    group_msgs,
                )

            # processed_payments
            payments = fetch_all(sqlite_conn, "SELECT provider, payment_id, created_at FROM processed_payments")
            if payments:
                pg.executemany(
                    """
                    INSERT INTO processed_payments (provider, payment_id, created_at)
                    VALUES (%s,%s,%s)
                    ON CONFLICT (provider, payment_id) DO NOTHING
                    """,
                    payments,
                )

        pg_conn.commit()
        logging.info("Migration complete.")
    except Exception as e:
        pg_conn.rollback()
        logging.error("Migration failed: %s", e)
        raise
    finally:
        sqlite_conn.close()
        pg_conn.close()


if __name__ == "__main__":
    main()
