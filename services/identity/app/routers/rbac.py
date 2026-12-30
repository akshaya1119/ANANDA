from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Permission, Role
from app.schemas import PermissionCreate, PermissionOut, RoleCreate, RoleOut
from app.services import rbac_service

router = APIRouter(tags=["rbac"])


@router.get("/roles", response_model=list[RoleOut])
def list_roles(db: Session = Depends(get_db)) -> list[Role]:
    return db.query(Role).all()


@router.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED)
def create_role(body: RoleCreate, db: Session = Depends(get_db)) -> Role:
    role = Role(name=body.name, description=body.description)
    db.add(role)
    db.commit()
    db.refresh(role)
    return role


@router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(db: Session = Depends(get_db)) -> list[Permission]:
    return db.query(Permission).all()


@router.post("/permissions", response_model=PermissionOut, status_code=status.HTTP_201_CREATED)
def create_permission(body: PermissionCreate, db: Session = Depends(get_db)) -> Permission:
    permission = Permission(code=body.code, description=body.description)
    db.add(permission)
    db.commit()
    db.refresh(permission)
    return permission


@router.post("/roles/{role_id}/permissions/{permission_id}", status_code=status.HTTP_201_CREATED)
def bind_permission(role_id: int, permission_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        rbac_service.bind_permission_to_role(db, role_id, permission_id)
    except rbac_service.DuplicateBindingError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Binding already exists")
    return {"role_id": role_id, "permission_id": permission_id}
