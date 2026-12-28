import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import repository
from .db import init_db
from .models import (
    CommentCreate,
    CommentListOut,
    CommentOut,
    Priority,
    StatsOut,
    Status,
    TicketCreate,
    TicketListOut,
    TicketOut,
    TicketUpdate,
)

DEFAULT_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST") or DEFAULT_FRONTEND_DIST)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Ticket Desk API", version="1.0.0", lifespan=lifespan)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/tickets", response_model=TicketListOut)
def list_tickets(
    status: Status | None = None,
    priority: Priority | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
):
    items, total, pages = repository.list_tickets(
        status=status, priority=priority, page=page, page_size=page_size
    )
    return TicketListOut(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@app.post("/api/tickets", response_model=TicketOut, status_code=201)
def create_ticket(payload: TicketCreate):
    return repository.create_ticket(payload)


@app.get("/api/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket_id: int):
    ticket = repository.get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="ticket not found")
    return ticket


@app.patch("/api/tickets/{ticket_id}", response_model=TicketOut)
def update_ticket(ticket_id: int, payload: TicketUpdate):
    ticket = repository.update_ticket(ticket_id, payload)
    if ticket is None:
        raise HTTPException(status_code=404, detail="ticket not found")
    return ticket


@app.get("/api/tickets/{ticket_id}/comments", response_model=CommentListOut)
def get_comments(ticket_id: int):
    if repository.get_ticket(ticket_id) is None:
        raise HTTPException(status_code=404, detail="ticket not found")
    return CommentListOut(items=repository.list_comments(ticket_id))


@app.post(
    "/api/tickets/{ticket_id}/comments", response_model=CommentOut, status_code=201
)
def create_comment(ticket_id: int, payload: CommentCreate):
    if repository.get_ticket(ticket_id) is None:
        raise HTTPException(status_code=404, detail="ticket not found")
    return repository.add_comment(ticket_id, payload)


@app.get("/api/stats", response_model=StatsOut)
def stats():
    return repository.get_stats()


if FRONTEND_DIST.is_dir() and (FRONTEND_DIST / "index.html").is_file():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="not found")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")

else:

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_missing(full_path: str):
        raise HTTPException(status_code=404, detail="frontend not built")
