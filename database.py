import sqlite3
import logging
import os
from datetime import datetime, timedelta

DB_NAME = os.getenv("DB_PATH", "bot_database.db")

def create_connection():
    """Create a database connection to the SQLite database."""
    try:
        conn = sqlite3.connect(DB_NAME, check_same_thread=False, timeout=5)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn
    except sqlite3.Error as e:
        logging.error(f"Error connecting to database: {e}")
    return None

def setup_database():
    """Create the users table if it doesn't exist."""
    conn = create_connection()
    if conn is not None:
        try:
            c = conn.cursor()
            c.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    username_lower TEXT,
                    first_name TEXT,
                    status TEXT DEFAULT 'free',
                    daily_requests INTEGER DEFAULT 0,
                    last_request_date TEXT,
                    bonus_requests INTEGER DEFAULT 0,
                    bonus_date TEXT,
                    subscribed_until TEXT,
                    created_at TEXT DEFAULT (datetime('now', 'localtime'))
                );
            """)
            # Backfill missing column for existing databases
            c.execute("PRAGMA table_info(users);")
            columns = {row[1] for row in c.fetchall()}
            if "username_lower" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN username_lower TEXT;")
            if "bonus_requests" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN bonus_requests INTEGER DEFAULT 0;")
            if "bonus_date" not in columns:
                c.execute("ALTER TABLE users ADD COLUMN bonus_date TEXT;")
            c.execute("UPDATE users SET username_lower = lower(username) WHERE username_lower IS NULL AND username IS NOT NULL;")
            c.execute("""
                CREATE TABLE IF NOT EXISTS daily_stats (
                    date TEXT PRIMARY KEY,
                    prompt_tokens INTEGER DEFAULT 0,
                    completion_tokens INTEGER DEFAULT 0,
                    total_cost REAL DEFAULT 0.0
                );
            """)
            c.execute("""
                CREATE TABLE IF NOT EXISTS group_messages (
                    message_id INTEGER,
                    chat_id INTEGER,
                    user_id INTEGER,
                    username TEXT,
                    message_text TEXT,
                    timestamp TEXT,
                    PRIMARY KEY (chat_id, message_id)
                );
            """)
            c.execute("""
                CREATE TABLE IF NOT EXISTS processed_payments (
                    provider TEXT,
                    payment_id TEXT,
                    created_at TEXT DEFAULT (datetime('now', 'localtime')),
                    PRIMARY KEY (provider, payment_id)
                );
            """)
            conn.commit()
            logging.info("Database and tables are ready.")
        except sqlite3.Error as e:
            logging.error(f"Error creating table: {e}")
    else:
        logging.error("Error! Cannot create the database connection.")

def update_token_usage(prompt_tokens: int, completion_tokens: int, cost: float):
    """Adds the token usage and cost to the daily stats."""
    conn = create_connection()
    if conn:
        try:
            c = conn.cursor()
            today = datetime.now().date().isoformat()
            
            # Ensure a row for today exists
            c.execute("INSERT OR IGNORE INTO daily_stats (date) VALUES (?)", (today,))
            
            # Increment the values
            c.execute("""
                UPDATE daily_stats 
                SET prompt_tokens = prompt_tokens + ?, 
                    completion_tokens = completion_tokens + ?,
                    total_cost = total_cost + ?
                WHERE date = ?
            """, (prompt_tokens, completion_tokens, cost, today))
            
            conn.commit()
        except sqlite3.Error as e:
            logging.error(f"Error updating token usage: {e}")
        finally:
            conn.close()

def get_today_stats():
    """Fetches today's statistics from the daily_stats table."""
    conn = create_connection()
    stats = None
    if conn:
        try:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            today = datetime.now().date().isoformat()
            c.execute("SELECT * FROM daily_stats WHERE date = ?", (today,))
            stats = c.fetchone()
        except sqlite3.Error as e:
            logging.error(f"Error fetching today's stats: {e}")
        finally:
            conn.close()
    return stats

def get_total_users():
    """Returns the total count of users."""
    conn = create_connection()
    count = 0
    if conn:
        try:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM users")
            count = c.fetchone()[0]
        except sqlite3.Error as e:
            logging.error(f"Error getting total users: {e}")
        finally:
            conn.close()
    return count

def get_active_users_today():
    """Returns the count of users who made at least one request today."""
    conn = create_connection()
    count = 0
    if conn:
        try:
            c = conn.cursor()
            today = datetime.now().date().isoformat()
            c.execute("SELECT COUNT(*) FROM users WHERE last_request_date = ?", (today,))
            count = c.fetchone()[0]
        except sqlite3.Error as e:
            logging.error(f"Error getting active users today: {e}")
        finally:
            conn.close()
    return count

