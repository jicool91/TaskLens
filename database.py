import logging
import os
import sqlite3
from datetime import datetime, timedelta

try:
    import psycopg2
    import psycopg2.extras
    import psycopg2.pool
except Exception:  # pragma: no cover
    psycopg2 = None

DB_NAME = os.getenv("DB_PATH", "bot_database.db")
DATABASE_URL = os.getenv("DATABASE_URL")
USE_POSTGRES = bool(DATABASE_URL)
PG_POOL_MIN = int(os.getenv("PG_POOL_MIN", "1"))
PG_POOL_MAX = int(os.getenv("PG_POOL_MAX", "5"))
_pg_pool = None


def _get_pg_pool():
    global _pg_pool
    if _pg_pool is None:
        _pg_pool = psycopg2.pool.SimpleConnectionPool(PG_POOL_MIN, PG_POOL_MAX, DATABASE_URL)
    return _pg_pool


def create_connection():
    if USE_POSTGRES:
        if psycopg2 is None:
            logging.error("psycopg2 is not installed but DATABASE_URL is set")
            return None
        try:
            pool = _get_pg_pool()
            return pool.getconn()
        except Exception as e:
            logging.error(f"Error connecting to Postgres: {e}")
            return None

    try:
        conn = sqlite3.connect(DB_NAME, check_same_thread=False, timeout=5)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn
    except sqlite3.Error as e:
        logging.error(f"Error connecting to database: {e}")
    return None


def close_connection(conn) -> None:
    if conn is None:
        return
    if USE_POSTGRES and _pg_pool is not None:
        try:
            _pg_pool.putconn(conn)
            return
        except Exception as e:
            logging.warning(f"Error returning connection to pool: {e}")
    try:
        conn.close()
    except Exception:
        pass


def _row_to_dict(row):
    if row is None:
        return None
    if isinstance(row, sqlite3.Row):
        return dict(row)
    return row


