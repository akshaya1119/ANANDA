import uuid
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import AliasChoices, BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Users
from app.security import create_access_token

router = APIRouter(prefix="/api/auth", tags=["Auth"])


class LoginRequest(BaseModel):
    UserName: str = Field(default="", validation_alias=AliasChoices("UserName", "userName", "username"))
    Password: str = Field(default="", validation_alias=AliasChoices("Password", "password"))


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

    token = create_access_token(
        user_id=user.userid,
        username=user.username,
        full_name=user.fullname,
    )

    return {
        "Token": token,
        "User": {
            "UserId": user.userid,
            "UserName": user.username,
            "FullName": user.fullname,
            "Status": user.status,
        },
    }
