from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import IntegrityError

from app.auth_client import require_permission, require_university_scope
from app.models import Subject
from app.tenancy import resolve_university_db

router = APIRouter(tags=["subjects"])


class SubjectIn(BaseModel):
    code: str
    name: str


class SubjectOut(SubjectIn):
    id: int

    model_config = ConfigDict(from_attributes=True)


@router.get("/subjects", response_model=list[SubjectOut])
def list_subjects(university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        return db.query(Subject).all()
    finally:
        db.close()


@router.post(
    "/subjects",
    response_model=SubjectOut,
    status_code=201,
    dependencies=[Depends(require_permission("masters.write"))],
)
def create_subject(body: SubjectIn, university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        subject = Subject(code=body.code, name=body.name)
        db.add(subject)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="Subject code already exists")
        db.refresh(subject)
        return subject
    finally:
        db.close()
