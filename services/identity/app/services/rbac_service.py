from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Permission, Role, RolePermission, University, User, UserUniversityRole


class DuplicateBindingError(Exception):
    pass


class NotFoundError(Exception):
    pass


def _require_exists(db: Session, model, entity_id: int) -> None:
    if db.get(model, entity_id) is None:
        raise NotFoundError(f"{model.__name__} {entity_id} not found")


def bind_permission_to_role(db: Session, role_id: int, permission_id: int) -> RolePermission:
    _require_exists(db, Role, role_id)
    _require_exists(db, Permission, permission_id)
    binding = RolePermission(role_id=role_id, permission_id=permission_id)
    db.add(binding)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DuplicateBindingError(
            f"permission {permission_id} already bound to role {role_id}"
        )
    db.refresh(binding)
    return binding


def bind_user_to_university_role(
    db: Session, user_id: int, university_id: int, role_id: int
) -> UserUniversityRole:
    _require_exists(db, User, user_id)
    _require_exists(db, University, university_id)
    _require_exists(db, Role, role_id)
    binding = UserUniversityRole(user_id=user_id, university_id=university_id, role_id=role_id)
    db.add(binding)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DuplicateBindingError(
            f"user {user_id} already has role {role_id} at university {university_id}"
        )
    db.refresh(binding)
    return binding
