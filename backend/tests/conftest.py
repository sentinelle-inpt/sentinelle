"""Backend test setup: SQLite + eager Celery + local storage. No Docker, Redis or PostgreSQL needed."""
import functools
import http.server
import os
import socket
import tempfile
import threading
from pathlib import Path

_tmp = tempfile.mkdtemp(prefix="sentinelle-test-")
os.environ.update({
    "DATABASE_URL": f"sqlite:///{_tmp}/test.db",
    "CELERY_TASK_ALWAYS_EAGER": "1",
    "STORAGE_BACKEND": "local",
    "LOCAL_STORAGE_DIR": f"{_tmp}/storage",
    "SSRF_ALLOW_HOSTS": "127.0.0.1",          # demo shops run locally during tests only
    "RATE_LIMIT_SECONDS": "0.2",
    "JWT_SECRET": "test-secret-at-least-32-bytes-long-0123456789",
    "CRAWL4AI_NO_CLOUD_NOTICE": "1",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

SITE = Path(__file__).resolve().parents[2] / "infrastructure" / "demo-sites"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def _login(client, email: str) -> dict:
    client.post("/api/auth/register", json={"email": email, "password": "Password123", "full_name": email})
    tok = client.post("/api/auth/login", data={"username": email, "password": "Password123"}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture
def login(client):
    return lambda email: _login(client, email)


@pytest.fixture(scope="session")
def demo_site():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Quiet, directory=str(SITE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    srv.shutdown()
