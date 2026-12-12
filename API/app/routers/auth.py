import uuid
from typing import Optional
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import AliasChoices, BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Users
from app.security import create_access_token, get_current_user, require_admin
from app.services.audit_service import log_project_audit

router = APIRouter(prefix="/api/auth", tags=["Auth"])


class LoginRequest(BaseModel):
    UserName: str = Field(default="", validation_alias=AliasChoices("UserName", "userName", "username"))
    Password: str = Field(default="", validation_alias=AliasChoices("Password", "password"))


class CreateUserRequest(BaseModel):
    FullName: str = Field(validation_alias=AliasChoices("FullName", "fullName", "fullname"))
    UserName: str = Field(validation_alias=AliasChoices("UserName", "userName", "username"))
    Password: str = Field(validation_alias=AliasChoices("Password", "password"))
    Role: str = Field(default="operator", validation_alias=AliasChoices("Role", "role"))
    Status: bool = Field(default=True, validation_alias=AliasChoices("Status", "status"))


class UpdateUserRequest(BaseModel):
    FullName: Optional[str] = Field(default=None, validation_alias=AliasChoices("FullName", "fullName", "fullname"))
    Password: Optional[str] = Field(default=None, validation_alias=AliasChoices("Password", "password"))
    Role: Optional[str] = Field(default=None, validation_alias=AliasChoices("Role", "role"))
    Status: Optional[bool] = Field(default=None, validation_alias=AliasChoices("Status", "status"))


@router.post("/login")
def login(request: LoginRequest, db: Session = Depends(get_db)):
    if not request.UserName or not request.Password:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"Message": "Username and Password are required."},
        )

    # Seed default admin if the users table is empty (matching C# AuthController behavior)
    if db.query(Users).count() == 0:
        default_admin = Users(
            userid=str(uuid.uuid4()),
            fullname="System Administrator",
            username="admin",
            password="Admin@123",
            role="admin",
            status=True,
        )
        db.add(default_admin)
        db.commit()

    user = (
        db.query(Users)
        .filter(func.lower(Users.username) == request.UserName.strip().lower())
        .first()
    )

    if user is None or user.password != request.Password:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"Message": "Invalid username or password."},
        )

    if not user.status:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"Message": "This account is inactive. Please contact your administrator."},
        )

    effective_role = (
        "admin"
        if (user.username.strip().lower() == "akmish" or (user.role or "").strip().lower() == "admin")
        else "operator"
    )

    token = create_access_token(
        user_id=user.userid,
        username=user.username,
        full_name=user.fullname,
        role=effective_role,
    )

    return {
        "Token": token,
        "User": {
            "UserId": user.userid,
            "UserName": user.username,
            "FullName": user.fullname,
            "Role": effective_role,
            "Status": user.status,
        },
    }


@router.get("/me")
def get_me(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    uid = current_user.get("nameid")
    uname = (current_user.get("unique_name") or "").strip().lower()
    u = db.query(Users).filter(Users.userid == uid).first() if uid else None
    if uname == "akmish":
        role = "admin"
    elif u and u.role:
        role = u.role.strip().lower()
    else:
        role = (current_user.get("role") or "operator").strip().lower()
    return {
        "UserId": uid,
        "UserName": current_user.get("unique_name"),
        "FullName": current_user.get("FullName"),
        "Role": role,
    }


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_admin),
):
    users = db.query(Users).order_by(Users.username.asc()).all()
    return {"Users": [u.to_dict() for u in users]}


@router.post("/users")
def create_user(
    req: CreateUserRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_admin),
):
    username = req.UserName.strip()
    if not username or not req.Password or not req.FullName.strip():
        return JSONResponse(status_code=400, content={"Message": "FullName, UserName, and Password are required."})

    exists = db.query(Users).filter(func.lower(Users.username) == username.lower()).first()
    if exists:
        return JSONResponse(status_code=409, content={"Message": f"User '{username}' already exists."})

    role = req.Role.strip().lower()
    if role not in {"admin", "operator"}:
        return JSONResponse(status_code=400, content={"Message": "Role must be 'admin' or 'operator'."})

    u = Users(
        userid=str(uuid.uuid4()),
        fullname=req.FullName.strip(),
        username=username,
        password=req.Password,
        role=role,
        status=req.Status,
    )
    db.add(u)
    log_project_audit(
        db,
        project_id=None,
        operation="CREATE_USER",
        module="ACCESS_CONTROL",
        entity_id=username,
        performed_by=current_user.get("unique_name"),
        updated_value={"UserName": username, "Role": role},
    )
    db.commit()
    db.refresh(u)
    return {"User": u.to_dict(), "Message": "User created successfully."}


@router.put("/users/{user_id}")
def update_user(
    user_id: str,
    req: UpdateUserRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_admin),
):
    u = db.query(Users).filter(Users.userid == user_id).first()
    if not u:
        return JSONResponse(status_code=404, content={"Message": "User not found."})

    if req.FullName is not None and req.FullName.strip():
        u.fullname = req.FullName.strip()
    if req.Password is not None and req.Password:
        u.password = req.Password
    if req.Role is not None:
        role = req.Role.strip().lower()
        if role not in {"admin", "operator"}:
            return JSONResponse(status_code=400, content={"Message": "Role must be 'admin' or 'operator'."})
        u.role = role
    if req.Status is not None:
        u.status = req.Status

    log_project_audit(
        db,
        project_id=None,
        operation="UPDATE_USER",
        module="ACCESS_CONTROL",
        entity_id=u.username,
        performed_by=current_user.get("unique_name"),
        updated_value={"UserName": u.username, "Role": u.role, "Status": u.status},
    )
    db.commit()
    db.refresh(u)
    return {"User": u.to_dict(), "Message": "User updated successfully."}
