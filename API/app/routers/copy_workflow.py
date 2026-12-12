from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import AliasChoices, BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_user
from app.services import copy_coding_service, copy_receiving_service

router = APIRouter(prefix="/api/projects/{project_id}", tags=["ProjectCopyWorkflow"])


class CreateReceivingDto(BaseModel):
    CenterCode: str = Field(validation_alias=AliasChoices("CenterCode", "centerCode", "CENTER_CODE"))
    PaperCode: str = Field(validation_alias=AliasChoices("PaperCode", "paperCode", "PAPER_CODE"))
    CopyCount: int = Field(validation_alias=AliasChoices("CopyCount", "copyCount", "COPY"))
    AbsentCount: int = Field(default=0, validation_alias=AliasChoices("AbsentCount", "absentCount", "ABSENT"))


class UpdateReceivingDto(BaseModel):
    CopyCount: int = Field(validation_alias=AliasChoices("CopyCount", "copyCount", "COPY"))
    AbsentCount: int = Field(default=0, validation_alias=AliasChoices("AbsentCount", "absentCount", "ABSENT"))


class GenerateCopyCodingDto(BaseModel):
    PaperCode: str = Field(validation_alias=AliasChoices("PaperCode", "paperCode", "PAPER_CODE"))
    StartingOMRNo: Optional[str] = Field(default=None, validation_alias=AliasChoices("StartingOMRNo", "startingOMRNo"))
    CodingType: Optional[str] = Field(
        default="Award Sheet",
        validation_alias=AliasChoices("CodingType", "codingType", "CoadingType", "CD_TYPE"),
    )
    Preview: bool = Field(default=True, validation_alias=AliasChoices("Preview", "preview"))


class GenerateRollNoCopyCodingDto(BaseModel):
    PaperCode: Optional[str] = Field(default=None, validation_alias=AliasChoices("PaperCode", "paperCode"))
    StartingOMRMap: Optional[Dict[str, str]] = Field(default=None, validation_alias=AliasChoices("StartingOMRMap", "startingOMRMap"))
    DefaultStartingOMRNo: Optional[str] = Field(default=None, validation_alias=AliasChoices("DefaultStartingOMRNo", "defaultStartingOMRNo"))
    SortOrder: Optional[List[str]] = Field(default=None, validation_alias=AliasChoices("SortOrder", "sortOrder"))
    Preview: bool = Field(default=True, validation_alias=AliasChoices("Preview", "preview"))


def _handle_err(exc: Exception) -> JSONResponse:
    if isinstance(exc, LookupError):
        return JSONResponse(status_code=404, content={"Message": str(exc)})
    if isinstance(exc, PermissionError):
        return JSONResponse(status_code=403, content={"Message": str(exc)})
    if isinstance(exc, ValueError):
        return JSONResponse(status_code=400, content={"Message": str(exc)})
    return JSONResponse(status_code=500, content={"Message": f"Internal error: {exc}"})


@router.get("/copy-workflow/stats")
def copy_workflow_stats(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"Stats": copy_receiving_service.get_copy_workflow_stats(db, project_id)}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/copy-receiving/centres")
def receiving_centres(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"Centres": copy_receiving_service.get_receiving_centres(db, project_id)}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/copy-receiving/papers")
def receiving_papers(
    project_id: int,
    centerCode: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"Papers": copy_receiving_service.get_receiving_papers(db, project_id, center_code=centerCode)}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/copy-receiving")
def list_receiving(
    project_id: int,
    centerCode: Optional[str] = Query(default=None),
    paperCode: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        items = copy_receiving_service.list_copy_receiving(
            db, project_id, center_code=centerCode, paper_code=paperCode
        )
        return {"Records": items}
    except Exception as exc:
        return _handle_err(exc)


@router.post("/copy-receiving")
def create_receiving(
    project_id: int,
    dto: CreateReceivingDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        rec = copy_receiving_service.create_copy_receiving(
            db,
            project_id,
            center_code=dto.CenterCode,
            paper_code=dto.PaperCode,
            copy_count=dto.CopyCount,
            absent_count=dto.AbsentCount,
            performed_by=current_user.get("unique_name"),
        )
        return {"Record": rec, "Message": "Copy receiving record saved."}
    except Exception as exc:
        return _handle_err(exc)


@router.put("/copy-receiving/{record_id}")
def update_receiving(
    project_id: int,
    record_id: int,
    dto: UpdateReceivingDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        rec = copy_receiving_service.update_copy_receiving(
            db,
            project_id,
            record_id,
            copy_count=dto.CopyCount,
            absent_count=dto.AbsentCount,
            performed_by=current_user.get("unique_name"),
        )
        return {"Record": rec, "Message": "Copy receiving record updated."}
    except Exception as exc:
        return _handle_err(exc)


@router.delete("/copy-receiving/{record_id}")
def delete_receiving(
    project_id: int,
    record_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        copy_receiving_service.delete_copy_receiving(
            db, project_id, record_id, performed_by=current_user.get("unique_name")
        )
        return {"Message": "Copy receiving record deleted."}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/copy-receiving/summary")
def receiving_summary(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"Summary": copy_receiving_service.get_consolidated_summary(db, project_id)}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/copy-coding/next-omr")
def get_next_omr(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"NextOMRNo": copy_coding_service.get_next_omr_number(db, project_id)}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/copy-coding/award-sheets")
def get_award_sheets(
    project_id: int,
    omrFrom: str = Query(...),
    omrTo: Optional[str] = Query(default=None),
    codingType: Optional[str] = Query(default="Award Sheet"),
    paperCode: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return copy_coding_service.get_award_sheets_for_print(
            db,
            project_id,
            omr_from=omrFrom,
            omr_to=omrTo,
            coding_type=codingType,
            paper_code=paperCode,
        )
    except Exception as exc:
        return _handle_err(exc)


@router.post("/copy-coding/generate")
def generate_copy_coding(
    project_id: int,
    dto: GenerateCopyCodingDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return copy_coding_service.preview_or_generate_coded_copy_coding(
            db,
            project_id,
            paper_code=dto.PaperCode,
            starting_omr_no=dto.StartingOMRNo,
            coding_type=dto.CodingType,
            preview=dto.Preview,
            performed_by=current_user.get("unique_name"),
        )
    except Exception as exc:
        return _handle_err(exc)


@router.post("/copy-coding/rollno-generate")
def generate_rollno_copy_coding(
    project_id: int,
    dto: GenerateRollNoCopyCodingDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return copy_coding_service.preview_or_generate_rollno_copy_coding(
            db,
            project_id,
            paper_code=dto.PaperCode,
            starting_omr_map=dto.StartingOMRMap,
            default_starting_omr_no=dto.DefaultStartingOMRNo,
            sort_order=dto.SortOrder,
            preview=dto.Preview,
            performed_by=current_user.get("unique_name"),
        )
    except Exception as exc:
        return _handle_err(exc)


@router.get("/copy-coding")
def list_copy_coding(
    project_id: int,
    paperCode: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return copy_coding_service.list_copy_coding_records(
            db, project_id, paper_code=paperCode, search=search, page=page, page_size=pageSize
        )
    except Exception as exc:
        return _handle_err(exc)
