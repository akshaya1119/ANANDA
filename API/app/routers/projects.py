from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import AliasChoices, BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import get_current_user, require_admin
from app.services import project_service

router = APIRouter(prefix="/api/projects", tags=["Projects"])


class CreateProjectDto(BaseModel):
    ProjectName: str = Field(validation_alias=AliasChoices("ProjectName", "projectName", "project_name"))
    ExamName: str = Field(validation_alias=AliasChoices("ExamName", "examName", "exam_name"))
    ExamSession: str = Field(validation_alias=AliasChoices("ExamSession", "examSession", "exam_session"))
    Description: Optional[str] = Field(default=None, validation_alias=AliasChoices("Description", "description"))
    Status: str = Field(default="ACTIVE", validation_alias=AliasChoices("Status", "status"))
    WorkflowType: str = Field(default="STANDARD_COPY_CODING", validation_alias=AliasChoices("WorkflowType", "workflowType", "workflow_type"))


class UpdateProjectDto(BaseModel):
    ProjectName: Optional[str] = Field(default=None, validation_alias=AliasChoices("ProjectName", "projectName", "project_name"))
    ExamName: Optional[str] = Field(default=None, validation_alias=AliasChoices("ExamName", "examName", "exam_name"))
    ExamSession: Optional[str] = Field(default=None, validation_alias=AliasChoices("ExamSession", "examSession", "exam_session"))
    Description: Optional[str] = Field(default=None, validation_alias=AliasChoices("Description", "description"))
    Status: Optional[str] = Field(default=None, validation_alias=AliasChoices("Status", "status"))


class UpdateConfigDto(BaseModel):
    WorkflowType: Optional[str] = Field(default=None, validation_alias=AliasChoices("WorkflowType", "workflowType"))
    EnableCopyReceiving: Optional[bool] = Field(default=None, validation_alias=AliasChoices("EnableCopyReceiving", "enableCopyReceiving"))
    EnableCopyCoding: Optional[bool] = Field(default=None, validation_alias=AliasChoices("EnableCopyCoding", "enableCopyCoding"))
    EnableBarcodeImport: Optional[bool] = Field(default=None, validation_alias=AliasChoices("EnableBarcodeImport", "enableBarcodeImport"))
    EnableRollNoCopyCoding: Optional[bool] = Field(default=None, validation_alias=AliasChoices("EnableRollNoCopyCoding", "enableRollNoCopyCoding"))
    EnableThreeFlap: Optional[bool] = Field(default=None, validation_alias=AliasChoices("EnableThreeFlap", "enableThreeFlap"))
    EnableOMRGeneration: Optional[bool] = Field(default=None, validation_alias=AliasChoices("EnableOMRGeneration", "enableOMRGeneration"))
    EnableImageCorrection: Optional[bool] = Field(default=None, validation_alias=AliasChoices("EnableImageCorrection", "enableImageCorrection"))
    PaperCodeDigits: Optional[int] = Field(default=None, validation_alias=AliasChoices("PaperCodeDigits", "paperCodeDigits"))
    SerialDigits: Optional[int] = Field(default=None, validation_alias=AliasChoices("SerialDigits", "serialDigits"))
    TotalCodeLength: Optional[int] = Field(default=None, validation_alias=AliasChoices("TotalCodeLength", "totalCodeLength"))
    RollNoSortOrder: Optional[List[str]] = Field(default=None, validation_alias=AliasChoices("RollNoSortOrder", "rollNoSortOrder"))
    DatFormatConfig: Optional[Dict[str, Any]] = Field(default=None, validation_alias=AliasChoices("DatFormatConfig", "datFormatConfig"))


class UpsertCentreDto(BaseModel):
    CentreId: str = Field(validation_alias=AliasChoices("CentreId", "centreId", "CENTRE_ID"))
    CentreName: str = Field(validation_alias=AliasChoices("CentreName", "centreName", "CENTRE_NAME"))
    City: Optional[str] = Field(default=None, validation_alias=AliasChoices("City", "city", "CITY"))
    CollegeId: Optional[str] = Field(default=None, validation_alias=AliasChoices("CollegeId", "collegeId", "COLLEGE_ID"))
    CollegeName: Optional[str] = Field(default=None, validation_alias=AliasChoices("CollegeName", "collegeName", "COLLEGE_NAME"))