def setup_database():
    conn = create_connection()
    if conn is None:
        logging.error("Error! Cannot create the database connection.")
        return

    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        user_id BIGINT PRIMARY KEY,
                        username TEXT,
                        username_lower TEXT,
                        first_name TEXT,
                        status TEXT DEFAULT 'free',
                        plan_code TEXT DEFAULT 'standard',
                        referred_by BIGINT,
                        referral_bonus_granted BOOLEAN DEFAULT FALSE,
                        referrals_count INTEGER DEFAULT 0,
                        daily_requests INTEGER DEFAULT 0,
                        last_request_date DATE,
                        daily_requests_private INTEGER DEFAULT 0,
                        last_request_date_private DATE,
                        daily_requests_group INTEGER DEFAULT 0,
                        last_request_date_group DATE,
                        bonus_requests INTEGER DEFAULT 0,
                        bonus_date DATE,
                        extra_requests INTEGER DEFAULT 0,
                        subscribed_until DATE,
                        created_at TIMESTAMP DEFAULT NOW()
                    );
                    """
                )
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS username_lower TEXT;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS plan_code TEXT DEFAULT 'standard';")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS referred_by BIGINT;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS referral_bonus_granted BOOLEAN DEFAULT FALSE;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS referrals_count INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS bonus_requests INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS bonus_date DATE;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_requests_private INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS last_request_date_private DATE;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS daily_requests_group INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS last_request_date_group DATE;")
                c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS extra_requests INTEGER DEFAULT 0;")
                c.execute("UPDATE users SET username_lower = lower(username) WHERE username_lower IS NULL AND username IS NOT NULL;")
                c.execute(
                    """
                    UPDATE users
                    SET daily_requests_private = daily_requests,
                        last_request_date_private = last_request_date
                    WHERE daily_requests_private IS NULL OR last_request_date_private IS NULL;
                    """
                )

                c.execute(
                    """
                    CREATE TABLE IF NOT EXISTS daily_stats (
                        date DATE PRIMARY KEY,
                        prompt_tokens INTEGER DEFAULT 0,
                        completion_tokens INTEGER DEFAULT 0,
                        total_cost DOUBLE PRECISION DEFAULT 0.0,
                        paid_prompt_tokens INTEGER DEFAULT 0,
                        paid_completion_tokens INTEGER DEFAULT 0,
                        paid_cost DOUBLE PRECISION DEFAULT 0.0,
                        free_prompt_tokens INTEGER DEFAULT 0,
                        free_completion_tokens INTEGER DEFAULT 0,
                        total_requests INTEGER DEFAULT 0,
                        paid_requests INTEGER DEFAULT 0,
                        free_requests INTEGER DEFAULT 0,
                        provider_openrouter_requests INTEGER DEFAULT 0,
                        provider_gemini_requests INTEGER DEFAULT 0
                    );
                    """
                )
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS paid_prompt_tokens INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS paid_completion_tokens INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS paid_cost DOUBLE PRECISION DEFAULT 0.0;")
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS free_prompt_tokens INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS free_completion_tokens INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS total_requests INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS paid_requests INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS free_requests INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS provider_openrouter_requests INTEGER DEFAULT 0;")
                c.execute("ALTER TABLE daily_stats ADD COLUMN IF NOT EXISTS provider_gemini_requests INTEGER DEFAULT 0;")
                c.execute(
                    """
                    UPDATE daily_stats
                    SET paid_prompt_tokens = COALESCE(paid_prompt_tokens, prompt_tokens),
                        paid_completion_tokens = COALESCE(paid_completion_tokens, completion_tokens),
                        paid_cost = COALESCE(paid_cost, total_cost)
                    WHERE paid_prompt_tokens IS NULL OR paid_completion_tokens IS NULL OR paid_cost IS NULL;
                    """
                )
                c.execute(
                    """
                    CREATE TABLE IF NOT EXISTS group_messages (
                        message_id BIGINT,
                        chat_id BIGINT,
                        user_id BIGINT,
                        username TEXT,
                        message_text TEXT,
                        timestamp TEXT,
                        PRIMARY KEY (chat_id, message_id)
                    );
                    """
                )
                c.execute(
                    """
                    CREATE TABLE IF NOT EXISTS group_subscriptions (
                        chat_id BIGINT PRIMARY KEY,
                        status TEXT DEFAULT 'free',
                        plan_code TEXT DEFAULT 'group_standard',
                        daily_requests INTEGER DEFAULT 0,
                        last_request_date DATE,
                        subscribed_until DATE,
                        created_at TIMESTAMP DEFAULT NOW()
                    );
                    """
                )
                c.execute(
                    """
                    CREATE TABLE IF NOT EXISTS processed_payments (
                        provider TEXT,
                        payment_id TEXT,
                        created_at TIMESTAMP DEFAULT NOW(),
                        PRIMARY KEY (provider, payment_id)
                    );
                    """
                )
                c.execute(
                    """
                    CREATE TABLE IF NOT EXISTS payment_events (
                        id BIGSERIAL PRIMARY KEY,
                        provider TEXT,
                        amount DOUBLE PRECISION,
                        currency TEXT,
                        user_id BIGINT,
                        chat_id BIGINT,
                        target_type TEXT,
                        plan_code TEXT,
                        created_at TIMESTAMP DEFAULT NOW()
                    );
                    """
                )
                c.execute(
                    """
                    CREATE TABLE IF NOT EXISTS payment_statuses (
                        provider TEXT,
                        payment_id TEXT,
                        status TEXT,
                        created_at TIMESTAMP DEFAULT NOW(),
                        updated_at TIMESTAMP DEFAULT NOW(),
                        expires_at TIMESTAMP,
                        PRIMARY KEY (provider, payment_id)
                    );
                    """
                )
            conn.commit()
        else:
            c = conn.cursor()
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    username_lower TEXT,
                    first_name TEXT,
                    status TEXT DEFAULT 'free',
                    plan_code TEXT DEFAULT 'standard',
                    referred_by INTEGER,
                    referral_bonus_granted INTEGER DEFAULT 0,
                    referrals_count INTEGER DEFAULT 0,
                    daily_requests INTEGER DEFAULT 0,
                    last_request_date TEXT,
                    daily_requests_private INTEGER DEFAULT 0,
                    last_request_date_private TEXT,
                    daily_requests_group INTEGER DEFAULT 0,
                    last_request_date_group TEXT,
                    bonus_requests INTEGER DEFAULT 0,
                    bonus_date TEXT,
                    extra_requests INTEGER DEFAULT 0,
                    subscribed_until TEXT,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                );
                """
            )
            c.execute("PRAGMA table_info(users);")
            columns = {row[1] for row in c.fetchall()}
            if "username_lower" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN username_lower TEXT;")
            if "plan_code" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN plan_code TEXT DEFAULT 'standard';")
            if "referred_by" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN referred_by INTEGER;")
            if "referral_bonus_granted" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN referral_bonus_granted INTEGER DEFAULT 0;")
            if "referrals_count" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN referrals_count INTEGER DEFAULT 0;")
            if "bonus_requests" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN bonus_requests INTEGER DEFAULT 0;")
            if "bonus_date" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN bonus_date TEXT;")
            if "daily_requests_private" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN daily_requests_private INTEGER DEFAULT 0;")
            if "last_request_date_private" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN last_request_date_private TEXT;")
            if "daily_requests_group" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN daily_requests_group INTEGER DEFAULT 0;")
            if "last_request_date_group" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN last_request_date_group TEXT;")
            if "extra_requests" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN extra_requests INTEGER DEFAULT 0;")
            c.execute("UPDATE users SET username_lower = lower(username) WHERE username_lower IS NULL AND username IS NOT NULL;")
            c.execute(
                """
                UPDATE users
                SET daily_requests_private = daily_requests,
                    last_request_date_private = last_request_date
                WHERE daily_requests_private IS NULL OR last_request_date_private IS NULL;
                """
            )
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_stats (
                    date TEXT PRIMARY KEY,
                    prompt_tokens INTEGER DEFAULT 0,
                    completion_tokens INTEGER DEFAULT 0,
                    total_cost REAL DEFAULT 0.0,
                    paid_prompt_tokens INTEGER DEFAULT 0,
                    paid_completion_tokens INTEGER DEFAULT 0,
                    paid_cost REAL DEFAULT 0.0,
                    free_prompt_tokens INTEGER DEFAULT 0,
                    free_completion_tokens INTEGER DEFAULT 0,
                    total_requests INTEGER DEFAULT 0,
                    paid_requests INTEGER DEFAULT 0,
                    free_requests INTEGER DEFAULT 0,
                    provider_openrouter_requests INTEGER DEFAULT 0,
                    provider_gemini_requests INTEGER DEFAULT 0
                );
                """
            )
            c.execute("PRAGMA table_info(daily_stats);")
            stats_columns = {row[1] for row in c.fetchall()}
            if "paid_prompt_tokens" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN paid_prompt_tokens INTEGER DEFAULT 0;")
            if "paid_completion_tokens" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN paid_completion_tokens INTEGER DEFAULT 0;")
            if "paid_cost" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN paid_cost REAL DEFAULT 0.0;")
            if "free_prompt_tokens" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN free_prompt_tokens INTEGER DEFAULT 0;")
            if "free_completion_tokens" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN free_completion_tokens INTEGER DEFAULT 0;")
            if "total_requests" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN total_requests INTEGER DEFAULT 0;")
            if "paid_requests" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN paid_requests INTEGER DEFAULT 0;")
            if "free_requests" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN free_requests INTEGER DEFAULT 0;")
            if "provider_openrouter_requests" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN provider_openrouter_requests INTEGER DEFAULT 0;")
            if "provider_gemini_requests" not in stats_columns:
                c.execute("ALTER TABLE daily_stats ADD COLUMN provider_gemini_requests INTEGER DEFAULT 0;")
            c.execute(
                """
                UPDATE daily_stats
                SET paid_prompt_tokens = COALESCE(paid_prompt_tokens, prompt_tokens),
                    paid_completion_tokens = COALESCE(paid_completion_tokens, completion_tokens),
                    paid_cost = COALESCE(paid_cost, total_cost)
                WHERE paid_prompt_tokens IS NULL OR paid_completion_tokens IS NULL OR paid_cost IS NULL;
                """
            )
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS group_messages (
                    message_id INTEGER,
                    chat_id INTEGER,
                    user_id INTEGER,
                    username TEXT,
                    message_text TEXT,
                    timestamp TEXT,
                    PRIMARY KEY (chat_id, message_id)
                );
                """
            )
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS group_subscriptions (
                    chat_id INTEGER PRIMARY KEY,
                    status TEXT DEFAULT 'free',
                    plan_code TEXT DEFAULT 'group_standard',
                    daily_requests INTEGER DEFAULT 0,
                    last_request_date TEXT,
                    subscribed_until TEXT,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                );
                """
            )
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_payments (
                    provider TEXT,
                    payment_id TEXT,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    PRIMARY KEY (provider, payment_id)
                );
                """
            )
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS payment_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider TEXT,
                    amount REAL,
                    currency TEXT,
                    user_id INTEGER,
                    chat_id INTEGER,
                    target_type TEXT,
                    plan_code TEXT,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                );
                """
            )
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS payment_statuses (
                    provider TEXT,
                    payment_id TEXT,
                    status TEXT,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    updated_at TEXT DEFAULT (datetime('now', 'localtime')),
                    expires_at TEXT,
                    PRIMARY KEY (provider, payment_id)
                );
                """
            )
            conn.commit()
        logging.info("Database and tables are ready.")
    except Exception as e:
        logging.error(f"Error creating table: {e}")
    finally:
        close_connection(conn)


