from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    BarcodeRecord,
    CopyCoding,
    CopyReceiving,
    ImageMapping,
    ImageProcessingLog,
    OMRMapping,
    ProcessingException,
    ProjectAuditLog,
)
from app.services.audit_service import log_project_audit
from app.services.copy_receiving_service import get_consolidated_summary, list_copy_receiving
from app.services.project_service import get_project_or_404


def get_project_overview_report(db: Session, project_id: int) -> Dict[str, Any]:
    proj = get_project_or_404(db, project_id)
    cfg = proj.configuration

    recv_totals = (
        db.query(
            func.count(CopyReceiving.id),
            func.coalesce(func.sum(CopyReceiving.copy), 0),
            func.coalesce(func.sum(CopyReceiving.absent), 0),
        )
        .filter(CopyReceiving.project_id == project_id)
        .first()
    )

    coding_count = int(
        db.query(func.count(CopyCoding.id)).filter(CopyCoding.project_id == project_id).scalar() or 0
    )
    omr_count = int(
        db.query(func.count(OMRMapping.id)).filter(OMRMapping.project_id == project_id).scalar() or 0
    )
    barcode_count = int(
        db.query(func.count(BarcodeRecord.id)).filter(BarcodeRecord.project_id == project_id).scalar() or 0
    )
    open_exceptions = int(
        db.query(func.count(ProcessingException.id))
        .filter(ProcessingException.project_id == project_id, ProcessingException.status == "OPEN")
        .scalar()
        or 0
    )

    latest_img_log = (
        db.query(ImageProcessingLog)
        .filter(ImageProcessingLog.project_id == project_id)
        .order_by(ImageProcessingLog.id.desc())
        .first()
    )

    return {
        "Project": proj.to_dict(),
        "WorkflowType": cfg.workflow_type,
        "Stats": {
            "ReceivingEntries": int(recv_totals[0] or 0) if recv_totals else 0,
            "TotalCopiesReceived": int(recv_totals[1] or 0) if recv_totals else 0,
            "TotalAbsentees": int(recv_totals[2] or 0) if recv_totals else 0,
            "GeneratedCopyCodes": coding_count,
            "OMRAllocations": omr_count,
            "ImportedBarcodes": barcode_count,
            "OpenExceptions": open_exceptions,
            "LatestImageRun": latest_img_log.to_dict() if latest_img_log else None,
        },
        "CentreWiseReceiving": list_copy_receiving(db, project_id),
        "PaperWiseReceiving": get_consolidated_summary(db, project_id),
    }


def get_omr_allocation_report(
    db: Session, project_id: int, paper_code: Optional[str] = None
) -> List[Dict[str, Any]]:
    get_project_or_404(db, project_id)
    query = db.query(OMRMapping).filter(OMRMapping.project_id == project_id)
    if paper_code and paper_code.strip():
        query = query.filter(OMRMapping.paper_code == paper_code.strip())
    rows = query.order_by(OMRMapping.paper_code.asc(), OMRMapping.sequence_no.asc()).limit(1000).all()
    return [r.to_dict() for r in rows]


def get_image_processing_reports(db: Session, project_id: int) -> Dict[str, Any]:
    get_project_or_404(db, project_id)
    logs = (
        db.query(ImageProcessingLog)
        .filter(ImageProcessingLog.project_id == project_id)
        .order_by(ImageProcessingLog.id.desc())
        .limit(50)
        .all()
    )
    mappings = (
        db.query(ImageMapping)
        .filter(ImageMapping.project_id == project_id)
        .order_by(ImageMapping.id.desc())
        .limit(300)
        .all()
    )
    return {
        "Logs": [l.to_dict() for l in logs],
        "Mappings": [m.to_dict() for m in mappings],
    }


def list_exceptions(
    db: Session,
    project_id: int,
    *,
    stage: Optional[str] = None,
    status_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    get_project_or_404(db, project_id)
    query = db.query(ProcessingException).filter(ProcessingException.project_id == project_id)
    if stage and stage.strip() and stage.strip().upper() != "ALL":
        query = query.filter(ProcessingException.stage == stage.strip().upper())
    if status_filter and status_filter.strip() and status_filter.strip().upper() != "ALL":
        query = query.filter(ProcessingException.status == status_filter.strip().upper())
    rows = query.order_by(ProcessingException.id.desc()).limit(500).all()
    return [r.to_dict() for r in rows]


def resolve_exception(
    db: Session,
    project_id: int,
    exception_id: int,
    *,
    status: str = "RESOLVED",
    resolution_notes: Optional[str] = None,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    get_project_or_404(db, project_id)
    exc = (
        db.query(ProcessingException)
        .filter(ProcessingException.id == exception_id, ProcessingException.project_id == project_id)
        .first()
    )
    if not exc:
        raise LookupError(f"Exception {exception_id} not found in project {project_id}.")

    norm_status = (status or "RESOLVED").strip().upper()
    if norm_status not in {"OPEN", "RESOLVED", "IGNORED"}:
        raise ValueError("Status must be OPEN, RESOLVED, or IGNORED.")

    prev = exc.to_dict()
    exc.status = norm_status
    exc.resolution_notes = (resolution_notes or "").strip() or exc.resolution_notes
    exc.resolved_by = performed_by or "Operator"
    exc.resolved_at = datetime.now(timezone.utc)

    log_project_audit(
        db,
        project_id=project_id,
        operation="RESOLVE_EXCEPTION",
        module="EXCEPTIONS",
        entity_id=str(exc.id),
        performed_by=performed_by,
        previous_value=prev,
        updated_value=exc.to_dict(),
    )
    db.commit()
    db.refresh(exc)
    return exc.to_dict()


def list_project_audit_logs(
    db: Session,
    project_id: int,
    *,
    module: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    get_project_or_404(db, project_id)
    query = db.query(ProjectAuditLog).filter(ProjectAuditLog.project_id == project_id)
    if module and module.strip() and module.strip().upper() != "ALL":
        query = query.filter(ProjectAuditLog.module == module.strip().upper())
    total = query.count()
    items = (
        query.order_by(ProjectAuditLog.performed_at.desc(), ProjectAuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "Total": total,
        "Page": page,
        "PageSize": page_size,
        "Items": [i.to_dict() for i in items],
    }
