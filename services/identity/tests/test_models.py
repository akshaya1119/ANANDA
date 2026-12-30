import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Permission, Role, RolePermission


def test_role_permission_uniqueness_enforced(db_session):
    role = Role(name="operator", description="Operator")
    perm = Permission(code="masters.read", description="Read masters data")
    db_session.add_all([role, perm])
    db_session.flush()
    db_session.add(RolePermission(role_id=role.id, permission_id=perm.id))
    db_session.commit()
    db_session.add(RolePermission(role_id=role.id, permission_id=perm.id))
    with pytest.raises(IntegrityError):
        db_session.commit()
