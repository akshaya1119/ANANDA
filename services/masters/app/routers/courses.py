from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import IntegrityError

from app.auth_client import require_university_scope
from app.models import Course, Paper, Semester
from app.services.import_export_service import diff_against_existing, parse_upload
from app.tenancy import resolve_university_db

router = APIRouter(tags=["courses"])


class CourseIn(BaseModel):
    code: str
    name: str


class CourseOut(CourseIn):
    id: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class SemesterIn(BaseModel):
    number: int
    name: str


class SemesterOut(SemesterIn):
    id: int
    course_id: int

    model_config = ConfigDict(from_attributes=True)


@router.get("/courses", response_model=list[CourseOut])
def list_courses(university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        return db.query(Course).all()
    finally:
        db.close()


@router.post("/courses", response_model=CourseOut, status_code=201)
def create_course(body: CourseIn, university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        course = Course(code=body.code, name=body.name)
        db.add(course)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="Course code already exists")
        db.refresh(course)
        return course
    finally:
        db.close()


@router.post("/courses/import/preview")
async def preview_course_import(
    file: UploadFile, university_code: str = Depends(require_university_scope)
):
    file_bytes = await file.read()
    rows = parse_upload(file_bytes, file.filename)
    db = resolve_university_db(university_code)
    try:
        return diff_against_existing(db, rows)
    finally:
        db.close()


@router.post("/courses/import/commit")
async def commit_course_import(
    file: UploadFile, university_code: str = Depends(require_university_scope)
):
    file_bytes = await file.read()
    rows = parse_upload(file_bytes, file.filename)
    db = resolve_university_db(university_code)
    try:
        preview = diff_against_existing(db, rows)
        try:
            for row in preview["to_create"]:
                db.add(Course(code=row["code"], name=row["name"]))
            for row in preview["to_update"]:
                db.query(Course).filter(Course.code == row["code"]).update(
                    {"name": row["name"]}
                )
            db.commit()
        except Exception:
            db.rollback()
            raise
        return {
            "created": len(preview["to_create"]),
            "updated": len(preview["to_update"]),
            "errors": preview["errors"],
        }
    finally:
        db.close()


@router.get("/courses/{course_id}/semesters", response_model=list[SemesterOut])
def list_semesters(course_id: int, university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        return db.query(Semester).filter(Semester.course_id == course_id).all()
    finally:
        db.close()


@router.post("/courses/{course_id}/semesters", response_model=SemesterOut, status_code=201)
def create_semester(
    course_id: int, body: SemesterIn, university_code: str = Depends(require_university_scope)
):
    db = resolve_university_db(university_code)
    try:
        semester = Semester(course_id=course_id, number=body.number, name=body.name)
        db.add(semester)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="Semester already exists")
        db.refresh(semester)
        return semester
    finally:
        db.close()


class PaperIn(BaseModel):
    semester_id: int
    subject_id: int
    paper_code: str
    max_marks: int
    pass_marks: int
    credits: int


class PaperOut(PaperIn):
    id: int

    model_config = ConfigDict(from_attributes=True)


papers_router = APIRouter(tags=["papers"])


@papers_router.get("/papers", response_model=list[PaperOut])
def list_papers(university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        return db.query(Paper).all()
    finally:
        db.close()


@papers_router.post("/papers", response_model=PaperOut, status_code=201)
def create_paper(body: PaperIn, university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        paper = Paper(**body.model_dump())
        db.add(paper)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="Paper code already exists")
        db.refresh(paper)
        return paper
    finally:
        db.close()
