import io

import pytest

from app.models import Course
from app.tenancy import resolve_university_db


@pytest.fixture(autouse=True)
def _clean_import_courses(auth_header_for_vksu):
    codes = ["BCA", "BSC", "MCA"]
    session = resolve_university_db("VKSU")
    try:
        session.query(Course).filter(Course.code.in_(codes)).delete(synchronize_session=False)
        session.commit()
    finally:
        session.close()
    yield


@pytest.fixture
def seeded_course_bca(auth_header_for_vksu):
    session = resolve_university_db("VKSU")
    try:
        course = Course(code="BCA", name="Old Name")
        session.add(course)
        session.commit()
    finally:
        session.close()


@pytest.fixture
def csv_missing_name_column():
    content = b"code\nBCA\n"
    return {"file": ("courses.csv", io.BytesIO(content), "text/csv")}


@pytest.fixture
def csv_with_duplicate_course_code():
    content = b"code,name\nBCA,Bachelor of Computer Applications\nBCA,Duplicate Entry\n"
    return {"file": ("courses.csv", io.BytesIO(content), "text/csv")}


@pytest.fixture
def csv_with_new_and_updated_course():
    content = b"code,name\nBCA,Updated Name\nMCA,Master of Computer Applications\n"
    return {"file": ("courses.csv", io.BytesIO(content), "text/csv")}


def test_import_preview_flags_missing_required_column(
    client, auth_header_for_vksu, csv_missing_name_column
):
    resp = client.post(
        "/courses/import/preview", files=csv_missing_name_column, headers=auth_header_for_vksu
    )
    assert resp.status_code == 200
    assert len(resp.json()["errors"]) > 0


def test_import_preview_flags_duplicate_code_within_file(
    client, auth_header_for_vksu, csv_with_duplicate_course_code
):
    resp = client.post(
        "/courses/import/preview",
        files=csv_with_duplicate_course_code,
        headers=auth_header_for_vksu,
    )
    errors = resp.json()["errors"]
    assert any("duplicate" in e["message"].lower() for e in errors)


def test_import_commit_creates_new_and_updates_existing(
    client, auth_header_for_vksu, seeded_course_bca, csv_with_new_and_updated_course
):
    resp = client.post(
        "/courses/import/commit",
        files=csv_with_new_and_updated_course,
        headers=auth_header_for_vksu,
    )
    body = resp.json()
    assert body["created"] == 1
    assert body["updated"] == 1
