from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ValidateRequest(BaseModel):
    token: str


class ValidateResponse(BaseModel):
    valid: bool
    claims: dict | None = None


class UniversityCreate(BaseModel):
    code: str
    name: str
    is_active: bool = True


class UniversityOut(BaseModel):
    id: int
    code: str
    name: str
    is_active: bool

    model_config = {"from_attributes": True}


class RoleCreate(BaseModel):
    name: str
    description: str | None = None


class RoleOut(BaseModel):
    id: int
    name: str
    description: str | None = None

    model_config = {"from_attributes": True}


class PermissionCreate(BaseModel):
    code: str
    description: str | None = None


class PermissionOut(BaseModel):
    id: int
    code: str
    description: str | None = None

    model_config = {"from_attributes": True}


class UserUniversityRoleCreate(BaseModel):
    university_id: int
    role_id: int


class UserUniversityRoleOut(BaseModel):
    id: int
    user_id: int
    university_id: int
    role_id: int

    model_config = {"from_attributes": True}