def get_active_subscriptions_count():
    """Returns the count of users with active (paid) subscriptions."""
    conn = create_connection()
    count = 0
    if conn:
        try:
            c = conn.cursor()
            today = datetime.now().date().isoformat()
            c.execute("SELECT COUNT(*) FROM users WHERE status = 'paid' AND subscribed_until >= ?", (today,))
            count = c.fetchone()[0]
        except sqlite3.Error as e:
            logging.error(f"Error getting active subscriptions count: {e}")
        finally:
            conn.close()
    return count

def get_new_users_today():
    """Returns the count of users whose created_at date is today."""
    conn = create_connection()
    count = 0
    if conn:
        try:
            c = conn.cursor()
            today = datetime.now().date().isoformat()
            c.execute("SELECT COUNT(*) FROM users WHERE DATE(created_at) = ?", (today,))
            count = c.fetchone()[0]
        except sqlite3.Error as e:
            logging.error(f"Error getting new users today: {e}")
        finally:
            conn.close()
    return count

def get_group_messages_count():
    """Returns the total count of logged group messages."""
    conn = create_connection()
    count = 0
    if conn:
        try:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM group_messages")
            count = c.fetchone()[0]
        except sqlite3.Error as e:
            logging.error(f"Error getting group messages count: {e}")
        finally:
            conn.close()
    return count

def is_payment_processed(provider: str, payment_id: str) -> bool:
    """Checks whether a payment has already been processed."""
    conn = create_connection()
    exists = False
    if conn:
        try:
            c = conn.cursor()
            c.execute(
                "SELECT 1 FROM processed_payments WHERE provider = ? AND payment_id = ? LIMIT 1",
                (provider, payment_id),
            )
            exists = c.fetchone() is not None
        except sqlite3.Error as e:
            logging.error(f"Error checking processed payment {payment_id}: {e}")
        finally:
            conn.close()
    return exists

def mark_payment_processed(provider: str, payment_id: str):
    """Marks a payment as processed to avoid duplicate handling."""
    conn = create_connection()
    if conn:
        try:
            c = conn.cursor()
            c.execute(
                "INSERT OR IGNORE INTO processed_payments (provider, payment_id) VALUES (?, ?)",
                (provider, payment_id),
            )
            conn.commit()
        except sqlite3.Error as e:
            logging.error(f"Error recording processed payment {payment_id}: {e}")
        finally:
            conn.close()

def add_or_update_user(user_id: int, username: str, first_name: str):
    """Add a new user or update their username/first_name if they exist."""
    conn = create_connection()
    if conn is not None:
        try:
            c = conn.cursor()
            today = datetime.now().date().isoformat()
            username_lower = username.lower() if username else None
            
            # Try to insert a new user. If user_id already exists, do nothing.
            c.execute(
                "INSERT OR IGNORE INTO users (user_id, username, username_lower, first_name, last_request_date) VALUES (?, ?, ?, ?, ?)",
                (user_id, username, username_lower, first_name, today)
            )

            # In case the user's name or username changed, update them.
            c.execute(
                "UPDATE users SET username = ?, username_lower = ?, first_name = ? WHERE user_id = ?",
                (username, username_lower, first_name, user_id)
            )
            
            conn.commit()
        except sqlite3.Error as e:
            logging.error(f"Error adding/updating user {user_id}: {e}")
        finally:
            conn.close()

def get_user(user_id: int):
    """Fetches a single user's data from the database."""
    conn = create_connection()
    user_data = None
    if conn:
        try:
            conn.row_factory = sqlite3.Row  # This allows accessing columns by name
            c = conn.cursor()
            c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            user_data = c.fetchone()
        except sqlite3.Error as e:
            logging.error(f"Error fetching user {user_id}: {e}")
        finally:
            conn.close()
    return user_data


def get_user_dict(user_id: int):
    """Fetches a single user's data as a dict."""
    row = get_user(user_id)
    if row is None:
        return None
    return dict(row)

def find_user_by_username(username: str):
    """Finds a user by their username (case-insensitive)."""
    conn = create_connection()
    user_data = None
    if conn:
        try:
            # Clean username if it starts with @
            if username.startswith('@'):
                username = username[1:]
            username_lower = username.lower()
            
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            c.execute("SELECT * FROM users WHERE username_lower = ?", (username_lower,))
            user_data = c.fetchone()
        except sqlite3.Error as e:
            logging.error(f"Error fetching user by username {username}: {e}")
        finally:
            conn.close()
    return user_data


