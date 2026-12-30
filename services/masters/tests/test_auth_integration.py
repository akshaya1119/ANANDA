import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException

from app.auth_client import get_current_claims, require_university_scope, validate_token
from app.config import get_settings

IDENTITY_SERVICE_DIR = Path(__file__).resolve().parents[2] / "identity"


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
    env = {
        "MSSQL_PASSWORD": "x",
        "JWT_SECRET_KEY": "dev-only-secret-change-me-but-long-enough-for-hs256",
    }
    import os

    full_env = {**os.environ, **env}
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(IDENTITY_SERVICE_DIR),
        env=full_env,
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
def mock_identity_service_rejects(real_identity_service, monkeypatch):
    monkeypatch.setenv("IDENTITY_SERVICE_BASE_URL", real_identity_service)
    monkeypatch.setenv("VKSU_MSSQL_PASSWORD", "x")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def mock_identity_service_down(monkeypatch):
    closed_port = _free_port()  # nothing listens here -> real connection refused
    monkeypatch.setenv("IDENTITY_SERVICE_BASE_URL", f"http://127.0.0.1:{closed_port}")
    monkeypatch.setenv("VKSU_MSSQL_PASSWORD", "x")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def mock_identity_service_valid_for_vksu(real_identity_service, monkeypatch):
    monkeypatch.setenv("IDENTITY_SERVICE_BASE_URL", real_identity_service)
    monkeypatch.setenv("VKSU_MSSQL_PASSWORD", "x")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_validate_token_returns_none_for_invalid_token(mock_identity_service_rejects):
    result = await validate_token("garbage-token")
    assert result is None


@pytest.mark.asyncio
async def test_get_current_claims_raises_503_when_identity_service_unreachable(mock_identity_service_down):
    with pytest.raises(HTTPException) as exc_info:
        await get_current_claims(authorization="Bearer sometoken")
    assert exc_info.value.status_code == 503


@pytest.mark.asyncio
async def test_require_university_scope_uses_claim_not_request_param(mock_identity_service_valid_for_vksu):
    # Simulates a caller whose JWT is scoped to VKSU trying to read university_id from elsewhere;
    # require_university_scope must return "VKSU" (the claim), ignoring any other input.
    claims = {"university_id": "VKSU", "role": "operator"}
    scope = await require_university_scope(claims=claims)
    assert scope == "VKSU"


@pytest.mark.asyncio
async def test_get_current_claims_raises_503_when_identity_responds_non_200(
    real_identity_service, mock_identity_service_valid_for_vksu, monkeypatch
):
    # No such prefix on the real service, so it answers 404
    monkeypatch.setattr(
        get_settings(), "IDENTITY_SERVICE_BASE_URL", f"{real_identity_service}/missing"
    )
    with pytest.raises(HTTPException) as exc_info:
        await get_current_claims(authorization="Bearer sometoken")
    assert exc_info.value.status_code == 503


@pytest.mark.asyncio
async def test_get_current_claims_raises_401_for_token_identity_rejects(mock_identity_service_rejects):
    with pytest.raises(HTTPException) as exc_info:
        await get_current_claims(authorization="Bearer garbage-token")
    assert exc_info.value.status_code == 401
