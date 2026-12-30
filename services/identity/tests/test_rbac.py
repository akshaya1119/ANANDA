import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import Permission, Role, University, User
from app.security import create_access_token


def _headers(role):
    token = create_access_token(
        user_id="1", username="x", full_name="X", role=role, university_id=None
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client(db_session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app, headers=_headers("admin"))
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def seeded_role(db_session):
    role = Role(name="operator", description="Operator")
    db_session.add(role)
    db_session.commit()
    return role


@pytest.fixture
def seeded_permission(db_session):
    perm = Permission(code="masters.read", description="Read masters data")
    db_session.add(perm)
    db_session.commit()
    return perm


def test_duplicate_role_permission_binding_returns_409(client, seeded_role, seeded_permission):
    resp1 = client.post(f"/roles/{seeded_role.id}/permissions/{seeded_permission.id}")
    assert resp1.status_code == 201
    resp2 = client.post(f"/roles/{seeded_role.id}/permissions/{seeded_permission.id}")
    assert resp2.status_code == 409


def test_create_and_list_universities(client):
    resp = client.post("/universities", json={"code": "VKSU", "name": "VKSU"})
    assert resp.status_code == 201
    resp = client.get("/universities")
    assert resp.status_code == 200
    assert any(u["code"] == "VKSU" for u in resp.json())


def test_create_and_list_roles(client):
    resp = client.post("/roles", json={"name": "guest", "description": "Guest"})
    assert resp.status_code == 201
    resp = client.get("/roles")
    assert resp.status_code == 200
    assert any(r["name"] == "guest" for r in resp.json())


def test_create_and_list_permissions(client):
    resp = client.post("/permissions", json={"code": "masters.write", "description": "Write masters data"})
    assert resp.status_code == 201
    resp = client.get("/permissions")
    assert resp.status_code == 200
    assert any(p["code"] == "masters.write" for p in resp.json())


ADMIN_ROUTES = [
    ("GET", "/roles", None),
    ("POST", "/roles", {"name": "r"}),
    ("GET", "/permissions", None),
    ("POST", "/permissions", {"code": "p"}),
    ("POST", "/roles/1/permissions/1", None),
    ("POST", "/users/1/university-roles", {"university_id": 1, "role_id": 1}),
    ("GET", "/universities", None),
    ("POST", "/universities", {"code": "U", "name": "U"}),
]


@pytest.mark.parametrize("method,path,body", ADMIN_ROUTES)
def test_admin_routes_reject_missing_invalid_and_non_admin_tokens(client, method, path, body):
    anonymous = TestClient(app)
    assert anonymous.request(method, path, json=body).status_code == 401
    garbage = {"Authorization": "Bearer garbage"}
    assert anonymous.request(method, path, json=body, headers=garbage).status_code == 401
    guest = _headers("guest")
    assert anonymous.request(method, path, json=body, headers=guest).status_code == 403


@pytest.mark.parametrize(
    "path,body",
    [
        ("/roles", {"name": "dup"}),
        ("/permissions", {"code": "dup"}),
        ("/universities", {"code": "DUP", "name": "Dup"}),
    ],
)
def test_duplicate_create_returns_409(client, path, body):
    assert client.post(path, json=body).status_code == 201
    assert client.post(path, json=body).status_code == 409


def test_bind_permission_with_missing_parent_returns_404(client, seeded_role, seeded_permission):
    assert client.post(f"/roles/0/permissions/{seeded_permission.id}").status_code == 404
    assert client.post(f"/roles/{seeded_role.id}/permissions/0").status_code == 404


def test_bind_user_university_role(client, db_session, seeded_role):
    user = User(username="u", password_hash="x", full_name="U")
    university = University(code="VKSU", name="VKSU")
    db_session.add_all([user, university])
    db_session.commit()
    path = f"/users/{user.id}/university-roles"
    body = {"university_id": university.id, "role_id": seeded_role.id}

    assert client.post("/users/0/university-roles", json=body).status_code == 404
    assert client.post(path, json={**body, "university_id": 0}).status_code == 404
    assert client.post(path, json={**body, "role_id": 0}).status_code == 404

    resp = client.post(path, json=body)
    assert resp.status_code == 201
    assert resp.json() == {"id": resp.json()["id"], "user_id": user.id, **body}
    assert client.post(path, json=body).status_code == 409