def update_token_usage(prompt_tokens: int, completion_tokens: int, cost: float, is_free: bool = False):
    conn = create_connection()
    if not conn:
        return
    try:
        today = datetime.now().date()
        paid_prompt = 0 if is_free else prompt_tokens
        paid_completion = 0 if is_free else completion_tokens
        paid_cost = 0.0 if is_free else cost
        free_prompt = prompt_tokens if is_free else 0
        free_completion = completion_tokens if is_free else 0
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    INSERT INTO daily_stats (
                        date,
                        prompt_tokens,
                        completion_tokens,
                        total_cost,
                        paid_prompt_tokens,
                        paid_completion_tokens,
                        paid_cost,
                        free_prompt_tokens,
                        free_completion_tokens
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (date)
                    DO UPDATE SET
                        prompt_tokens = daily_stats.prompt_tokens + EXCLUDED.prompt_tokens,
                        completion_tokens = daily_stats.completion_tokens + EXCLUDED.completion_tokens,
                        total_cost = daily_stats.total_cost + EXCLUDED.total_cost,
                        paid_prompt_tokens = daily_stats.paid_prompt_tokens + EXCLUDED.paid_prompt_tokens,
                        paid_completion_tokens = daily_stats.paid_completion_tokens + EXCLUDED.paid_completion_tokens,
                        paid_cost = daily_stats.paid_cost + EXCLUDED.paid_cost,
                        free_prompt_tokens = daily_stats.free_prompt_tokens + EXCLUDED.free_prompt_tokens,
                        free_completion_tokens = daily_stats.free_completion_tokens + EXCLUDED.free_completion_tokens;
                    """,
                    (
                        today,
                        prompt_tokens,
                        completion_tokens,
                        paid_cost,
                        paid_prompt,
                        paid_completion,
                        paid_cost,
                        free_prompt,
                        free_completion,
                    ),
                )
            conn.commit()
        else:
            c = conn.cursor()
            today_str = today.isoformat()
            c.execute("INSERT OR IGNORE INTO daily_stats (date) VALUES (?)", (today_str,))
            c.execute(
                """
                UPDATE daily_stats
                SET prompt_tokens = prompt_tokens + ?,
                    completion_tokens = completion_tokens + ?,
                    total_cost = total_cost + ?,
                    paid_prompt_tokens = paid_prompt_tokens + ?,
                    paid_completion_tokens = paid_completion_tokens + ?,
                    paid_cost = paid_cost + ?,
                    free_prompt_tokens = free_prompt_tokens + ?,
                    free_completion_tokens = free_completion_tokens + ?
                WHERE date = ?
                """,
                (
                    prompt_tokens,
                    completion_tokens,
                    paid_cost,
                    paid_prompt,
                    paid_completion,
                    paid_cost,
                    free_prompt,
                    free_completion,
                    today_str,
                ),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error updating token usage: {e}")
    finally:
        close_connection(conn)


def get_today_stats():
    conn = create_connection()
    if not conn:
        return None
    try:
        today = datetime.now().date()
        if USE_POSTGRES:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as c:
                c.execute("SELECT * FROM daily_stats WHERE date = %s", (today,))
                return c.fetchone()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM daily_stats WHERE date = ?", (today.isoformat(),))
        return c.fetchone()
    except Exception as e:
        logging.error(f"Error fetching today's stats: {e}")
    finally:
        close_connection(conn)


def get_total_users():
    conn = create_connection()
    if not conn:
        return 0
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute("SELECT COUNT(*) FROM users")
                return c.fetchone()[0]
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM users")
        return c.fetchone()[0]
    except Exception as e:
        logging.error(f"Error getting total users: {e}")
        return 0
    finally:
        close_connection(conn)


def get_active_users_today():
    conn = create_connection()
    if not conn:
        return 0
    try:
        today = datetime.now().date()
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    SELECT COUNT(*) FROM users
                    WHERE last_request_date_private = %s
                       OR last_request_date_group = %s
                       OR last_request_date = %s
                    """,
                    (today, today, today),
                )
                return c.fetchone()[0]
        c = conn.cursor()
        c.execute(
            """
            SELECT COUNT(*) FROM users
            WHERE last_request_date_private = ?
               OR last_request_date_group = ?
               OR last_request_date = ?
            """,
            (today.isoformat(), today.isoformat(), today.isoformat()),
        )
        return c.fetchone()[0]
    except Exception as e:
        logging.error(f"Error getting active users today: {e}")
        return 0
    finally:
        close_connection(conn)


