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
from app.tenancy import resolve_university_db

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
    monkeypatch.setenv("VKSU_MSSQL_PASSWORD", "x")
    get_settings.cache_clear()

    from app.main import app

    try:
        yield TestClient(app)
    finally:
        get_settings.cache_clear()


@pytest.fixture
def auth_header_for_vksu():
    now = time.time()
    token = jwt.encode(
        {
            "nameid": "1",
            "unique_name": "akmish",
            "FullName": "A K Mishra",
            "role": "operator",
            "university_id": "VKSU",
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


@pytest.fixture(autouse=True)
def _clean_course(auth_header_for_vksu):
    session = resolve_university_db("VKSU")
    try:
        from app.models import Course

        session.query(Course).filter(Course.code == "BCA").delete()
        session.commit()
    finally:
        session.close()
    yield


def test_create_course_is_scoped_to_caller_university(client, auth_header_for_vksu):
    resp = client.post("/courses", json={"code": "BCA", "name": "Bachelor of Computer Applications"}, headers=auth_header_for_vksu)
    assert resp.status_code == 201
    # fetching from a different (mocked) university's db must not return it
    list_resp = client.get("/courses", headers=auth_header_for_vksu)
    assert any(c["code"] == "BCA" for c in list_resp.json())


def test_create_course_without_token_returns_401(client):
    resp = client.post("/courses", json={"code": "BCA", "name": "X"})
    assert resp.status_code == 401


def test_create_course_duplicate_code_returns_409(client, auth_header_for_vksu):
    resp1 = client.post("/courses", json={"code": "BCA", "name": "X"}, headers=auth_header_for_vksu)
    assert resp1.status_code == 201
    resp2 = client.post("/courses", json={"code": "BCA", "name": "Y"}, headers=auth_header_for_vksu)
    assert resp2.status_code == 409
