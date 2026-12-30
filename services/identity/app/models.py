from sqlalchemy import (
    Boolean,
    Column,
    ForeignKey,
    Integer,
    Unicode,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mssql import DATETIME2
from sqlalchemy.orm import relationship

from app.database import Base


class University(Base):
    __tablename__ = "universities"

    id = Column(Integer, primary_key=True)
    code = Column(Unicode(20), unique=True, nullable=False)
    name = Column(Unicode(200), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DATETIME2, nullable=False, server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(Unicode(100), unique=True, nullable=False)
    password_hash = Column(Unicode(255), nullable=False)
    full_name = Column(Unicode(200), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DATETIME2, nullable=False, server_default=func.now())


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True)
    name = Column(Unicode(100), unique=True, nullable=False)
    description = Column(Unicode(500), nullable=True)


class Permission(Base):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True)
    code = Column(Unicode(100), unique=True, nullable=False)
    description = Column(Unicode(500), nullable=True)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),)

    id = Column(Integer, primary_key=True)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    permission_id = Column(Integer, ForeignKey("permissions.id"), nullable=False)

    role = relationship("Role")
    permission = relationship("Permission")


class UserUniversityRole(Base):
    __tablename__ = "user_university_roles"
    __table_args__ = (
        UniqueConstraint("user_id", "university_id", "role_id", name="uq_user_university_role"),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    university_id = Column(Integer, ForeignKey("universities.id"), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)

    user = relationship("User")
    university = relationship("University")
    role = relationship("Role")