def get_active_subscriptions_count():
    conn = create_connection()
    if not conn:
        return 0
    try:
        today = datetime.now().date()
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute("SELECT COUNT(*) FROM users WHERE status = 'paid' AND subscribed_until >= %s", (today,))
                return c.fetchone()[0]
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM users WHERE status = 'paid' AND subscribed_until >= ?", (today.isoformat(),))
        return c.fetchone()[0]
    except Exception as e:
        logging.error(f"Error getting active subscriptions count: {e}")
        return 0
    finally:
        close_connection(conn)


def get_new_users_today():
    conn = create_connection()
    if not conn:
        return 0
    try:
        today = datetime.now().date()
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute("SELECT COUNT(*) FROM users WHERE DATE(created_at) = %s", (today,))
                return c.fetchone()[0]
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM users WHERE DATE(created_at) = ?", (today.isoformat(),))
        return c.fetchone()[0]
    except Exception as e:
        logging.error(f"Error getting new users today: {e}")
        return 0
    finally:
        close_connection(conn)


def get_group_messages_count():
    conn = create_connection()
    if not conn:
        return 0
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute("SELECT COUNT(*) FROM group_messages")
                return c.fetchone()[0]
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM group_messages")
        return c.fetchone()[0]
    except Exception as e:
        logging.error(f"Error getting group messages count: {e}")
        return 0
    finally:
        close_connection(conn)


def is_payment_processed(provider: str, payment_id: str) -> bool:
    conn = create_connection()
    if not conn:
        return False
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    "SELECT 1 FROM processed_payments WHERE provider = %s AND payment_id = %s LIMIT 1",
                    (provider, payment_id),
                )
                return c.fetchone() is not None
        c = conn.cursor()
        c.execute(
            "SELECT 1 FROM processed_payments WHERE provider = ? AND payment_id = ? LIMIT 1",
            (provider, payment_id),
        )
        return c.fetchone() is not None
    except Exception as e:
        logging.error(f"Error checking processed payment {payment_id}: {e}")
        return False
    finally:
        close_connection(conn)


