import os
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import AliasChoices, BaseModel, Field
from sqlalchemy import and_, case, func, or_
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import (
    BarcodeCorrectionLog,
    BarcodeLock,
    BarcodeRecord,
    CopyCoding,
    RegData,
)
from app.services.barcode_validation_service import (
    VALID_IMAGE_EXTENSIONS,
    BarcodeValidationService,
)

settings = get_settings()
router = APIRouter(prefix="/api/BarcodeCorrection", tags=["BarcodeCorrection"])


class ScanFolderRequest(BaseModel):
    FolderPath: str = Field(default="", validation_alias=AliasChoices("FolderPath", "folderPath"))
    Course: Optional[str] = Field(default=None, validation_alias=AliasChoices("Course", "course"))


class LockRequestDto(BaseModel):
    BarcodeId: int = Field(validation_alias=AliasChoices("BarcodeId", "barcodeId"))
    UserName: Optional[str] = Field(default="Operator", validation_alias=AliasChoices("UserName", "userName"))


class AssignBatchDto(BaseModel):
    Count: Optional[int] = Field(default=100, validation_alias=AliasChoices("Count", "count"))
    Course: Optional[str] = Field(default=None, validation_alias=AliasChoices("Course", "course"))
    Folder: Optional[str] = Field(default=None, validation_alias=AliasChoices("Folder", "folder"))
    ErrorType: Optional[str] = Field(default=None, validation_alias=AliasChoices("ErrorType", "errorType"))
    UserName: Optional[str] = Field(default="Operator", validation_alias=AliasChoices("UserName", "userName"))


class ReleaseBatchDto(BaseModel):
    UserName: Optional[str] = Field(default="Operator", validation_alias=AliasChoices("UserName", "userName"))


class SaveCorrectionDto(BaseModel):
    ID: int = Field(validation_alias=AliasChoices("ID", "id"))
    ROLLNO: Optional[str] = Field(default=None, validation_alias=AliasChoices("ROLLNO", "rollNo", "rollno"))
    PAPER_CODE: Optional[str] = Field(default=None, validation_alias=AliasChoices("PAPER_CODE", "paperCode", "paper_code"))
    COPY_CODE: Optional[str] = Field(default=None, validation_alias=AliasChoices("COPY_CODE", "copyCode", "copy_code"))
    BARCODE: Optional[str] = Field(default=None, validation_alias=AliasChoices("BARCODE", "barcode"))
    CRBY: Optional[str] = Field(default=None, validation_alias=AliasChoices("CRBY", "crby"))
    REMARKS: Optional[str] = Field(default=None, validation_alias=AliasChoices("REMARKS", "remarks"))


@router.post("/scan-folder")
def scan_folder(req: ScanFolderRequest, db: Session = Depends(get_db)):
    try:
        folder = req.FolderPath.strip() if req.FolderPath and req.FolderPath.strip() else settings.FLAP_IMAGES_BASE_PATH
        svc = BarcodeValidationService(db)
        return svc.scan_and_sync_flap_folder(folder, req.Course)
    except FileNotFoundError as fnf:
        return JSONResponse(status_code=400, content={"message": str(fnf)})
    except Exception as ex:
        return JSONResponse(status_code=500, content={"message": f"Error scanning folder: {ex}"})


