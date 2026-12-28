import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

VERIFIER_DIR = Path(__file__).resolve().parent
REPO_ROOT = VERIFIER_DIR.parent
sys.path.insert(0, str(VERIFIER_DIR))

from proxy import DelayProxy  # noqa: E402

APP_ROOT = Path(os.environ.get("APP_ROOT", REPO_ROOT / "workspace"))
if not APP_ROOT.is_absolute():
    APP_ROOT = Path.cwd() / APP_ROOT
APP_ROOT = APP_ROOT.resolve()
SEED_FILE = VERIFIER_DIR / "seed_expected.json"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class ServerProcess:
    def __init__(self, proc: subprocess.Popen, base_url: str, log_handle, log_path: Path):
        self.proc = proc
        self.base_url = base_url
        self._log_handle = log_handle
        self.log_path = log_path

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        if not self._log_handle.closed:
            self._log_handle.close()

    def logs(self) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
        except OSError:
            return ""


def _start_server(db_path: Path, tmp_path: Path, db_name: str) -> ServerProcess:
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["TICKETS_DB_PATH"] = str(db_path)
    env["TICKETS_SEED_PATH"] = str(SEED_FILE)
    env["FRONTEND_DIST"] = str(APP_ROOT / "frontend" / "dist")
    env["PYTHONUNBUFFERED"] = "1"
    log_path = tmp_path / f"server-{db_name}.log"
    log_handle = open(log_path, "wb")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(APP_ROOT / "backend"),
        env=env,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
    )
    deadline = time.time() + 25
    while time.time() < deadline:
        if proc.poll() is not None:
            log_handle.close()
            raise RuntimeError(
                f"backend exited early ({proc.returncode}):\n"
                + log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
            )
        try:
            response = httpx.get(f"{base_url}/api/health", timeout=0.5)
            if response.status_code == 200:
                return ServerProcess(proc, base_url, log_handle, log_path)
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    proc.kill()
    proc.wait()
    log_handle.close()
    raise RuntimeError(
        "backend did not become ready:\n"
        + log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
    )


@pytest.fixture(scope="session", autouse=True)
def _check_app_root():
    assert (APP_ROOT / "backend" / "app" / "main.py").is_file(), (
        f"APP_ROOT does not look like the ticket-desk workspace: {APP_ROOT}"
    )
    assert (APP_ROOT / "frontend" / "dist" / "index.html").is_file(), (
        "frontend/dist/index.html is missing; build the candidate frontend first "
        f"(cd {APP_ROOT / 'frontend'} && npm install && npm run build)"
    )


@pytest.fixture
def launch(tmp_path):
    servers: list[ServerProcess] = []

    def _launch(db_name: str = "app.db") -> ServerProcess:
        server = _start_server(tmp_path / db_name, tmp_path, db_name)
        servers.append(server)
        return server

    yield _launch
    for server in servers:
        server.stop()


@pytest.fixture
def server(launch):
    return launch()


@pytest.fixture
def api(server):
    with httpx.Client(base_url=server.base_url, timeout=20) as client:
        yield client


@pytest.fixture
def delayed_server(server):
    def delay_predicate(path: str) -> bool:
        query = parse_qs(path.split("?", 1)[1] if "?" in path else "")
        return query.get("q", [""])[0] == "打印"

    proxy = DelayProxy(server.base_url, delay_predicate)
    thread = threading.Thread(target=proxy.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{proxy.server_address[1]}"
    proxy.shutdown()
    proxy.server_close()


def _chromium_executable():
    explicit = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE")
    if explicit:
        return explicit
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        path = shutil.which(name)
        if path:
            return path
    return None


@pytest.fixture(scope="session")
def browser():
    from playwright.sync_api import sync_playwright

    executable = _chromium_executable()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            executable_path=executable,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        yield browser
        browser.close()


@pytest.fixture
def page(browser):
    context = browser.new_context(
        viewport={"width": 1280, "height": 800}, locale="zh-CN"
    )
    page = context.new_page()
    page.set_default_timeout(10000)
    yield page
    context.close()
