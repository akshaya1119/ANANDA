import httpx
from fastapi import Header, HTTPException, Depends

from app.config import get_settings

# shortcut: static copy of Identity's role->permission bindings, replace when tokens carry permissions
ROLE_PERMISSIONS = {
    "admin": {"masters.write"},
    "operator": {"masters.write"},
}


async def validate_token(token: str) -> dict | None:
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                f"{settings.IDENTITY_SERVICE_BASE_URL}/auth/validate",
                json={"token": token},
            )
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Identity service unavailable")

    if response.status_code != 200:
        raise HTTPException(status_code=503, detail="Identity service unavailable")

    body = response.json()
    if not body.get("valid"):
        return None
    return body.get("claims")


async def get_current_claims(authorization: str = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid or missing credentials")

    token = authorization.removeprefix("Bearer ")
    claims = await validate_token(token)
    if claims is None:
        raise HTTPException(status_code=401, detail="Invalid or missing credentials")
    return claims


async def require_university_scope(claims: dict = Depends(get_current_claims)) -> str:
    university_id = claims.get("university_id")
    if not university_id:
        raise HTTPException(status_code=403, detail="Token is not scoped to a university")
    return university_id


def require_permission(permission: str):
    async def check(claims: dict = Depends(get_current_claims)) -> None:
        if permission not in ROLE_PERMISSIONS.get(claims.get("role"), ()):
            raise HTTPException(status_code=403, detail=f"Permission '{permission}' required")

    return check