@router.post("/run-validation")
def run_validation(
    course: Optional[str] = Query(default=None),
    folder: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    try:
        svc = BarcodeValidationService(db)
        return svc.run_validation_algorithm(course, folder)
    except Exception as ex:
        return JSONResponse(
            status_code=500,
            content={"message": "Validation algorithm execution failed", "error": str(ex)},
        )


@router.get("/discrepancy/{barcode_id}")
def get_discrepancy(barcode_id: int, db: Session = Depends(get_db)):
    svc = BarcodeValidationService(db)
    comp = svc.get_discrepancy_comparison(barcode_id)
    if comp is None:
        return JSONResponse(status_code=404, content={"message": "Barcode record not found."})
    return comp


@router.get("/stats")
def get_stats(
    course: Optional[str] = Query(default=None),
    folder: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(
        func.count(BarcodeRecord.id).label("total"),
        func.coalesce(
            func.sum(case((and_(BarcodeRecord.reg == "Y", BarcodeRecord.err.is_(None)), 1), else_=0)), 0
        ).label("valid"),
        func.coalesce(
            func.sum(case((and_(BarcodeRecord.er1 == "Y", BarcodeRecord.chk.is_(None)), 1), else_=0)), 0
        ).label("reg_errors"),
        func.coalesce(
            func.sum(case((and_(BarcodeRecord.er2 == "Y", BarcodeRecord.chk.is_(None)), 1), else_=0)), 0
        ).label("cc_errors"),
        func.coalesce(
            func.sum(case((and_(BarcodeRecord.err == "D", BarcodeRecord.chk.is_(None)), 1), else_=0)), 0
        ).label("duplicates"),
        func.coalesce(
            func.sum(case((BarcodeRecord.chk == "Y", 1), else_=0)), 0
        ).label("checked"),
        func.coalesce(
            func.sum(case((and_(BarcodeRecord.err.isnot(None), BarcodeRecord.chk.is_(None)), 1), else_=0)), 0
        ).label("pending"),
        func.coalesce(
            func.sum(case((or_(BarcodeRecord.img == "Y", BarcodeRecord.img_path.isnot(None)), 1), else_=0)), 0
        ).label("has_images"),
    )

    if course and course.strip():
        query = query.filter(BarcodeRecord.course == course.strip())
    if folder and folder.strip():
        query = query.filter(BarcodeRecord.folder == folder.strip())

    row = query.first()
    return {
        "Total": int(row.total) if row else 0,
        "Valid": int(row.valid) if row else 0,
        "RegErrors": int(row.reg_errors) if row else 0,
        "CopyCodingErrors": int(row.cc_errors) if row else 0,
        "Duplicates": int(row.duplicates) if row else 0,
        "Checked": int(row.checked) if row else 0,
        "PendingQueue": int(row.pending) if row else 0,
        "HasImages": int(row.has_images) if row else 0,
        "DefaultFolder": settings.FLAP_IMAGES_BASE_PATH,
    }


@router.get("/filters")
def get_filters(db: Session = Depends(get_db)):
    courses = [
        r[0]
        for r in db.query(BarcodeRecord.course)
        .filter(BarcodeRecord.course.isnot(None))
        .distinct()
        .order_by(BarcodeRecord.course)
        .all()
    ]
    folders = [
        r[0]
        for r in db.query(BarcodeRecord.folder)
        .filter(BarcodeRecord.folder.isnot(None))
        .distinct()
        .order_by(BarcodeRecord.folder)
        .all()
    ]
    return {
        "Courses": courses,
        "Folders": folders,
        "DefaultFolder": settings.FLAP_IMAGES_BASE_PATH,
    }


@router.get("/queue")
def get_correction_queue(
    course: Optional[str] = Query(default=None),
    folder: Optional[str] = Query(default=None),
    errorType: Optional[str] = Query(default=None),
    user: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    query = db.query(BarcodeRecord).filter(
        BarcodeRecord.chk.is_(None), BarcodeRecord.err.isnot(None)
    )

    if course and course.strip():
        query = query.filter(BarcodeRecord.course == course.strip())
    if folder and folder.strip():
        query = query.filter(BarcodeRecord.folder == folder.strip())

    et = (errorType or "").strip().upper()
    if et == "E":
        query = query.filter(BarcodeRecord.err == "E")
    elif et == "D":
        query = query.filter(BarcodeRecord.err == "D")
    elif et == "ER1":
        query = query.filter(BarcodeRecord.er1 == "Y")
    elif et == "ER2":
        query = query.filter(BarcodeRecord.er2 == "Y")

    clean_user = (user or "").strip()
    my_assigned_ids: List[int] = []
    if clean_user:
        my_assigned_ids = [
            r[0]
            for r in db.query(BarcodeLock.barcode_id)
            .filter(BarcodeLock.locked_by == clean_user, BarcodeLock.expires_at > now)
            .all()
        ]

    if my_assigned_ids:
        query = query.filter(BarcodeRecord.id.in_(my_assigned_ids))
    else:
        if clean_user:
            other_locked_ids = [
                r[0]
                for r in db.query(BarcodeLock.barcode_id)
                .filter(BarcodeLock.locked_by != clean_user, BarcodeLock.expires_at > now)
                .all()
            ]
        else:
            other_locked_ids = [
                r[0]
                for r in db.query(BarcodeLock.barcode_id)
                .filter(BarcodeLock.expires_at > now)
                .all()
            ]
        if other_locked_ids:
            query = query.filter(~BarcodeRecord.id.in_(other_locked_ids))

    total_items = query.count()
    items = (
        query.order_by(BarcodeRecord.id.asc())
        .offset((page - 1) * pageSize)
        .limit(pageSize)
        .all()
    )

    return {
        "Total": total_items,
        "TotalCount": total_items,
        "Page": page,
        "PageSize": pageSize,
        "Items": [item.to_dict() for item in items],
    }


@router.post("/acquire-lock")
def acquire_lock(dto: LockRequestDto, db: Session = Depends(get_db)):
    svc = BarcodeValidationService(db)
    success, message, locked_by, expires_at = svc.acquire_lock(
        dto.BarcodeId, dto.UserName or "Operator"
    )
    payload = {
        "success": success,
        "message": message,
        "lockedBy": locked_by,
        "expiresAt": expires_at.isoformat() if expires_at else None,
    }
    if not success:
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=payload)
    return payload


@router.post("/heartbeat-lock")
def heartbeat_lock(dto: LockRequestDto, db: Session = Depends(get_db)):
    svc = BarcodeValidationService(db)
    ok = svc.heartbeat_lock(dto.BarcodeId, dto.UserName or "Operator")
    return {"success": ok}


@router.post("/release-lock")
def release_lock(dto: LockRequestDto, db: Session = Depends(get_db)):
    svc = BarcodeValidationService(db)
    ok = svc.release_lock(dto.BarcodeId, dto.UserName or "Operator")
    return {"success": ok}


@router.get("/next-assignee")
def get_next_assignee(
    course: Optional[str] = Query(default=None),
    folder: Optional[str] = Query(default=None),
    errorType: Optional[str] = Query(default=None),
    user: Optional[str] = Query(default="Operator"),
    db: Session = Depends(get_db),
):
    svc = BarcodeValidationService(db)
    rec = svc.get_next_assignee_flap(course, folder, errorType, user or "Operator")
    if rec is None:
        return {"record": None, "message": "No pending discrepancy flaps available."}
    return {"record": rec.to_dict(), "message": "Next unassigned flap locked successfully."}


@router.post("/assign-batch")
def assign_batch(dto: AssignBatchDto, db: Session = Depends(get_db)):
    count = dto.Count if (dto.Count and dto.Count > 0) else 100
    svc = BarcodeValidationService(db)
    return svc.assign_batch(
        dto.Course,
        dto.Folder,
        dto.ErrorType,
        dto.UserName or "Operator",
        count,
    )


@router.post("/release-batch")
def release_batch(dto: ReleaseBatchDto, db: Session = Depends(get_db)):
    svc = BarcodeValidationService(db)
    released = svc.release_batch(dto.UserName or "Operator")
    return {
        "success": True,
        "releasedCount": released,
        "message": f"Released {released} unworked flaps back to the pool.",
    }


@router.get("/my-batch-status")
def get_my_batch_status(user: str = Query(...), db: Session = Depends(get_db)):
    if not user or not user.strip():
        return JSONResponse(status_code=400, content={"message": "User is required"})

    clean_user = user.strip()
    now = datetime.now(timezone.utc)

    assigned_ids = [
        r[0]
        for r in db.query(BarcodeLock.barcode_id)
        .filter(BarcodeLock.locked_by == clean_user, BarcodeLock.expires_at > now)
        .all()
    ]
    if not assigned_ids:
        return {"hasActiveBatch": False, "total": 0, "remaining": 0}

    unworked_count = (
        db.query(BarcodeRecord.id)
        .filter(BarcodeRecord.id.in_(assigned_ids), BarcodeRecord.chk.is_(None))
        .count()
    )
    return {
        "hasActiveBatch": True,
        "total": len(assigned_ids),
        "remaining": unworked_count,
        "firstId": min(assigned_ids),
        "lastId": max(assigned_ids),
    }


@router.get("/lookup-regdata")
def lookup_regdata(
    name: Optional[str] = Query(default=None),
    rollNo: Optional[str] = Query(default=None),
    regNo: Optional[str] = Query(default=None),
    paperCode: Optional[str] = Query(default=None),
    semester: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    clean_name = (name or "").strip()
    clean_roll = (rollNo or "").strip()
    clean_reg = (regNo or "").strip()
    clean_paper = (paperCode or "").strip()
    clean_sem = (semester or "").strip()

    if not any([clean_name, clean_roll, clean_reg, clean_paper, clean_sem]):
        return []

    query = db.query(RegData)

    if clean_roll:
        pattern = clean_roll if "%" in clean_roll else f"{clean_roll}%"
        query = query.filter(or_(RegData.rollno == clean_roll, RegData.rollno.ilike(pattern)))

    if clean_reg:
        pattern = clean_reg if "%" in clean_reg else f"{clean_reg}%"
        query = query.filter(or_(RegData.enroll_no == clean_reg, RegData.enroll_no.ilike(pattern)))

    if clean_paper:
        query = query.filter(or_(RegData.pcode == clean_paper, RegData.paper_code == clean_paper))

    if clean_sem:
        query = query.filter(RegData.semester == clean_sem)

    if clean_name:
        for part in clean_name.split():
            query = query.filter(RegData.name.ilike(f"%{part.strip()}%"))

    rows = query.order_by(RegData.id.desc()).limit(50).all()
    return [r.to_dict() for r in rows]


@router.get("/lookup-copycoding")
def lookup_copycoding(
    bcode: Optional[str] = Query(default=None),
    barcode: Optional[str] = Query(default=None),
    paperCode: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    target_bcode = (bcode or "").strip() or (barcode or "").strip()
    clean_paper = (paperCode or "").strip()
    if not target_bcode and not clean_paper:
        return []

    query = db.query(CopyCoding)
    if target_bcode:
        query = query.filter(CopyCoding.bcode == target_bcode)
    if clean_paper:
        query = query.filter(CopyCoding.paper_code == clean_paper)

    rows = query.limit(10).all()
    return [r.to_dict() for r in rows]


@router.get("/image/{barcode_id}")
def get_flap_image(
    barcode_id: int,
    folderPath: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    record = db.query(BarcodeRecord).filter(BarcodeRecord.id == barcode_id).first()
    if record is None:
        return JSONResponse(status_code=404, content={"message": "Barcode record not found"})

    found_path: Optional[str] = None

    # 1. Direct IMG_PATH check
    if record.img_path and os.path.isfile(record.img_path):
        found_path = record.img_path

    # 2. Comprehensive directory candidate lookup
    if not found_path:
        barcode_candidates: List[str] = []
        if record.barcode and record.barcode.strip():
            barcode_candidates.append(record.barcode.strip())
        if record.copy_code and record.copy_code.strip():
            barcode_candidates.append(record.copy_code.strip())

        folder_name = (record.folder or "").strip()
        dir_candidates: List[str] = []

        if folderPath and folderPath.strip():
            clean_user_path = folderPath.strip()
            dir_candidates.append(clean_user_path)
            if folder_name:
                dir_candidates.append(os.path.join(clean_user_path, folder_name))

        default_base = (settings.FLAP_IMAGES_BASE_PATH or "").strip()
        if default_base:
            dir_candidates.append(default_base)
            if folder_name:
                dir_candidates.append(os.path.join(default_base, folder_name))
                parent = str(Path(default_base).parent)
                if parent:
                    dir_candidates.append(os.path.join(parent, folder_name))

        seen_dirs = set()
        for d in dir_candidates:
            norm_d = os.path.normcase(os.path.normpath(d))
            if norm_d in seen_dirs or not os.path.isdir(d):
                continue
            seen_dirs.add(norm_d)

            for code in barcode_candidates:
                for ext in [".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"]:
                    direct = os.path.join(d, f"{code}{ext}")
                    if os.path.isfile(direct):
                        found_path = direct
                        break
                if found_path:
                    break

                # Case-insensitive fallback scan in directory
                try:
                    for entry in Path(d).iterdir():
                        if (
                            entry.is_file()
                            and entry.stem.lower() == code.lower()
                            and entry.suffix.lower() in VALID_IMAGE_EXTENSIONS
                        ):
                            found_path = str(entry)
                            break
                except OSError:
                    pass
                if found_path:
                    break
            if found_path:
                break

        if found_path and not record.img_path:
            record.img_path = found_path
            record.img = "Y"
            db.commit()

    if found_path:
        ext = Path(found_path).suffix.lower()
        media_type = {
            ".png": "image/png",
            ".tif": "image/tiff",
            ".tiff": "image/tiff",
            ".bmp": "image/bmp",
        }.get(ext, "image/jpeg")
        return FileResponse(found_path, media_type=media_type)

    # SVG placeholder if missing
    active_barcode = escape(record.barcode or record.copy_code or "")
    active_folder = escape(folderPath or settings.FLAP_IMAGES_BASE_PATH or "")
    rec_folder = escape(record.folder or "")

    svg = f"""<svg xmlns='http://www.w3.org/2000/svg' width='650' height='340' viewBox='0 0 650 340'>
        <rect width='650' height='340' fill='#f8fafc' stroke='#cbd5e1' stroke-width='2' rx='12'/>
        <circle cx='325' cy='120' r='38' fill='#e2e8f0' stroke='#94a3b8' stroke-width='1.5'/>
        <path d='M308 120 L325 103 L342 120 M325 103 L325 137' stroke='#475569' stroke-width='2.5' fill='none' stroke-linecap='round'/>
        <text x='50%' y='190' text-anchor='middle' fill='#0f172a' font-size='16' font-family='Segoe UI, sans-serif' font-weight='600'>Flap Image Not Found</text>
        <text x='50%' y='218' text-anchor='middle' fill='#475569' font-size='13' font-family='Segoe UI, monospace'>Barcode: {active_barcode} | Folder: {rec_folder}</text>
        <text x='50%' y='245' text-anchor='middle' fill='#64748b' font-size='12' font-family='Segoe UI, monospace'>Searched in: {active_folder}</text>
        <rect x='175' y='270' width='300' height='36' rx='8' fill='#eef2ff' stroke='#6366f1' stroke-dasharray='4'/>
        <text x='50%' y='293' text-anchor='middle' fill='#4338ca' font-size='12' font-family='Segoe UI, sans-serif'>Click 'Scan &amp; Sync' to map folder</text>
    </svg>"""
    return Response(content=svg, media_type="image/svg+xml")


@router.post("/save-correction")
def save_correction(dto: SaveCorrectionDto, db: Session = Depends(get_db)):
    target_barcode = dto.BARCODE.strip() if (dto.BARCODE and dto.BARCODE.strip()) else dto.COPY_CODE
    svc = BarcodeValidationService(db)
    ok, msg = svc.save_correction_transactional(
        dto.ID,
        dto.ROLLNO,
        dto.PAPER_CODE,
        target_barcode,
        dto.CRBY,
        dto.REMARKS,
    )
    if not ok:
        return JSONResponse(status_code=400, content={"success": False, "message": msg})
    return {"success": True, "message": msg}


@router.get("/correction-logs/{barcode_id}")
@router.get("/audit/{barcode_id}")
def get_correction_logs(barcode_id: int, db: Session = Depends(get_db)):
    logs = (
        db.query(BarcodeCorrectionLog)
        .filter(BarcodeCorrectionLog.barcode_id == barcode_id)
        .order_by(BarcodeCorrectionLog.corrected_at.desc())
        .all()
    )
    return [log.to_dict() for log in logs]
