from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import RolePermission


class DuplicateBindingError(Exception):
    pass


def bind_permission_to_role(db: Session, role_id: int, permission_id: int) -> RolePermission:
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
