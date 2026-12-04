from datetime import datetime, timezone
from fastapi import APIRouter

router = APIRouter(prefix="/api/health", tags=["Health"])


@router.get("")
@router.get("/")
def get_health():
    return {
        "Status": "Healthy",
        "Service": "ANANDA Admin Portal API (Python + PostgreSQL)",
        "Timestamp": datetime.now(timezone.utc).isoformat(),
        "Version": "2.0.0",
    }
