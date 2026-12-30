import pytest

from app.models import College, Course, ExamCentre, Paper, Semester, Subject
from app.tenancy import resolve_university_db
from conftest import auth_header

CODE = "ERRTEST"


def _delete_test_rows():
    db = resolve_university_db("VKSU")
    try:
        course_ids = db.query(Course.id).filter(Course.code == CODE)
        db.query(Paper).filter(Paper.paper_code == CODE).delete(synchronize_session=False)
        db.query(Semester).filter(Semester.course_id.in_(course_ids)).delete(
            synchronize_session=False
        )
        for model in (Course, Subject, ExamCentre, College):
            db.query(model).filter(model.code == CODE).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


@pytest.fixture(autouse=True)
def _clean():
    _delete_test_rows()
    yield
    _delete_test_rows()


def test_semester_subject_and_paper_create_missing_parent_and_duplicate(
    client, auth_header_for_vksu
):
    def post(path, **body):
        return client.post(path, json=body, headers=auth_header_for_vksu)

    course_id = post("/courses", code=CODE, name="C").json()["id"]
    assert post("/courses/0/semesters", number=1, name="I").status_code == 404
    semester = post(f"/courses/{course_id}/semesters", number=1, name="I")
    assert semester.status_code == 201
    assert post(f"/courses/{course_id}/semesters", number=1, name="Again").status_code == 409
    assert post(f"/courses/{course_id}/semesters", number=2, name="II").status_code == 201

    subject = post("/subjects", code=CODE, name="S")
    assert subject.status_code == 201
    assert post("/subjects", code=CODE, name="S").status_code == 409
    listed = client.get("/subjects", headers=auth_header_for_vksu)
    assert subject.json() in listed.json()

    paper = {
        "semester_id": semester.json()["id"],
        "subject_id": subject.json()["id"],
        "paper_code": CODE,
        "max_marks": 100,
        "pass_marks": 40,
        "credits": 4,
    }
    assert post("/papers", **{**paper, "semester_id": 0}).status_code == 404
    assert post("/papers", **{**paper, "subject_id": 0}).status_code == 404
    assert post("/papers", **paper).status_code == 201
    assert post("/papers", **paper).status_code == 409


def test_exam_centre_missing_college_returns_404_and_duplicate_409(client, auth_header_for_vksu):
    body = {"code": CODE, "name": "X"}
    bad = client.post("/exam-centres", json={**body, "college_id": 0}, headers=auth_header_for_vksu)
    assert bad.status_code == 404
    assert client.post("/exam-centres", json=body, headers=auth_header_for_vksu).status_code == 201
    assert client.post("/exam-centres", json=body, headers=auth_header_for_vksu).status_code == 409


def test_unconfigured_university_returns_403(client):
    resp = client.get("/courses", headers=auth_header("operator", "NOPE"))
    assert resp.status_code == 403
    assert "NOPE" in resp.json()["detail"]


@pytest.mark.parametrize(
    "path",
    [
        "/courses",
        "/courses/import/preview",
        "/courses/import/commit",
        "/courses/1/semesters",
        "/papers",
        "/subjects",
        "/colleges",
        "/exam-centres",
        "/categories",
    ],
)
def test_guest_cannot_write(client, path):
    resp = client.post(path, headers=auth_header("guest", "VKSU"))
    assert resp.status_code == 403


def test_guest_can_read_and_admin_can_write(client):
    assert client.get("/courses", headers=auth_header("guest", "VKSU")).status_code == 200
    body = {"code": CODE, "name": "C"}
    resp = client.post("/courses", json=body, headers=auth_header("admin", "VKSU"))
    assert resp.status_code == 201
