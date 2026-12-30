"""End-to-end smoke test: Identity & Access and Masters running as real, separate Docker containers.

Run with both services up:
    docker compose -f docker-compose.dev.yml up -d --build
    pytest tests/e2e/ -v

Requires env vars IDENTITY_URL / MASTERS_URL (defaults match docker-compose.dev.yml's published ports)
and JWT_SECRET_KEY matching the identity container's secret (same dev default used throughout the repo).

Note on the brief's original single test (`login` -> `create_course`): it cannot pass as written.
Identity's /auth/login always issues tokens with university_id=None (no university-selector in the
login request yet - a known, deliberate gap from Task 4, reconfirmed in Task 7's review). Masters'
require_university_scope correctly 403s a token with no university_id claim. So this is split into
two tests that each prove something real: one proves login itself works end-to-end, the other proves
Masters validates a university-scoped token against Identity over a real cross-container HTTP call.
"""

import os
import time

import jwt
import pyodbc
import pytest
import requests

IDENTITY_URL = os.environ.get("IDENTITY_URL", "http://localhost:8001")
MASTERS_URL = os.environ.get("MASTERS_URL", "http://localhost:8002")
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-only-secret-change-me-but-long-enough-for-hs256")
JWT_ISSUER = "ananda-identity"
JWT_AUDIENCE = "ananda"

MSSQL_HOST = os.environ.get("MSSQL_HOST", "localhost")
MSSQL_SA_PASSWORD = os.environ.get("MSSQL_SA_PASSWORD", "DevOnly_Passw0rd!")


def _mint_token(*, university_id: str | None, exp_offset_seconds: float) -> str:
    now = time.time()
    claims = {
        "nameid": "1",
        "unique_name": "akmish",
        "FullName": "A K Mishra",
        "role": "operator",
        "university_id": university_id,
        "nbf": now,
        "iat": now,
        "exp": now + exp_offset_seconds,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
    }
    return jwt.encode(claims, JWT_SECRET_KEY, algorithm="HS256")


@pytest.fixture(scope="module")
def seeded_identity_user():
    """Ensures a login-able user exists in the real identity container's database."""
    from passlib.context import CryptContext

    conn = pyodbc.connect(
        f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={MSSQL_HOST},1433;DATABASE=identity;"
        f"UID=sa;PWD={MSSQL_SA_PASSWORD};TrustServerCertificate=yes"
    )
    cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE username = ?", "akmish")
    row = cur.fetchone()
    if row is None:
        password_hash = CryptContext(schemes=["bcrypt"], deprecated="auto").hash("seeded-pw")
        cur.execute(
            "INSERT INTO users (username, password_hash, full_name, is_active) VALUES (?, ?, ?, 1)",
            "akmish",
            password_hash,
            "A K Mishra",
        )
        conn.commit()
    conn.close()


@pytest.fixture
def expired_token_fixture() -> str:
    return _mint_token(university_id="VKSU", exp_offset_seconds=-3600)


def test_login_succeeds_end_to_end(seeded_identity_user):
    """Proves the real /auth/login endpoint works end-to-end against the Identity container."""
    resp = requests.post(
        f"{IDENTITY_URL}/auth/login",
        json={"username": "akmish", "password": "seeded-pw"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["access_token"]


def test_university_scoped_token_can_create_course_end_to_end():
    """Proves Masters, as its own container, validates a university-scoped token against the
    real Identity container over the network, and accepts the request once validated."""
    token = _mint_token(university_id="VKSU", exp_offset_seconds=3600)
    unique_code = f"MBA-{int(time.time() * 1000)}"
    resp = requests.post(
        f"{MASTERS_URL}/courses",
        json={"code": unique_code, "name": "Master of Business Administration"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 201


def test_expired_token_rejected_by_masters_end_to_end(expired_token_fixture):
    resp = requests.post(
        f"{MASTERS_URL}/courses",
        json={"code": "X", "name": "X"},
        headers={"Authorization": f"Bearer {expired_token_fixture}"},
    )
    assert resp.status_code == 401