def mark_payment_processed(provider: str, payment_id: str):
    conn = create_connection()
    if not conn:
        return
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    "INSERT INTO processed_payments (provider, payment_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (provider, payment_id),
                )
            conn.commit()
        else:
            c = conn.cursor()
            c.execute(
                "INSERT OR IGNORE INTO processed_payments (provider, payment_id) VALUES (?, ?)",
                (provider, payment_id),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error recording processed payment {payment_id}: {e}")
    finally:
        close_connection(conn)


def upsert_payment_status(provider: str, payment_id: str, status: str, expires_at: datetime | None = None):
    conn = create_connection()
    if not conn:
        return
    try:
        now = datetime.now()
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    INSERT INTO payment_statuses (provider, payment_id, status, created_at, updated_at, expires_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (provider, payment_id) DO UPDATE SET
                        status = EXCLUDED.status,
                        updated_at = EXCLUDED.updated_at,
                        expires_at = EXCLUDED.expires_at
                    """,
                    (provider, payment_id, status, now, now, expires_at),
                )
            conn.commit()
        else:
            c = conn.cursor()
            now_str = now.isoformat()
            expires_str = expires_at.isoformat() if expires_at else None
            c.execute(
                """
                INSERT INTO payment_statuses (provider, payment_id, status, created_at, updated_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider, payment_id) DO UPDATE SET
                    status = excluded.status,
                    updated_at = excluded.updated_at,
                    expires_at = excluded.expires_at
                """,
                (provider, payment_id, status, now_str, now_str, expires_str),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error upserting payment status {provider}:{payment_id}: {e}")
    finally:
        close_connection(conn)


def get_payment_status(provider: str, payment_id: str) -> str | None:
    conn = create_connection()
    if not conn:
        return None
    try:
        now = datetime.now()
        if USE_POSTGRES:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as c:
                c.execute(
                    "SELECT status, expires_at FROM payment_statuses WHERE provider = %s AND payment_id = %s",
                    (provider, payment_id),
                )
                row = c.fetchone()
                if not row:
                    return None
                status = row.get("status")
                expires_at = row.get("expires_at")
                if status == "pending" and expires_at and expires_at < now:
                    upsert_payment_status(provider, payment_id, "expired", expires_at)
                    return "expired"
                return status
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute(
            "SELECT status, expires_at FROM payment_statuses WHERE provider = ? AND payment_id = ?",
            (provider, payment_id),
        )
        row = c.fetchone()
        if not row:
            return None
        status = row["status"]
        expires_at_raw = row["expires_at"]
        expires_at = datetime.fromisoformat(expires_at_raw) if expires_at_raw else None
        if status == "pending" and expires_at and expires_at < now:
            upsert_payment_status(provider, payment_id, "expired", expires_at)
            return "expired"
        return status
    except Exception as e:
        logging.error(f"Error getting payment status {provider}:{payment_id}: {e}")
        return None
    finally:
        close_connection(conn)


def add_or_update_user(user_id: int, username: str, first_name: str):
    conn = create_connection()
    if conn is None:
        return
    try:
        today = datetime.now().date()
        username_lower = username.lower() if username else None
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    INSERT INTO users (user_id, username, username_lower, first_name, last_request_date, last_request_date_private)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (user_id) DO UPDATE SET
                        username = EXCLUDED.username,
                        username_lower = EXCLUDED.username_lower,
                        first_name = EXCLUDED.first_name;
                    """,
                    (user_id, username, username_lower, first_name, today, today),
                )
            conn.commit()
        else:
            c = conn.cursor()
            today_str = today.isoformat()
            c.execute(
                "INSERT OR IGNORE INTO users (user_id, username, username_lower, first_name, last_request_date, last_request_date_private) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, username, username_lower, first_name, today_str, today_str),
            )
            c.execute(
                "UPDATE users SET username = ?, username_lower = ?, first_name = ? WHERE user_id = ?",
                (username, username_lower, first_name, user_id),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error adding/updating user {user_id}: {e}")
    finally:
        close_connection(conn)


def get_user(user_id: int):
    conn = create_connection()
    if not conn:
        return None
    try:
        if USE_POSTGRES:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as c:
                c.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
                return c.fetchone()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return c.fetchone()
    except Exception as e:
        logging.error(f"Error fetching user {user_id}: {e}")
        return None
    finally:
        close_connection(conn)


def get_user_dict(user_id: int):
    return _row_to_dict(get_user(user_id))


def find_user_by_username(username: str):
    conn = create_connection()
    if not conn:
        return None
    try:
        if username.startswith("@"):
            username = username[1:]
        username_lower = username.lower()
        if USE_POSTGRES:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as c:
                c.execute("SELECT * FROM users WHERE username_lower = %s", (username_lower,))
                return c.fetchone()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username_lower = ?", (username_lower,))
        return c.fetchone()
    except Exception as e:
        logging.error(f"Error fetching user by username {username}: {e}")
        return None
    finally:
        close_connection(conn)


def increment_request_count(user_id: int, scope: str = "private", effective_limit: int | None = None):
    conn = create_connection()
    if not conn:
        return
    try:
        today = datetime.now().date()
        scope_key = "group" if scope in {"group", "supergroup"} else "private"
        last_col = f"last_request_date_{scope_key}"
        count_col = f"daily_requests_{scope_key}"
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    f"SELECT {last_col}, {count_col}, extra_requests FROM users WHERE user_id = %s",
                    (user_id,),
                )
                row = c.fetchone()
                if row:
                    last_request_date, current_count, extra_requests = row
                    same_day = last_request_date == today
                    if not same_day:
                        if scope_key == "private":
                            c.execute(
                                f"UPDATE users SET {count_col} = 1, {last_col} = %s, daily_requests = 1, last_request_date = %s WHERE user_id = %s",
                                (today, today, user_id),
                            )
                        else:
                            c.execute(
                                f"UPDATE users SET {count_col} = 1, {last_col} = %s WHERE user_id = %s",
                                (today, user_id),
                            )
                    else:
                        if scope_key == "private":
                            c.execute(
                                f"UPDATE users SET {count_col} = {count_col} + 1, daily_requests = daily_requests + 1 WHERE user_id = %s",
                                (user_id,),
                            )
                        else:
                            c.execute(
                                f"UPDATE users SET {count_col} = {count_col} + 1 WHERE user_id = %s",
                                (user_id,),
                            )
                    if same_day and effective_limit is not None and current_count >= effective_limit and extra_requests and extra_requests > 0:
                        c.execute(
                            "UPDATE users SET extra_requests = GREATEST(extra_requests - 1, 0) WHERE user_id = %s",
                            (user_id,),
                        )
            conn.commit()
        else:
            c = conn.cursor()
            today_str = today.isoformat()
            c.execute(f"SELECT {last_col}, {count_col}, extra_requests FROM users WHERE user_id = ?", (user_id,))
            result = c.fetchone()
            if result:
                last_request_date, current_count, extra_requests = result
                same_day = last_request_date == today_str
                if not same_day:
                    if scope_key == "private":
                        c.execute(
                            f"UPDATE users SET {count_col} = 1, {last_col} = ?, daily_requests = 1, last_request_date = ? WHERE user_id = ?",
                            (today_str, today_str, user_id),
                        )
                    else:
                        c.execute(
                            f"UPDATE users SET {count_col} = 1, {last_col} = ? WHERE user_id = ?",
                            (today_str, user_id),
                        )
                else:
                    if scope_key == "private":
                        c.execute(
                            f"UPDATE users SET {count_col} = {count_col} + 1, daily_requests = daily_requests + 1 WHERE user_id = ?",
                            (user_id,),
                        )
                    else:
                        c.execute(
                            f"UPDATE users SET {count_col} = {count_col} + 1 WHERE user_id = ?",
                            (user_id,),
                        )
                if same_day and effective_limit is not None and current_count >= effective_limit and extra_requests and extra_requests > 0:
                    c.execute(
                        "UPDATE users SET extra_requests = MAX(extra_requests - 1, 0) WHERE user_id = ?",
                        (user_id,),
                    )
                conn.commit()
    except Exception as e:
        logging.error(f"Error incrementing request count for user {user_id}: {e}")
    finally:
        close_connection(conn)


def update_user_subscription(user_id: int, status: str, duration_days: int = None, plan_code: str | None = None):
    conn = create_connection()
    if conn is None:
        return
    try:
        subscribed_until = None
        if status == 'paid' and duration_days is not None:
            expiry_date = datetime.now() + timedelta(days=duration_days)
            subscribed_until = expiry_date.date()
        elif status == 'free':
            subscribed_until = None

        if USE_POSTGRES:
            with conn.cursor() as c:
                if plan_code:
                    c.execute(
                        "UPDATE users SET status = %s, subscribed_until = %s, plan_code = %s WHERE user_id = %s",
                        (status, subscribed_until, plan_code, user_id),
                    )
                else:
                    c.execute(
                        "UPDATE users SET status = %s, subscribed_until = %s WHERE user_id = %s",
                        (status, subscribed_until, user_id),
                    )
            conn.commit()
        else:
            c = conn.cursor()
            sub_val = subscribed_until.isoformat() if subscribed_until else None
            if plan_code:
                c.execute(
                    "UPDATE users SET status = ?, subscribed_until = ?, plan_code = ? WHERE user_id = ?",
                    (status, sub_val, plan_code, user_id),
                )
            else:
                c.execute(
                    "UPDATE users SET status = ?, subscribed_until = ? WHERE user_id = ?",
                    (status, sub_val, user_id),
                )
            conn.commit()
        logging.info(f"User {user_id} subscription updated to '{status}', expires: {subscribed_until}")
    except Exception as e:
        logging.error(f"Error updating subscription for user {user_id}: {e}")
    finally:
        close_connection(conn)


def add_extra_requests(user_id: int, amount: int):
    if amount <= 0:
        return
    conn = create_connection()
    if not conn:
        return
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    "UPDATE users SET extra_requests = extra_requests + %s WHERE user_id = %s",
                    (amount, user_id),
                )
            conn.commit()
        else:
            c = conn.cursor()
            c.execute(
                "UPDATE users SET extra_requests = extra_requests + ? WHERE user_id = ?",
                (amount, user_id),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error adding extra requests for user {user_id}: {e}")
    finally:
        close_connection(conn)


def decrement_extra_requests(user_id: int, amount: int = 1):
    if amount <= 0:
        return
    conn = create_connection()
    if not conn:
        return
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    "UPDATE users SET extra_requests = GREATEST(extra_requests - %s, 0) WHERE user_id = %s",
                    (amount, user_id),
                )
            conn.commit()
        else:
            c = conn.cursor()
            c.execute(
                "UPDATE users SET extra_requests = MAX(extra_requests - ?, 0) WHERE user_id = ?",
                (amount, user_id),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error decrementing extra requests for user {user_id}: {e}")
    finally:
        close_connection(conn)


def get_extra_requests(user_id: int) -> int:
    conn = create_connection()
    if not conn:
        return 0
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute("SELECT extra_requests FROM users WHERE user_id = %s", (user_id,))
                row = c.fetchone()
                return int(row[0]) if row else 0
        c = conn.cursor()
        c.execute("SELECT extra_requests FROM users WHERE user_id = ?", (user_id,))
        row = c.fetchone()
        return int(row[0]) if row else 0
    except Exception as e:
        logging.error(f"Error reading extra requests for user {user_id}: {e}")
        return 0
    finally:
        close_connection(conn)


def get_group_subscription(chat_id: int):
    conn = create_connection()
    if not conn:
        return None
    try:
        if USE_POSTGRES:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as c:
                c.execute("SELECT * FROM group_subscriptions WHERE chat_id = %s", (chat_id,))
                return c.fetchone()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute("SELECT * FROM group_subscriptions WHERE chat_id = ?", (chat_id,))
        return _row_to_dict(c.fetchone())
    except Exception as e:
        logging.error(f"Error fetching group subscription for chat {chat_id}: {e}")
        return None
    finally:
        close_connection(conn)


def set_referrer(user_id: int, referrer_id: int):
    if not user_id or not referrer_id or user_id == referrer_id:
        return False
    conn = create_connection()
    if not conn:
        return False
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    UPDATE users
                    SET referred_by = %s
                    WHERE user_id = %s AND (referred_by IS NULL OR referred_by = 0)
                    """,
                    (referrer_id, user_id),
                )
                updated = c.rowcount > 0
            conn.commit()
            return updated
        c = conn.cursor()
        c.execute(
            """
            UPDATE users
            SET referred_by = ?
            WHERE user_id = ? AND (referred_by IS NULL OR referred_by = 0)
            """,
            (referrer_id, user_id),
        )
        conn.commit()
        return c.rowcount > 0
    except Exception as e:
        logging.error(f"Error setting referrer for user {user_id}: {e}")
        return False
    finally:
        close_connection(conn)


def get_referrer_info(user_id: int):
    conn = create_connection()
    if not conn:
        return None
    try:
        if USE_POSTGRES:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as c:
                c.execute(
                    "SELECT referred_by, referral_bonus_granted FROM users WHERE user_id = %s",
                    (user_id,),
                )
                return c.fetchone()
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute(
            "SELECT referred_by, referral_bonus_granted FROM users WHERE user_id = ?",
            (user_id,),
        )
        return _row_to_dict(c.fetchone())
    except Exception as e:
        logging.error(f"Error getting referrer info for user {user_id}: {e}")
        return None
    finally:
        close_connection(conn)


def mark_referral_bonus_granted(user_id: int):
    conn = create_connection()
    if not conn:
        return
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    "UPDATE users SET referral_bonus_granted = TRUE WHERE user_id = %s",
                    (user_id,),
                )
            conn.commit()
        else:
            c = conn.cursor()
            c.execute(
                "UPDATE users SET referral_bonus_granted = 1 WHERE user_id = ?",
                (user_id,),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error marking referral bonus granted for user {user_id}: {e}")
    finally:
        close_connection(conn)


def increment_referrals_count(user_id: int):
    conn = create_connection()
    if not conn:
        return
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    "UPDATE users SET referrals_count = referrals_count + 1 WHERE user_id = %s",
                    (user_id,),
                )
            conn.commit()
        else:
            c = conn.cursor()
            c.execute(
                "UPDATE users SET referrals_count = referrals_count + 1 WHERE user_id = ?",
                (user_id,),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error incrementing referrals count for user {user_id}: {e}")
    finally:
        close_connection(conn)


def record_payment_event(
    provider: str,
    amount: float,
    currency: str,
    user_id: int | None = None,
    chat_id: int | None = None,
    target_type: str | None = None,
    plan_code: str | None = None,
):
    conn = create_connection()
    if not conn:
        return
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    INSERT INTO payment_events (provider, amount, currency, user_id, chat_id, target_type, plan_code)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (provider, amount, currency, user_id, chat_id, target_type, plan_code),
                )
            conn.commit()
        else:
            c = conn.cursor()
            c.execute(
                """
                INSERT INTO payment_events (provider, amount, currency, user_id, chat_id, target_type, plan_code)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (provider, amount, currency, user_id, chat_id, target_type, plan_code),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error recording payment event: {e}")
    finally:
        close_connection(conn)


def get_revenue_today():
    conn = create_connection()
    if not conn:
        return {}
    try:
        today = datetime.now().date()
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    SELECT currency, COALESCE(SUM(amount), 0)
                    FROM payment_events
                    WHERE DATE(created_at) = %s
                    GROUP BY currency
                    """,
                    (today,),
                )
                return {row[0]: float(row[1] or 0) for row in c.fetchall()}
        c = conn.cursor()
        c.execute(
            """
            SELECT currency, COALESCE(SUM(amount), 0)
            FROM payment_events
            WHERE DATE(created_at) = ?
            GROUP BY currency
            """,
            (today.isoformat(),),
        )
        return {row[0]: float(row[1] or 0) for row in c.fetchall()}
    except Exception as e:
        logging.error(f"Error getting revenue today: {e}")
        return {}
    finally:
        close_connection(conn)


def get_paying_users_today() -> int:
    conn = create_connection()
    if not conn:
        return 0
    try:
        today = datetime.now().date()
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    SELECT COUNT(DISTINCT user_id)
                    FROM payment_events
                    WHERE DATE(created_at) = %s AND user_id IS NOT NULL
                    """,
                    (today,),
                )
                row = c.fetchone()
                return int(row[0] or 0) if row else 0
        c = conn.cursor()
        c.execute(
            """
            SELECT COUNT(DISTINCT user_id)
            FROM payment_events
            WHERE DATE(created_at) = ? AND user_id IS NOT NULL
            """,
            (today.isoformat(),),
        )
        row = c.fetchone()
        return int(row[0] or 0) if row else 0
    except Exception as e:
        logging.error(f"Error getting paying users today: {e}")
        return 0
    finally:
        close_connection(conn)


