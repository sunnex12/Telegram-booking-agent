"""Tiny SQLite store: per-phone chat history + processed-message dedupe."""
import sqlite3

from . import config


def _conn() -> sqlite3.Connection:
    return sqlite3.connect(config.DB_PATH, timeout=10)


def init() -> None:
    with _conn() as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS messages ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, role TEXT, content TEXT)"
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_phone ON messages(phone)")
        c.execute("CREATE TABLE IF NOT EXISTS processed (msg_id TEXT PRIMARY KEY)")


def already_processed(msg_id: str) -> bool:
    """Returns True if Meta re-delivered a message we've seen. Marks it seen otherwise."""
    with _conn() as c:
        cur = c.execute("INSERT OR IGNORE INTO processed(msg_id) VALUES (?)", (msg_id,))
        return cur.rowcount == 0


def get_history(phone: str, limit: int = 20) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT role, content FROM messages WHERE phone=? ORDER BY id DESC LIMIT ?",
            (phone, limit),
        ).fetchall()
    return [{"role": r, "content": t} for r, t in reversed(rows)]


def add(phone: str, role: str, content: str) -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO messages(phone, role, content) VALUES (?,?,?)",
            (phone, role, content),
        )
