import math

from .db import get_conn, now_iso
from .models import CommentCreate, TicketCreate, TicketUpdate

SORT_CLAUSES = {
    "created_desc": "created_at DESC, id DESC",
    "priority_desc": (
        "CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END ASC, "
        "created_at DESC, id DESC"
    ),
    "updated_desc": "updated_at DESC, id DESC",
}


class VersionConflict(Exception):
    def __init__(self, current: dict):
        super().__init__("version conflict")
        self.current = current


def _ticket_dict(row) -> dict:
    return dict(row)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_tickets(
    *,
    status=None,
    priority=None,
    assignee=None,
    q=None,
    page=1,
    page_size=10,
    sort="created_desc",
):
    where = []
    params: list = []
    if status:
        where.append("status = ?")
        params.append(status)
    if priority:
        where.append("priority = ?")
        params.append(priority)
    if assignee:
        where.append("assignee = ?")
        params.append(assignee)
    term = (q or "").strip()
    if term:
        pattern = f"%{_escape_like(term)}%"
        where.append("(title LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\')")
        params.extend([pattern, pattern])
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    order = SORT_CLAUSES.get(sort, SORT_CLAUSES["created_desc"])
    conn = get_conn()
    try:
        total = conn.execute(f"SELECT COUNT(*) FROM tickets{clause}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM tickets{clause} ORDER BY {order} LIMIT ? OFFSET ?",
            params + [page_size, (page - 1) * page_size],
        ).fetchall()
    finally:
        conn.close()
    pages = math.ceil(total / page_size) if total else 0
    return [_ticket_dict(row) for row in rows], total, pages


def get_ticket(ticket_id: int):
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    finally:
        conn.close()
    return _ticket_dict(row) if row is not None else None


def create_ticket(payload: TicketCreate) -> dict:
    now = now_iso()
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO tickets (title, description, status, priority, assignee, version, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                payload.title,
                payload.description,
                "open",
                payload.priority,
                payload.assignee,
                1,
                now,
                now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (cur.lastrowid,)).fetchone()
    finally:
        conn.close()
    return _ticket_dict(row)


def update_ticket(ticket_id: int, payload: TicketUpdate):
    conn = get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if row is None:
            conn.rollback()
            return None
        data = dict(row)
        if payload.version != data["version"]:
            conn.rollback()
            raise VersionConflict(data)
        updates = payload.model_dump(exclude_unset=True, exclude={"version"})
        for key in ("title", "description", "status", "priority", "assignee"):
            if key in updates and updates[key] is not None:
                data[key] = updates[key]
        now = now_iso()
        cur = conn.execute(
            "UPDATE tickets SET title = ?, description = ?, status = ?, priority = ?, assignee = ?, "
            "version = ?, updated_at = ? WHERE id = ? AND version = ?",
            (
                data["title"],
                data["description"],
                data["status"],
                data["priority"],
                data["assignee"],
                data["version"] + 1,
                now,
                ticket_id,
                data["version"],
            ),
        )
        if cur.rowcount != 1:
            conn.rollback()
            fresh = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
            raise VersionConflict(dict(fresh))
        conn.commit()
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    finally:
        conn.close()
    return _ticket_dict(row)


def list_comments(ticket_id: int) -> list[dict]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM comments WHERE ticket_id = ? ORDER BY id ASC", (ticket_id,)
        ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def add_comment(ticket_id: int, payload: CommentCreate) -> dict:
    now = now_iso()
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO comments (ticket_id, author, body, created_at) VALUES (?, ?, ?, ?)",
            (ticket_id, payload.author, payload.body, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM comments WHERE id = ?", (cur.lastrowid,)).fetchone()
    finally:
        conn.close()
    return dict(row)


def get_stats() -> dict:
    conn = get_conn()
    try:
        by_status = {key: 0 for key in ("open", "in_progress", "resolved")}
        for row in conn.execute("SELECT status, COUNT(*) AS n FROM tickets GROUP BY status"):
            by_status[row["status"]] = row["n"]
        by_priority = {key: 0 for key in ("low", "medium", "high")}
        for row in conn.execute("SELECT priority, COUNT(*) AS n FROM tickets GROUP BY priority"):
            by_priority[row["priority"]] = row["n"]
    finally:
        conn.close()
    return {"by_status": by_status, "by_priority": by_priority}
