import sqlite3
import json
from datetime import datetime # For handling date objects if necessary, though not directly for JSON conversion

DB_NAME = 'bot_database.db'

def get_table_data(table_name):
    conn = None
    data = []
    try:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row # Allows access by column name
        cursor = conn.cursor()
        cursor.execute(f"SELECT * FROM {table_name}")
        rows = cursor.fetchall()
        for row in rows:
            data.append(dict(row))
    except sqlite3.Error as e:
        print(f"Error reading table {table_name}: {e}")
    finally:
        if conn:
            conn.close()
    return data

db_data = {
    "users": get_table_data("users"),
    "daily_stats": get_table_data("daily_stats"),
    "group_messages": get_table_data("group_messages") # Add the new table
}

print(json.dumps(db_data, indent=4, ensure_ascii=False))