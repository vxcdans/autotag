import os
import sqlite3
import threading
import time
from typing import List, Optional, Tuple

DB_PATH = os.environ.get("DB_PATH", "tagall.db")
_db_lock = threading.Lock()

def init_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS tagall_groups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER UNIQUE,
        group_title TEXT,
        date_added TEXT
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS tagall_sessions (
        group_id INTEGER PRIMARY KEY,
        started_at INTEGER,
        is_active INTEGER
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS livegram_map (
        admin_msg_id INTEGER PRIMARY KEY,
        user_id INTEGER
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS bot_settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
    """)
    conn.commit()
    return conn

_db = init_db()

def set_setting(key: str, value):
    with _db_lock:
        _db.execute(
            "INSERT INTO bot_settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value))
        )
        _db.commit()

def get_setting(key: str, default=None):
    with _db_lock:
        cur = _db.cursor()
        cur.execute("SELECT value FROM bot_settings WHERE key = ?", (key,))
        row = cur.fetchone()
        return row[0] if row else default

def set_tagall_group_id(group_id: int):
    set_setting("tagall_group_id", int(group_id))

def get_tagall_group_id() -> Optional[int]:
    value = get_setting("tagall_group_id")
    return int(value) if value is not None else None

def set_livechat_destination(group_id: int, topic_id: int):
    set_setting("livechat_group_id", int(group_id))
    set_setting("livechat_topic_id", int(topic_id))

def get_livechat_destination() -> Tuple[Optional[int], Optional[int]]:
    group_id = get_setting("livechat_group_id")
    topic_id = get_setting("livechat_topic_id")
    return (
        int(group_id) if group_id is not None else None,
        int(topic_id) if topic_id is not None else None
    )

def add_group(group_id: int, title: Optional[str] = None):
    with _db_lock:
        _db.execute(
            "INSERT OR IGNORE INTO tagall_groups (group_id, group_title, date_added) VALUES (?, ?, ?)",
            (group_id, title or "", time.strftime('%Y-%m-%d %H:%M:%S'))
        )
        _db.commit()

def remove_group(group_id: int):
    with _db_lock:
        _db.execute("DELETE FROM tagall_groups WHERE group_id = ?", (group_id,))
        _db.commit()

def list_groups() -> List[Tuple[int, str]]:
    with _db_lock:
        cur = _db.cursor()
        cur.execute("SELECT group_id, group_title FROM tagall_groups ORDER BY id")
        return cur.fetchall()

def start_session(group_id: int):
    with _db_lock:
        _db.execute(
            "REPLACE INTO tagall_sessions (group_id, started_at, is_active) VALUES (?, ?, 1)",
            (group_id, int(time.time()))
        )
        _db.commit()

def stop_session(group_id: int):
    with _db_lock:
        _db.execute("UPDATE tagall_sessions SET is_active = 0 WHERE group_id = ?", (group_id,))
        _db.commit()

def is_session_active(group_id: int) -> bool:
    with _db_lock:
        cur = _db.cursor()
        cur.execute("SELECT is_active FROM tagall_sessions WHERE group_id = ?", (group_id,))
        row = cur.fetchone()
        return bool(row[0]) if row else False

def save_message_map(admin_msg_id: int, user_id: int):
    with _db_lock:
        _db.execute(
            "REPLACE INTO livegram_map (admin_msg_id, user_id) VALUES (?, ?)",
            (admin_msg_id, user_id)
        )
        _db.commit()

def get_user_by_admin_message(admin_msg_id: int) -> Optional[int]:
    with _db_lock:
        cur = _db.cursor()
        cur.execute("SELECT user_id FROM livegram_map WHERE admin_msg_id = ?", (admin_msg_id,))
        row = cur.fetchone()
        return row[0] if row else None
