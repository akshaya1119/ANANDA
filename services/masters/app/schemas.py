from pydantic import BaseModel


class ValidateRequest(BaseModel):
    token: str


class ValidateResponse(BaseModel):
    valid: bool
    claims: dict | None = None
