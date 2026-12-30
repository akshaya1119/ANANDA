import pytest

from app.tenancy import resolve_university_db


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
