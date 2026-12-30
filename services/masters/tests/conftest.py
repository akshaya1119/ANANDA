import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import get_engine, get_sessionmaker

IDENTITY_SERVICE_DIR = Path(__file__).resolve().parents[2] / "identity"
JWT_SECRET_KEY = "dev-only-secret-change-me-but-long-enough-for-hs256"


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _wait_for_health(base_url: str, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    last_exc = None
    while time.monotonic() < deadline:
        try:
            httpx.get(f"{base_url}/health", timeout=0.5)
            return
        except httpx.RequestError as exc:
            last_exc = exc
            time.sleep(0.2)
    raise RuntimeError(f"identity service did not come up: {last_exc}")


@pytest.fixture(scope="module")
def real_identity_service():
    """Runs the actual Identity & Access FastAPI app as a subprocess over real HTTP."""
    port = _free_port()
    import os

    env = {
        **os.environ,
        "MSSQL_PASSWORD": "x",
        "JWT_SECRET_KEY": JWT_SECRET_KEY,
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(IDENTITY_SERVICE_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    base_url = f"http://127.0.0.1:{port}"
    try:
        _wait_for_health(base_url)
        yield base_url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@pytest.fixture
def client(real_identity_service, monkeypatch):
    monkeypatch.setenv("IDENTITY_SERVICE_BASE_URL", real_identity_service)
    get_settings.cache_clear()

    from app.main import app

    try:
        yield TestClient(app)
    finally:
        get_settings.cache_clear()


def auth_header(role: str, university_id: str | None) -> dict:
    now = time.time()
    token = jwt.encode(
        {
            "nameid": "1",
            "unique_name": "akmish",
            "FullName": "A K Mishra",
            "role": role,
            "university_id": university_id,
            "nbf": now,
            "iat": now,
            "exp": now + 3600,
            "iss": "ananda-identity",
            "aud": "ananda",
        },
        JWT_SECRET_KEY,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_header_for_vksu():
    return auth_header("operator", "VKSU")


@pytest.fixture
def db_session():
    url = get_settings().UNIVERSITIES["VKSU"]
    engine = get_engine("VKSU", url)
    SessionLocal = get_sessionmaker("VKSU", url)
    connection = engine.connect()
    transaction = connection.begin()
    session = SessionLocal(bind=connection)
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()
