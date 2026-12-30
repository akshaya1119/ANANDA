from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import IntegrityError

from app.auth_client import require_permission, require_university_scope
from app.models import College
from app.tenancy import resolve_university_db

router = APIRouter(tags=["colleges"])


class CollegeIn(BaseModel):
    code: str
    name: str


class CollegeOut(CollegeIn):
    id: int
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


@router.get("/colleges", response_model=list[CollegeOut])
def list_colleges(university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        return db.query(College).all()
    finally:
        db.close()


@router.post(
    "/colleges",
    response_model=CollegeOut,
    status_code=201,
    dependencies=[Depends(require_permission("masters.write"))],
)
def create_college(body: CollegeIn, university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        college = College(code=body.code, name=body.name)
        db.add(college)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="College code already exists")
        db.refresh(college)
        return college
    finally:
        db.close()
