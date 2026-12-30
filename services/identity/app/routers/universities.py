from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import University
from app.schemas import UniversityCreate, UniversityOut

router = APIRouter(tags=["universities"])


@router.get("/universities", response_model=list[UniversityOut])
def list_universities(db: Session = Depends(get_db)) -> list[University]:
    return db.query(University).all()


@router.post("/universities", response_model=UniversityOut, status_code=status.HTTP_201_CREATED)
def create_university(body: UniversityCreate, db: Session = Depends(get_db)) -> University:
    university = University(code=body.code, name=body.name, is_active=body.is_active)
    db.add(university)
    db.commit()
    db.refresh(university)
    return university