class UpsertPaperDto(BaseModel):
    PapCode: str = Field(validation_alias=AliasChoices("PapCode", "papCode", "PAP_CODE"))
    PapName: str = Field(validation_alias=AliasChoices("PapName", "papName", "PAP_NAME"))
    CourseId: Optional[str] = Field(default=None, validation_alias=AliasChoices("CourseId", "courseId", "COURSE_ID"))
    CourseName: Optional[str] = Field(default=None, validation_alias=AliasChoices("CourseName", "courseName", "COURSE_NAME"))
    Semester: Optional[str] = Field(default=None, validation_alias=AliasChoices("Semester", "semester", "SEMESTER"))
    PapType: Optional[str] = Field(default="THEORY", validation_alias=AliasChoices("PapType", "papType", "PAP_TYPE"))
    MM: Optional[int] = Field(default=None, validation_alias=AliasChoices("MM", "mm"))
    PM: Optional[int] = Field(default=None, validation_alias=AliasChoices("PM", "pm"))


def _handle_err(exc: Exception) -> JSONResponse:
    if isinstance(exc, LookupError):
        return JSONResponse(status_code=404, content={"Message": str(exc)})
    if isinstance(exc, PermissionError):
        return JSONResponse(status_code=403, content={"Message": str(exc)})
    if isinstance(exc, ValueError):
        return JSONResponse(status_code=400, content={"Message": str(exc)})
    return JSONResponse(status_code=500, content={"Message": f"Internal error: {exc}"})


@router.get("")
@router.get("/")
def get_projects(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return {"Projects": project_service.list_projects(db, status_filter=status)}


@router.post("")
@router.post("/")
def create_project(
    dto: CreateProjectDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_admin),
):
    try:
        proj = project_service.create_project(
            db,
            project_name=dto.ProjectName,
            exam_name=dto.ExamName,
            exam_session=dto.ExamSession,
            description=dto.Description,
            status=dto.Status,
            workflow_type=dto.WorkflowType,
            performed_by=current_user.get("unique_name"),
        )
        return {"Project": proj, "Message": "Project created successfully."}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/{project_id}")
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"Project": project_service.get_project_or_404(db, project_id).to_dict()}
    except Exception as exc:
        return _handle_err(exc)


@router.put("/{project_id}")
def update_project(
    project_id: int,
    dto: UpdateProjectDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_admin),
):
    try:
        proj = project_service.update_project(
            db,
            project_id,
            project_name=dto.ProjectName,
            exam_name=dto.ExamName,
            exam_session=dto.ExamSession,
            description=dto.Description,
            status=dto.Status,
            performed_by=current_user.get("unique_name"),
        )
        return {"Project": proj, "Message": "Project updated successfully."}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/{project_id}/config")
def get_project_config(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        proj = project_service.get_project_or_404(db, project_id)
        return {"Configuration": proj.configuration.to_dict()}
    except Exception as exc:
        return _handle_err(exc)


@router.put("/{project_id}/config")
def update_project_config(
    project_id: int,
    dto: UpdateConfigDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_admin),
):
    try:
        payload = {k: v for k, v in dto.model_dump().items() if v is not None}
        cfg = project_service.update_project_configuration(
            db,
            project_id,
            payload,
            performed_by=current_user.get("unique_name"),
        )
        return {"Configuration": cfg, "Message": "Project configuration saved successfully."}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/{project_id}/centres")
def list_centres(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"Centres": project_service.get_project_centres(db, project_id)}
    except Exception as exc:
        return _handle_err(exc)


@router.post("/{project_id}/centres")
def add_centre(
    project_id: int,
    dto: UpsertCentreDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_admin),
):
    try:
        rec = project_service.add_project_centre(
            db,
            project_id,
            centre_id=dto.CentreId,
            centre_name=dto.CentreName,
            city=dto.City,
            college_id=dto.CollegeId,
            college_name=dto.CollegeName,
            performed_by=current_user.get("unique_name"),
        )
        return {"Centre": rec, "Message": "Centre saved for project."}
    except Exception as exc:
        return _handle_err(exc)


@router.get("/{project_id}/papers")
def list_papers(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return {"Papers": project_service.get_project_papers(db, project_id)}
    except Exception as exc:
        return _handle_err(exc)


@router.post("/{project_id}/papers")
def add_paper(
    project_id: int,
    dto: UpsertPaperDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(require_admin),
):
    try:
        rec = project_service.add_project_paper(
            db,
            project_id,
            pap_code=dto.PapCode,
            pap_name=dto.PapName,
            course_id=dto.CourseId,
            course_name=dto.CourseName,
            semester=dto.Semester,
            pap_type=dto.PapType,
            mm=dto.MM,
            pm=dto.PM,
            performed_by=current_user.get("unique_name"),
        )
        return {"Paper": rec, "Message": "Paper saved for project."}
    except Exception as exc:
        return _handle_err(exc)
