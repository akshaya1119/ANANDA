import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.models import Permission, Role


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
