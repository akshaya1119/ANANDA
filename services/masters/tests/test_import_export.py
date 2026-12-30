import io

import openpyxl
import pytest

from app.models import Course
from app.routers import courses
from app.tenancy import resolve_university_db


@pytest.fixture(autouse=True)
def _clean_import_courses(auth_header_for_vksu):
    codes = ["BCA", "BSC", "MCA", "30599"]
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


def _csv(content: bytes) -> dict:
    return {"file": ("courses.csv", content, "text/csv")}


def _xlsx(*rows) -> dict:
    workbook = openpyxl.Workbook()
    for row in rows:
        workbook.active.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return {"file": ("courses.xlsx", buffer.getvalue())}


@pytest.mark.parametrize("numeric_code", [30599, 30599.0])
def test_import_xlsx_with_numeric_code_cell(client, auth_header_for_vksu, numeric_code):
    files = _xlsx(("code ", "name"), (numeric_code, " Numeric "))
    preview = client.post("/courses/import/preview", files=files, headers=auth_header_for_vksu)
    assert preview.json() == {
        "to_create": [{"code": "30599", "name": "Numeric"}],
        "to_update": [],
        "errors": [],
    }
    commit = client.post("/courses/import/commit", files=files, headers=auth_header_for_vksu)
    assert commit.status_code == 200
    assert commit.json()["created"] == 1


@pytest.mark.parametrize("action", ["preview", "commit"])
@pytest.mark.parametrize(
    "files",
    [
        _xlsx(),
        _xlsx(("code", "name")),
        {"file": ("courses.xlsx", b"code,name\nBCA,X\n")},
        _csv(b""),
        _csv("code,name\nBCA,Caf\u00e9\n".encode("cp1252")),
        _csv(b"code,name\nBCA," + b"x" * 200_000),
    ],
    ids=["empty-xlsx", "header-only", "corrupt-xlsx", "empty-csv", "cp1252-csv", "huge-field"],
)
def test_import_unreadable_file_returns_400(client, auth_header_for_vksu, files, action):
    resp = client.post(f"/courses/import/{action}", files=files, headers=auth_header_for_vksu)
    assert resp.status_code == 400
    assert isinstance(resp.json()["detail"], str)


def test_import_preview_compares_codes_trimmed_and_case_insensitively(
    client, auth_header_for_vksu, seeded_course_bca
):
    files = _csv(b"code,name\n bca ,New Name\nMCA,One\nmca,Two\n")
    body = client.post(
        "/courses/import/preview", files=files, headers=auth_header_for_vksu
    ).json()
    assert body["to_update"] == [{"code": "bca", "name": "New Name"}]
    assert body["to_create"] == [{"code": "MCA", "name": "One"}]
    assert [e["row_number"] for e in body["errors"]] == [4]


def test_import_flags_values_longer_than_the_column(client, auth_header_for_vksu):
    lines = ["code,name", "BCA," + "x" * 201, "MCA," + "\U0001f600" * 101, "Z" * 51 + ",X"]
    lines.append("BSC," + "x" * 200)
    resp = client.post(
        "/courses/import/commit",
        files=_csv("\n".join(lines).encode()),
        headers=auth_header_for_vksu,
    )
    assert resp.status_code == 200
    assert resp.json()["created"] == 1
    assert [e["row_number"] for e in resp.json()["errors"]] == [2, 3, 4]


def test_import_commit_conflict_returns_409(
    client, auth_header_for_vksu, seeded_course_bca, monkeypatch
):
    # Stands in for a course created by someone else between the diff and the commit
    monkeypatch.setattr(
        courses,
        "diff_against_existing",
        lambda db, rows: {"to_create": rows, "to_update": [], "errors": []},
    )
    resp = client.post(
        "/courses/import/commit", files=_csv(b"code,name\nBCA,X\n"), headers=auth_header_for_vksu
    )
    assert resp.status_code == 409