def increment_request_count(user_id: int):
    """Increments a user's daily request count, or resets it if it's a new day."""
    conn = create_connection()
    if conn:
        try:
            c = conn.cursor()
            today = datetime.now().date().isoformat()
            
            # First, check the last request date and current count
            c.execute("SELECT last_request_date, daily_requests FROM users WHERE user_id = ?", (user_id,))
            result = c.fetchone()
            
            if result:
                last_request_date, _ = result
                if last_request_date != today:
                    # It's a new day, reset the counter to 1
                    c.execute("UPDATE users SET daily_requests = 1, last_request_date = ? WHERE user_id = ?", (today, user_id))
                else:
                    # It's the same day, just increment the counter
                    c.execute("UPDATE users SET daily_requests = daily_requests + 1 WHERE user_id = ?", (user_id,))
                conn.commit()
        except sqlite3.Error as e:
            logging.error(f"Error incrementing request count for user {user_id}: {e}")
        finally:
            conn.close()

def apply_daily_bonus(user_id: int, bonus_requests: int) -> bool:
    """Applies a one-time daily bonus request count. Returns True if applied."""
    conn = create_connection()
    if conn:
        try:
            c = conn.cursor()
            today = datetime.now().date().isoformat()
            c.execute("SELECT bonus_date FROM users WHERE user_id = ?", (user_id,))
            row = c.fetchone()
            if row and row[0] == today:
                return False
            c.execute(
                "UPDATE users SET bonus_requests = ?, bonus_date = ? WHERE user_id = ?",
                (bonus_requests, today, user_id),
            )
            conn.commit()
            return True
        except sqlite3.Error as e:
            logging.error(f"Error applying daily bonus for user {user_id}: {e}")
        finally:
            conn.close()
    return False
def update_user_subscription(user_id: int, status: str, duration_days: int = None):
    """
    Updates a user's subscription status and optionally sets the subscription expiry date.
    
    Args:
        user_id (int): The ID of the user.
        status (str): The new status ('free', 'paid').
        duration_days (int, optional): Number of days for the subscription if status is 'paid'.
                                      If None, the subscribed_until date will be set to NULL for 'free' or remain unchanged for 'paid'.
    """
    conn = create_connection()
    if conn is not None:
        try:
            c = conn.cursor()
            subscribed_until = None
            if status == 'paid' and duration_days is not None:
                expiry_date = datetime.now() + timedelta(days=duration_days)
                subscribed_until = expiry_date.date().isoformat()
            
            # If setting to 'free', clear subscribed_until
            elif status == 'free':
                subscribed_until = None

            c.execute("UPDATE users SET status = ?, subscribed_until = ? WHERE user_id = ?",
                      (status, subscribed_until, user_id))
            conn.commit()
            logging.info(f"User {user_id} subscription updated to '{status}', expires: {subscribed_until}")
        except sqlite3.Error as e:
            logging.error(f"Error updating subscription for user {user_id}: {e}")
        finally:
            conn.close()

def log_group_message(message_id: int, chat_id: int, user_id: int, username: str, message_text: str, timestamp: str):
    """Logs a message from a group chat into the database."""
    conn = create_connection()
    if conn:
        try:
            c = conn.cursor()
            c.execute("""
                INSERT OR IGNORE INTO group_messages (message_id, chat_id, user_id, username, message_text, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (message_id, chat_id, user_id, username, message_text, timestamp))
            conn.commit()
        except sqlite3.Error as e:
            logging.debug(f"Error logging group message: {e}")
        finally:
            conn.close()

def get_contextual_messages(chat_id: int, message_id: int, limit: int = 5):
    """
    Retrieves the last N messages from a group chat before a specific message.
    """
    conn = create_connection()
    messages = []
    if conn:
        try:
            conn.row_factory = sqlite3.Row
            c = conn.cursor()
            # Select the last N messages (including the target message)
            c.execute("""
                SELECT * FROM group_messages 
                WHERE chat_id = ? AND message_id <= ? 
                ORDER BY message_id DESC 
                LIMIT ?
            """, (chat_id, message_id, limit))
            messages = c.fetchall()
            # The messages are fetched in descending order, so we reverse them
            # to get the correct chronological order for the AI prompt.
            messages.reverse()
        except sqlite3.Error as e:
            logging.error(f"Error fetching contextual messages: {e}")
        finally:
            conn.close()
    return messages


def get_message_by_id(chat_id: int, message_id: int):
    """Fetches a single message's text from the database by its ID."""
    conn = create_connection()
    message_text = None
    if conn:
        try:
            c = conn.cursor()
            c.execute("SELECT message_text FROM group_messages WHERE chat_id = ? AND message_id = ?", (chat_id, message_id))
            row = c.fetchone()
            if row:
                message_text = row[0]
        except sqlite3.Error as e:
            logging.error(f"Error fetching message {message_id}: {e}")
        finally:
            conn.close()
    return message_text