def update_group_subscription(chat_id: int, status: str, duration_days: int | None = None, plan_code: str | None = None):
    conn = create_connection()
    if not conn:
        return
    try:
        subscribed_until = None
        if status == "paid" and duration_days is not None:
            expiry_date = datetime.now() + timedelta(days=duration_days)
            subscribed_until = expiry_date.date()
        elif status == "free":
            subscribed_until = None

        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    INSERT INTO group_subscriptions (chat_id, status, plan_code, subscribed_until)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (chat_id) DO UPDATE SET
                        status = EXCLUDED.status,
                        plan_code = EXCLUDED.plan_code,
                        subscribed_until = EXCLUDED.subscribed_until
                    """,
                    (chat_id, status, plan_code or "group_standard", subscribed_until),
                )
            conn.commit()
        else:
            c = conn.cursor()
            sub_val = subscribed_until.isoformat() if subscribed_until else None
            c.execute(
                """
                INSERT INTO group_subscriptions (chat_id, status, plan_code, subscribed_until)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(chat_id) DO UPDATE SET
                    status = excluded.status,
                    plan_code = excluded.plan_code,
                    subscribed_until = excluded.subscribed_until
                """,
                (chat_id, status, plan_code or "group_standard", sub_val),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error updating group subscription for chat {chat_id}: {e}")
    finally:
        close_connection(conn)


def get_group_requests_today(chat_id: int) -> int:
    conn = create_connection()
    if not conn:
        return 0
    try:
        today = datetime.now().date()
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    "SELECT last_request_date, daily_requests FROM group_subscriptions WHERE chat_id = %s",
                    (chat_id,),
                )
                row = c.fetchone()
                if not row:
                    return 0
                last_request_date, daily_requests = row
                return int(daily_requests or 0) if last_request_date == today else 0
        c = conn.cursor()
        today_str = today.isoformat()
        c.execute(
            "SELECT last_request_date, daily_requests FROM group_subscriptions WHERE chat_id = ?",
            (chat_id,),
        )
        row = c.fetchone()
        if not row:
            return 0
        last_request_date, daily_requests = row
        return int(daily_requests or 0) if last_request_date == today_str else 0
    except Exception as e:
        logging.error(f"Error getting group requests today for chat {chat_id}: {e}")
        return 0
    finally:
        close_connection(conn)


def increment_group_request_count(chat_id: int):
    conn = create_connection()
    if not conn:
        return
    try:
        today = datetime.now().date()
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    "SELECT last_request_date, daily_requests FROM group_subscriptions WHERE chat_id = %s",
                    (chat_id,),
                )
                row = c.fetchone()
                if not row:
                    return
                last_request_date, daily_requests = row
                if last_request_date != today:
                    c.execute(
                        "UPDATE group_subscriptions SET daily_requests = 1, last_request_date = %s WHERE chat_id = %s",
                        (today, chat_id),
                    )
                else:
                    c.execute(
                        "UPDATE group_subscriptions SET daily_requests = daily_requests + 1 WHERE chat_id = %s",
                        (chat_id,),
                    )
            conn.commit()
        else:
            c = conn.cursor()
            today_str = today.isoformat()
            c.execute(
                "SELECT last_request_date, daily_requests FROM group_subscriptions WHERE chat_id = ?",
                (chat_id,),
            )
            row = c.fetchone()
            if not row:
                return
            last_request_date, daily_requests = row
            if last_request_date != today_str:
                c.execute(
                    "UPDATE group_subscriptions SET daily_requests = 1, last_request_date = ? WHERE chat_id = ?",
                    (today_str, chat_id),
                )
            else:
                c.execute(
                    "UPDATE group_subscriptions SET daily_requests = daily_requests + 1 WHERE chat_id = ?",
                    (chat_id,),
                )
            conn.commit()
    except Exception as e:
        logging.error(f"Error incrementing group requests for chat {chat_id}: {e}")
    finally:
        close_connection(conn)


def update_request_stats(is_free: bool, provider: str | None = None):
    conn = create_connection()
    if not conn:
        return
    try:
        today = datetime.now().date()
        paid_request = 0 if is_free else 1
        free_request = 1 if is_free else 0
        provider_openrouter = 1 if provider == "openrouter" else 0
        provider_gemini = 1 if provider == "gemini" else 0
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    INSERT INTO daily_stats (
                        date,
                        total_requests,
                        paid_requests,
                        free_requests,
                        provider_openrouter_requests,
                        provider_gemini_requests
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (date)
                    DO UPDATE SET
                        total_requests = daily_stats.total_requests + EXCLUDED.total_requests,
                        paid_requests = daily_stats.paid_requests + EXCLUDED.paid_requests,
                        free_requests = daily_stats.free_requests + EXCLUDED.free_requests,
                        provider_openrouter_requests = daily_stats.provider_openrouter_requests + EXCLUDED.provider_openrouter_requests,
                        provider_gemini_requests = daily_stats.provider_gemini_requests + EXCLUDED.provider_gemini_requests;
                    """,
                    (
                        today,
                        1,
                        paid_request,
                        free_request,
                        provider_openrouter,
                        provider_gemini,
                    ),
                )
            conn.commit()
        else:
            c = conn.cursor()
            today_str = today.isoformat()
            c.execute("INSERT OR IGNORE INTO daily_stats (date) VALUES (?)", (today_str,))
            c.execute(
                """
                UPDATE daily_stats
                SET total_requests = total_requests + 1,
                    paid_requests = paid_requests + ?,
                    free_requests = free_requests + ?,
                    provider_openrouter_requests = provider_openrouter_requests + ?,
                    provider_gemini_requests = provider_gemini_requests + ?
                WHERE date = ?
                """,
                (
                    paid_request,
                    free_request,
                    provider_openrouter,
                    provider_gemini,
                    today_str,
                ),
            )
            conn.commit()
    except Exception as e:
        logging.error(f"Error updating request stats: {e}")
    finally:
        close_connection(conn)


