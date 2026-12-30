from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import IntegrityError

from app.auth_client import require_permission, require_university_scope
from app.models import Category
from app.tenancy import resolve_university_db

router = APIRouter(tags=["categories"])


class CategoryIn(BaseModel):
    code: str
    name: str


class CategoryOut(CategoryIn):
    id: int

    model_config = ConfigDict(from_attributes=True)


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        return db.query(Category).all()
    finally:
        db.close()


@router.post(
    "/categories",
    response_model=CategoryOut,
    status_code=201,
    dependencies=[Depends(require_permission("masters.write"))],
)
def create_category(body: CategoryIn, university_code: str = Depends(require_university_scope)):
    db = resolve_university_db(university_code)
    try:
        category = Category(code=body.code, name=body.name)
        db.add(category)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="Category code already exists")
        db.refresh(category)
        return category
    finally:
        db.close()
