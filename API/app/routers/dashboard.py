from fastapi import APIRouter, Depends
from app.security import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
@router.get("/")
def get_dashboard_status(current_user: dict = Depends(get_current_user)):
    return {
        "Status": "Active",
        "User": current_user.get("unique_name"),
    }
