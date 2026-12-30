from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_admin_role
from app.models import Permission, Role, UserUniversityRole
from app.schemas import (
    PermissionCreate,
    PermissionOut,
    RoleCreate,
    RoleOut,
    UserUniversityRoleCreate,
    UserUniversityRoleOut,
)
from app.services import rbac_service

router = APIRouter(tags=["rbac"], dependencies=[Depends(require_admin_role)])


@router.get("/roles", response_model=list[RoleOut])
def list_roles(db: Session = Depends(get_db)) -> list[Role]:
    return db.query(Role).all()


@router.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED)
def create_role(body: RoleCreate, db: Session = Depends(get_db)) -> Role:
    role = Role(name=body.name, description=body.description)
    db.add(role)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Role name already exists")
    db.refresh(role)
    return role


@router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(db: Session = Depends(get_db)) -> list[Permission]:
    return db.query(Permission).all()


@router.post("/permissions", response_model=PermissionOut, status_code=status.HTTP_201_CREATED)
def create_permission(body: PermissionCreate, db: Session = Depends(get_db)) -> Permission:
    permission = Permission(code=body.code, description=body.description)
    db.add(permission)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Permission code already exists")
    db.refresh(permission)
    return permission


@router.post("/roles/{role_id}/permissions/{permission_id}", status_code=status.HTTP_201_CREATED)
def bind_permission(role_id: int, permission_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        rbac_service.bind_permission_to_role(db, role_id, permission_id)
    except rbac_service.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except rbac_service.DuplicateBindingError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Binding already exists")
    return {"role_id": role_id, "permission_id": permission_id}


@router.post(
    "/users/{user_id}/university-roles",
    response_model=UserUniversityRoleOut,
    status_code=status.HTTP_201_CREATED,
)
def bind_user_university_role(
    user_id: int, body: UserUniversityRoleCreate, db: Session = Depends(get_db)
) -> UserUniversityRole:
    try:
        return rbac_service.bind_user_to_university_role(
            db, user_id, body.university_id, body.role_id
        )
    except rbac_service.NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except rbac_service.DuplicateBindingError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Binding already exists")