def apply_daily_bonus(user_id: int, bonus_requests: int) -> bool:
    conn = create_connection()
    if not conn:
        return False
    try:
        today = datetime.now().date()
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute("SELECT bonus_date FROM users WHERE user_id = %s", (user_id,))
                row = c.fetchone()
                if row and row[0] == today:
                    return False
                c.execute(
                    "UPDATE users SET bonus_requests = %s, bonus_date = %s WHERE user_id = %s",
                    (bonus_requests, today, user_id),
                )
            conn.commit()
            return True
        else:
            c = conn.cursor()
            today_str = today.isoformat()
            c.execute("SELECT bonus_date FROM users WHERE user_id = ?", (user_id,))
            row = c.fetchone()
            if row and row[0] == today_str:
                return False
            c.execute(
                "UPDATE users SET bonus_requests = ?, bonus_date = ? WHERE user_id = ?",
                (bonus_requests, today_str, user_id),
            )
            conn.commit()
            return True
    except Exception as e:
        logging.error(f"Error applying daily bonus for user {user_id}: {e}")
        return False
    finally:
        close_connection(conn)


def log_group_message(message_id: int, chat_id: int, user_id: int, username: str, message_text: str, timestamp: str):
    conn = create_connection()
    if not conn:
        return
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute(
                    """
                    INSERT INTO group_messages (message_id, chat_id, user_id, username, message_text, timestamp)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (chat_id, message_id) DO NOTHING
                    """,
                    (message_id, chat_id, user_id, username, message_text, timestamp),
                )
            conn.commit()
        else:
            c = conn.cursor()
            c.execute(
                """
                INSERT OR IGNORE INTO group_messages (message_id, chat_id, user_id, username, message_text, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (message_id, chat_id, user_id, username, message_text, timestamp),
            )
            conn.commit()
    except Exception as e:
        logging.debug(f"Error logging group message: {e}")
    finally:
        close_connection(conn)


def get_contextual_messages(chat_id: int, message_id: int, limit: int = 5):
    conn = create_connection()
    if not conn:
        return []
    try:
        if USE_POSTGRES:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as c:
                c.execute(
                    """
                    SELECT * FROM group_messages
                    WHERE chat_id = %s AND message_id <= %s
                    ORDER BY message_id DESC
                    LIMIT %s
                    """,
                    (chat_id, message_id, limit),
                )
                messages = c.fetchall()
                messages.reverse()
                return messages
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute(
            """
            SELECT * FROM group_messages
            WHERE chat_id = ? AND message_id <= ?
            ORDER BY message_id DESC
            LIMIT ?
            """,
            (chat_id, message_id, limit),
        )
        messages = c.fetchall()
        messages.reverse()
        return messages
    except Exception as e:
        logging.error(f"Error fetching contextual messages: {e}")
        return []
    finally:
        close_connection(conn)


def get_message_by_id(chat_id: int, message_id: int):
    conn = create_connection()
    if not conn:
        return None
    try:
        if USE_POSTGRES:
            with conn.cursor() as c:
                c.execute("SELECT message_text FROM group_messages WHERE chat_id = %s AND message_id = %s", (chat_id, message_id))
                row = c.fetchone()
                return row[0] if row else None
        c = conn.cursor()
        c.execute("SELECT message_text FROM group_messages WHERE chat_id = ? AND message_id = ?", (chat_id, message_id))
        row = c.fetchone()
        return row[0] if row else None
    except Exception as e:
        logging.error(f"Error fetching message {message_id}: {e}")
        return None
    finally:
        close_connection(conn)
