import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = BASE_DIR / "data" / "tickets.db"
DEFAULT_SEED_PATH = BASE_DIR / "data" / "seed_tickets.json"

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    priority TEXT NOT NULL,
    assignee TEXT NOT NULL DEFAULT '未分配',
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    author TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def db_path() -> str:
    return os.environ.get("TICKETS_DB_PATH") or str(DEFAULT_DB_PATH)


def seed_path() -> str:
    return os.environ.get("TICKETS_SEED_PATH") or str(DEFAULT_SEED_PATH)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def get_conn() -> sqlite3.Connection:
    path = db_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_conn()
    try:
        conn.executescript(SCHEMA)
        count = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        if count == 0:
            seed = json.loads(Path(seed_path()).read_text(encoding="utf-8"))
            tickets = seed.get("tickets", [])
            comments = seed.get("comments", [])
            conn.executemany(
                "INSERT INTO tickets (id, title, description, status, priority, assignee, version, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        t["id"],
                        t["title"],
                        t.get("description", ""),
                        t["status"],
                        t["priority"],
                        t.get("assignee", "未分配"),
                        t.get("version", 1),
                        t["created_at"],
                        t["updated_at"],
                    )
                    for t in tickets
                ],
            )
            conn.executemany(
                "INSERT INTO comments (id, ticket_id, author, body, created_at) VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        c["id"],
                        c["ticket_id"],
                        c["author"],
                        c["body"],
                        c["created_at"],
                    )
                    for c in comments
                ],
            )
        conn.commit()
    finally:
        conn.close()
