import json
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import JSONResponse
from pydantic import AliasChoices, BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import BarcodeRecord
from app.security import get_current_user
from app.services import image_correction_service
from app.services.dat_decoder import get_dat_extraction_presets, resolve_dat_format
from app.services.project_service import get_project_or_404

router = APIRouter(prefix="/api/projects/{project_id}", tags=["ProjectBarcodesAndImages"])


class ProcessImagesDto(BaseModel):
    SourceFolder: str = Field(validation_alias=AliasChoices("SourceFolder", "sourceFolder"))
    OutputFolder: Optional[str] = Field(default=None, validation_alias=AliasChoices("OutputFolder", "outputFolder"))
    NotFoundFolder: Optional[str] = Field(default=None, validation_alias=AliasChoices("NotFoundFolder", "notFoundFolder"))
    DuplicateFolder: Optional[str] = Field(default=None, validation_alias=AliasChoices("DuplicateFolder", "duplicateFolder"))
    ExceptionFolder: Optional[str] = Field(default=None, validation_alias=AliasChoices("ExceptionFolder", "exceptionFolder"))


def _handle_err(exc: Exception) -> JSONResponse:
    if isinstance(exc, LookupError):
        return JSONResponse(status_code=404, content={"Message": str(exc)})
    if isinstance(exc, PermissionError):
        return JSONResponse(status_code=403, content={"Message": str(exc)})
    if isinstance(exc, (ValueError, FileNotFoundError)):
        return JSONResponse(status_code=400, content={"Message": str(exc)})
    return JSONResponse(status_code=500, content={"Message": f"Internal error: {exc}"})


@router.get("/barcodes/dat-formats")
def list_dat_extraction_formats(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        proj = get_project_or_404(db, project_id)
        cfg = proj.configuration
        return {
            "Presets": get_dat_extraction_presets(),
            "ProjectDefault": resolve_dat_format(cfg.dat_format_config).to_dict(),
        }
    except Exception as exc:
        return _handle_err(exc)


@router.post("/barcodes/preview-dat")
async def preview_dat_file(
    project_id: int,
    file: UploadFile = File(...),
    formatConfig: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        raw_bytes = await file.read()
        fmt_override: Optional[Dict[str, Any]] = None
        if formatConfig and formatConfig.strip():
            fmt_override = json.loads(formatConfig)
        return image_correction_service.preview_barcode_dat_file(
            db,
            project_id,
            raw_bytes,
            file.filename or "upload.dat",
            format_override=fmt_override,
        )
    except Exception as exc:
        return _handle_err(exc)


@router.post("/barcodes/import-dat")
async def import_dat_file(
    project_id: int,
    file: UploadFile = File(...),
    formatConfig: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        raw_bytes = await file.read()
        fmt_override: Optional[Dict[str, Any]] = None
        if formatConfig and formatConfig.strip():
            fmt_override = json.loads(formatConfig)
        return image_correction_service.import_barcode_dat_file(
            db,
            project_id,
            raw_bytes,
            file.filename or "upload.dat",
            format_override=fmt_override,
            performed_by=current_user.get("unique_name"),
        )
    except Exception as exc:
        return _handle_err(exc)


@router.get("/barcodes")
def list_project_barcodes(
    project_id: int,
    paperCode: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        get_project_or_404(db, project_id)
        query = db.query(BarcodeRecord).filter(BarcodeRecord.project_id == project_id)
        if paperCode and paperCode.strip():
            query = query.filter(BarcodeRecord.paper_code == paperCode.strip())
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    BarcodeRecord.barcode.ilike(term),
                    BarcodeRecord.copy_code.ilike(term),
                    BarcodeRecord.rollno.ilike(term),
                    BarcodeRecord.paper_code.ilike(term),
                )
            )
        total = query.count()
        items = (
            query.order_by(BarcodeRecord.id.desc())
            .offset((page - 1) * pageSize)
            .limit(pageSize)
            .all()
        )
        return {
            "Total": total,
            "Page": page,
            "PageSize": pageSize,
            "Items": [i.to_dict() for i in items],
        }
    except Exception as exc:
        return _handle_err(exc)


@router.post("/images/process")
def process_images(
    project_id: int,
    dto: ProcessImagesDto,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    try:
        return image_correction_service.process_flap_image_correction(
            db,
            project_id,
            source_folder=dto.SourceFolder,
            output_folder=dto.OutputFolder,
            not_found_folder=dto.NotFoundFolder,
            duplicate_folder=dto.DuplicateFolder,
            exception_folder=dto.ExceptionFolder,
            performed_by=current_user.get("unique_name"),
        )
    except Exception as exc:
        return _handle_err(exc)
