from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_admin_role
from app.models import University
from app.schemas import UniversityCreate, UniversityOut

router = APIRouter(tags=["universities"], dependencies=[Depends(require_admin_role)])


@router.get("/universities", response_model=list[UniversityOut])
def list_universities(db: Session = Depends(get_db)) -> list[University]:
    return db.query(University).all()


@router.post("/universities", response_model=UniversityOut, status_code=status.HTTP_201_CREATED)
def create_university(body: UniversityCreate, db: Session = Depends(get_db)) -> University:
    university = University(code=body.code, name=body.name, is_active=body.is_active)
    db.add(university)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="University code already exists")
    db.refresh(university)
    return university
