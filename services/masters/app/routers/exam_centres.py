from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import IntegrityError

from app.auth_client import require_permission, require_university_scope
from app.models import College, ExamCentre
from app.tenancy import resolve_university_db

router = APIRouter(tags=["exam-centres"])


class ExamCentreIn(BaseModel):
    code: str
    name: str
    college_id: int | None = None


class ExamCentreOut(ExamCentreIn):
    id: int

    model_config = ConfigDict(from_attributes=True)


@router.get("/exam-centres", response_model=list[ExamCentreOut])
def list_exam_centres(university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        return db.query(ExamCentre).all()
    finally:
        db.close()


@router.post(
    "/exam-centres",
    response_model=ExamCentreOut,
    status_code=201,
    dependencies=[Depends(require_permission("masters.write"))],
)
def create_exam_centre(body: ExamCentreIn, university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        if body.college_id is not None and db.get(College, body.college_id) is None:
            raise HTTPException(status_code=404, detail="College not found")
        centre = ExamCentre(code=body.code, name=body.name, college_id=body.college_id)
        db.add(centre)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="Exam centre code already exists")
        db.refresh(centre)
        return centre
    finally:
        db.close()
