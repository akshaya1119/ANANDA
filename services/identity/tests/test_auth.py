import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import Role, University, User, UserUniversityRole
from app.security import decode_access_token, hash_password, create_access_token
from app.services import auth_service


@pytest.fixture
def client(db_session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def seeded_user(db_session):
    university = University(code="VKSU", name="VKSU")
    admin_role = Role(name="admin", description="Administrator")
    db_session.add_all([university, admin_role])
    db_session.flush()
    user = User(
        username="akmish",
        password_hash=hash_password("correct-pw"),
        full_name="A K Mishra",
    )
    db_session.add(user)
    db_session.flush()
    db_session.add(
        UserUniversityRole(user_id=user.id, university_id=university.id, role_id=admin_role.id)
    )
    db_session.commit()
    return user


@pytest.fixture
def seeded_user_no_role(db_session):
    user = User(
        username="akmish",
        password_hash=hash_password("correct-pw"),
        full_name="A K Mishra",
    )
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture
def expired_token():
    return create_access_token(
        user_id="1",
        username="x",
        full_name="X",
        role="guest",
        university_id=None,
    )


def test_login_with_correct_password_returns_token(client, seeded_user):
    resp = client.post("/auth/login", json={"username": "akmish", "password": "correct-pw"})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


def test_login_with_wrong_password_returns_401(client, seeded_user):
    resp = client.post("/auth/login", json={"username": "akmish", "password": "wrong"})
    assert resp.status_code == 401


def test_login_has_no_username_bypass(client, seeded_user_no_role):
    # Explicit regression test for the old build's `username == "akmish"` escape hatch (§5.2) — this user
    # has NO admin role bound, login must still only grant whatever roles are actually bound in user_university_role.
    resp = client.post("/auth/login", json={"username": "akmish", "password": "correct-pw"})
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    claims = decode_access_token(token)
    assert claims["role"] != "admin"


def test_validate_endpoint_rejects_expired_token(client, monkeypatch):
    from app import security

    monkeypatch.setattr(security.get_settings(), "JWT_EXPIRE_HOURS", -1)
    expired = create_access_token(
        user_id="1", username="x", full_name="X", role="guest", university_id=None
    )

    resp = client.post("/auth/validate", json={"token": expired})
    assert resp.status_code == 200
    assert resp.json()["valid"] is False
    assert resp.json()["claims"] is None


def test_validate_endpoint_accepts_valid_token(client, seeded_user):
    login_resp = client.post("/auth/login", json={"username": "akmish", "password": "correct-pw"})
    token = login_resp.json()["access_token"]

    resp = client.post("/auth/validate", json={"token": token})
    assert resp.status_code == 200
    body = resp.json()
    assert body["valid"] is True
    assert body["claims"]["unique_name"] == "akmish"


def test_login_inactive_user_returns_401(client, db_session, seeded_user):
    seeded_user.is_active = False
    db_session.commit()
    resp = client.post("/auth/login", json={"username": "akmish", "password": "correct-pw"})
    assert resp.status_code == 401


@pytest.mark.parametrize("password", ["x" * 73, "\u00e9" * 37, "nul\x00byte"])
@pytest.mark.parametrize("username", ["akmish", "no-such-user"])
def test_login_password_bcrypt_rejects_returns_401(client, seeded_user, username, password):
    resp = client.post("/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 401


def test_resolve_role_uses_university_code_and_earliest_binding(db_session, seeded_user):
    university = db_session.query(University).filter(University.code == "VKSU").one()
    second = Role(name="operator")
    db_session.add(second)
    db_session.flush()
    db_session.add(
        UserUniversityRole(user_id=seeded_user.id, university_id=university.id, role_id=second.id)
    )
    db_session.commit()

    assert auth_service.resolve_role_for_university(db_session, seeded_user.id, "VKSU") == "admin"
    assert auth_service.resolve_role_for_university(db_session, seeded_user.id, "NOPE") == "guest"
    assert auth_service.resolve_role_for_university(db_session, seeded_user.id, None) == "guest"


def test_resolve_role_rejects_inactive_university(db_session, seeded_user):
    db_session.query(University).filter(University.code == "VKSU").update({"is_active": False})
    db_session.commit()
    with pytest.raises(auth_service.InactiveUniversityError):
        auth_service.resolve_role_for_university(db_session, seeded_user.id, "VKSU")
