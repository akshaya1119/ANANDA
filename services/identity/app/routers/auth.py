import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import LoginRequest, TokenResponse, ValidateRequest, ValidateResponse
from app.security import create_access_token, decode_access_token
from app.services import auth_service

router = APIRouter(tags=["auth"])


@router.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = auth_service.authenticate(db, body.username, body.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    role = auth_service.resolve_role_for_university(db, user.id, None)
    token = create_access_token(
        user_id=str(user.id),
        username=user.username,
        full_name=user.full_name,
        role=role,
        university_id=None,
    )
    return TokenResponse(access_token=token)


@router.post("/auth/validate", response_model=ValidateResponse)
def validate(body: ValidateRequest) -> ValidateResponse:
    try:
        claims = decode_access_token(body.token)
    except jwt.PyJWTError:
        return ValidateResponse(valid=False, claims=None)
    return ValidateResponse(valid=True, claims=claims)
