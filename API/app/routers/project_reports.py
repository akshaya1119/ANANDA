from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import AliasChoices, BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_user
from app.services import reports_service

router = APIRouter(prefix="/api/projects/{project_id}", tags=["ProjectReportsAndAudit"])


class ResolveExceptionDto(BaseModel):
    Status: str = Field(default="RESOLVED", validation_alias=AliasChoices("Status", "status"))
    ResolutionNotes: Optional[str] = Field(default=None, validation_alias=AliasChoices("ResolutionNotes", "resolutionNotes"))


def _handle_err(exc: Exception) -> JSONResponse:
    if isinstance(exc, LookupError):
        return JSONResponse(status_code=404, content={"Message": str(exc)})
    if isinstance(exc, PermissionError):
        return JSONResponse(status_code=403, content={"Message": str(exc)})
    if isinstance(exc, ValueError):
        return JSONResponse(status_code=400, content={"Message": str(exc)})
    return JSONResponse(status_code=500, content={"Message": f"Internal error: {exc}"})


@router.get("/reports/overview")
def overview_report(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return reports_service.get_project_overview_report(db, project_id)
    except Exception as exc:
        return _handle_err(exc)


@router.get("/reports/omr")
def omr_report(
    project_id: int,
    paperCode: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"Allocations": reports_service.get_omr_allocation_report(db, project_id, paper_code=paperCode)}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/reports/images")
def image_reports(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return reports_service.get_image_processing_reports(db, project_id)
    except Exception as exc:
        return _handle_err(exc)


@router.get("/exceptions")
def list_exceptions(
    project_id: int,
    stage: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"Exceptions": reports_service.list_exceptions(db, project_id, stage=stage, status_filter=status)}
    except Exception as exc:
        return _handle_err(exc)


@router.patch("/exceptions/{exception_id}")
def update_exception(
    project_id: int,
    exception_id: int,
    dto: ResolveExceptionDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        exc = reports_service.resolve_exception(
            db,
            project_id,
            exception_id,
            status=dto.Status,
            resolution_notes=dto.ResolutionNotes,
            performed_by=current_user.get("unique_name"),
        )
        return {"Exception": exc, "Message": "Exception updated."}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/audit-logs")
def project_audit_logs(
    project_id: int,
    module: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return reports_service.list_project_audit_logs(
            db, project_id, module=module, page=page, page_size=pageSize
        )
    except Exception as exc:
        return _handle_err(exc)
