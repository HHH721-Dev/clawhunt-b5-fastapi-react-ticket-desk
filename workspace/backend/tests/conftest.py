import os
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

_TMP_DIR = tempfile.mkdtemp(prefix="ticketdesk-tests-")
os.environ.setdefault("TICKETS_DB_PATH", str(Path(_TMP_DIR) / "tickets.db"))
os.environ.setdefault("TICKETS_SEED_PATH", str(BACKEND_DIR / "data" / "seed_tickets.json"))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
