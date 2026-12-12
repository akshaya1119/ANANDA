from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import ExamCentre, Project, ProjectConfiguration, Scheme
from app.services.audit_service import log_project_audit

VALID_PROJECT_STATUSES = {"ACTIVE", "DRAFT", "ARCHIVED"}
VALID_WORKFLOW_TYPES = {"STANDARD_COPY_CODING", "ROLL_NUMBER_BASED", "THREE_FLAP"}
ALLOWED_SORT_FIELDS = ("course_id", "paper_code", "center_id", "college_id", "rollno")

DEFAULT_DAT_FORMAT = {
    "course": "NEP_V",
    "folder": "NEP_SEM_V_24_28",
    "barcode_start": 41,
    "barcode_length": 11,
    "paper_code_start": 41,
    "paper_code_length": 6,
    "rollno_start": 52,
    "rollno_length": 12,
}


def get_project_or_404(db: Session, project_id: int) -> Project:
    proj = db.query(Project).filter(Project.id == project_id).first()
    if proj is None:
        raise LookupError(f"Project with ID {project_id} was not found.")
    if proj.configuration is None:
        cfg = ProjectConfiguration(project_id=proj.id)
        db.add(cfg)
        db.commit()
        db.refresh(proj)
    return proj


def list_projects(db: Session, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    query = db.query(Project)
    if status_filter and status_filter.strip() and status_filter.strip().upper() != "ALL":
        query = query.filter(Project.status == status_filter.strip().upper())
    projects = query.order_by(Project.created_at.desc(), Project.id.desc()).all()
    return [p.to_dict() for p in projects]


def create_project(
    db: Session,
    *,
    project_name: str,
    exam_name: str,
    exam_session: str,
    description: Optional[str] = None,
    status: str = "ACTIVE",
    workflow_type: str = "STANDARD_COPY_CODING",
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    name_clean = (project_name or "").strip()
    exam_clean = (exam_name or "").strip()
    session_clean = (exam_session or "").strip()
    if not name_clean or not exam_clean or not session_clean:
        raise ValueError("Project Name, Examination Name, and Examination Year/Session are required.")

    norm_status = (status or "ACTIVE").strip().upper()
    if norm_status not in VALID_PROJECT_STATUSES:
        raise ValueError(f"Invalid project status '{status}'. Must be one of {sorted(VALID_PROJECT_STATUSES)}.")

    norm_wf = (workflow_type or "STANDARD_COPY_CODING").strip().upper()
    if norm_wf not in VALID_WORKFLOW_TYPES:
        raise ValueError(f"Invalid workflow type '{workflow_type}'. Must be one of {sorted(VALID_WORKFLOW_TYPES)}.")

    existing = db.query(Project).filter(func.lower(Project.project_name) == name_clean.lower()).first()
    if existing:
        raise ValueError(f"A project named '{name_clean}' already exists.")

    now = datetime.now(timezone.utc)
    proj = Project(
        project_name=name_clean,
        exam_name=exam_clean,
        exam_session=session_clean,
        description=(description or "").strip() or None,
        status=norm_status,
        created_by=performed_by or "System",
        created_at=now,
        updated_at=now,
    )
    db.add(proj)
    db.flush()

    cfg = _build_default_config_for_workflow(proj.id, norm_wf, performed_by)
    db.add(cfg)
    log_project_audit(
        db,
        project_id=proj.id,
        operation="CREATE_PROJECT",
        module="PROJECTS",
        entity_id=str(proj.id),
        performed_by=performed_by,
        updated_value={"ProjectName": name_clean, "ExamName": exam_clean, "ExamSession": session_clean, "WorkflowType": norm_wf},
    )
    db.commit()
    db.refresh(proj)
    return proj.to_dict()


def _build_default_config_for_workflow(
    project_id: int, workflow_type: str, performed_by: Optional[str]
) -> ProjectConfiguration:
    now = datetime.now(timezone.utc)
    if workflow_type == "ROLL_NUMBER_BASED":
        return ProjectConfiguration(
            project_id=project_id,
            workflow_type="ROLL_NUMBER_BASED",
            enable_copy_receiving=False,
            enable_copy_coding=False,
            enable_barcode_import=False,
            enable_rollno_copy_coding=True,
            enable_three_flap=False,
            enable_omr_generation=True,
            enable_image_correction=False,
            paper_code_digits=6,
            serial_digits=5,
            total_code_length=11,
            rollno_sort_order=list(ALLOWED_SORT_FIELDS),
            dat_format_config=dict(DEFAULT_DAT_FORMAT),
            updated_by=performed_by,
            updated_at=now,
        )
    if workflow_type == "THREE_FLAP":
        return ProjectConfiguration(
            project_id=project_id,
            workflow_type="THREE_FLAP",
            enable_copy_receiving=True,
            enable_copy_coding=False,
            enable_barcode_import=True,
            enable_rollno_copy_coding=False,
            enable_three_flap=True,
            enable_omr_generation=True,
            enable_image_correction=True,
            paper_code_digits=7,
            serial_digits=4,
            total_code_length=11,
            rollno_sort_order=list(ALLOWED_SORT_FIELDS),
            dat_format_config={**DEFAULT_DAT_FORMAT, "paper_code_length": 7},
            updated_by=performed_by,
            updated_at=now,
        )
    return ProjectConfiguration(
        project_id=project_id,
        workflow_type="STANDARD_COPY_CODING",
        enable_copy_receiving=True,
        enable_copy_coding=True,
        enable_barcode_import=True,
        enable_rollno_copy_coding=False,
        enable_three_flap=False,
        enable_omr_generation=True,
        enable_image_correction=True,
        paper_code_digits=6,
        serial_digits=5,
        total_code_length=11,
        rollno_sort_order=list(ALLOWED_SORT_FIELDS),
        dat_format_config=dict(DEFAULT_DAT_FORMAT),
        updated_by=performed_by,
        updated_at=now,
    )


def update_project(
    db: Session,
    project_id: int,
    *,
    project_name: Optional[str] = None,
    exam_name: Optional[str] = None,
    exam_session: Optional[str] = None,
    description: Optional[str] = None,
    status: Optional[str] = None,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    proj = get_project_or_404(db, project_id)
    prev = proj.to_dict()

    if project_name is not None:
        name_clean = project_name.strip()
        if not name_clean:
            raise ValueError("Project Name cannot be empty.")
        dup = (
            db.query(Project)
            .filter(func.lower(Project.project_name) == name_clean.lower(), Project.id != project_id)
            .first()
        )
        if dup:
            raise ValueError(f"Another project named '{name_clean}' already exists.")
        proj.project_name = name_clean

    if exam_name is not None:
        if not exam_name.strip():
            raise ValueError("Examination Name cannot be empty.")
        proj.exam_name = exam_name.strip()

    if exam_session is not None:
        if not exam_session.strip():
            raise ValueError("Examination Year/Session cannot be empty.")
        proj.exam_session = exam_session.strip()

    if description is not None:
        proj.description = description.strip() or None

    if status is not None:
        norm_status = status.strip().upper()
        if norm_status not in VALID_PROJECT_STATUSES:
            raise ValueError(f"Invalid status '{status}'.")
        proj.status = norm_status

    proj.updated_at = datetime.now(timezone.utc)
    log_project_audit(
        db,
        project_id=proj.id,
        operation="UPDATE_PROJECT",
        module="PROJECTS",
        entity_id=str(proj.id),
        performed_by=performed_by,
        previous_value=prev,
        updated_value=proj.to_dict(),
    )
    db.commit()
    db.refresh(proj)
    return proj.to_dict()


def update_project_configuration(
    db: Session,
    project_id: int,
    payload: Dict[str, Any],
    *,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    proj = get_project_or_404(db, project_id)
    cfg = proj.configuration
    prev = cfg.to_dict()

    workflow_type = (payload.get("WorkflowType") or cfg.workflow_type or "STANDARD_COPY_CODING").strip().upper()
    if workflow_type not in VALID_WORKFLOW_TYPES:
        raise ValueError(f"Invalid WorkflowType '{workflow_type}'.")

    enable_copy_receiving = bool(
        payload.get("EnableCopyReceiving", cfg.enable_copy_receiving)
    )
    enable_copy_coding = bool(
        payload.get("EnableCopyCoding", cfg.enable_copy_coding)
    )
    enable_barcode_import = bool(
        payload.get("EnableBarcodeImport", cfg.enable_barcode_import)
    )
    enable_rollno_copy_coding = bool(
        payload.get("EnableRollNoCopyCoding", cfg.enable_rollno_copy_coding)
    )
    enable_three_flap = bool(
        payload.get("EnableThreeFlap", cfg.enable_three_flap)
    )
    enable_omr_generation = bool(
        payload.get("EnableOMRGeneration", cfg.enable_omr_generation)
    )
    enable_image_correction = bool(
        payload.get("EnableImageCorrection", enable_barcode_import if "EnableImageCorrection" not in payload else cfg.enable_image_correction)
    )

    # Guard against incompatible simultaneous workflows (Section 2.2)
    active_modes = sum([1 if enable_copy_coding else 0, 1 if enable_rollno_copy_coding else 0, 1 if enable_three_flap else 0])
    if active_modes > 1:
        raise ValueError(
            "Incompatible workflows cannot be enabled simultaneously. Enable only one of: Standard Copy Coding, Roll Number-Based Copy Coding, or Three-Flap Copy Coding."
        )

    # Align mode flags consistently with WorkflowType if workflow was explicitly chosen
    if "WorkflowType" in payload and active_modes == 0:
        if workflow_type == "STANDARD_COPY_CODING":
            enable_copy_coding = True
        elif workflow_type == "ROLL_NUMBER_BASED":
            enable_rollno_copy_coding = True
        elif workflow_type == "THREE_FLAP":
            enable_three_flap = True

    if enable_rollno_copy_coding:
        workflow_type = "ROLL_NUMBER_BASED"
        if enable_barcode_import or enable_image_correction:
            raise ValueError(
                "Barcode Import and Barcode-Based Image Correction cannot be enabled with Roll Number-Based Copy Coding."
            )
    elif enable_three_flap:
        workflow_type = "THREE_FLAP"
    elif enable_copy_coding:
        workflow_type = "STANDARD_COPY_CODING"

    if enable_image_correction and not enable_barcode_import:
        raise ValueError("Image Correction requires Barcode Import to be enabled.")

    paper_code_digits = int(payload.get("PaperCodeDigits", cfg.paper_code_digits))
    serial_digits = int(payload.get("SerialDigits", cfg.serial_digits))
    total_code_length = int(payload.get("TotalCodeLength", cfg.total_code_length))

    if paper_code_digits < 1 or serial_digits < 1 or total_code_length < 2:
        raise ValueError("Paper Code digits and Serial Number digits must be positive integers.")
    if paper_code_digits + serial_digits != total_code_length:
        raise ValueError(
            f"Digit length mismatch: Paper Code digits ({paper_code_digits}) + Serial Number digits ({serial_digits}) must equal Total Copy Code length ({total_code_length})."
        )

    sort_order = payload.get("RollNoSortOrder", cfg.rollno_sort_order)
    if not isinstance(sort_order, list) or not sort_order:
        sort_order = list(ALLOWED_SORT_FIELDS)
    cleaned_sort: List[str] = []
    for field_name in sort_order:
        f_clean = str(field_name).strip().lower()
        if f_clean not in ALLOWED_SORT_FIELDS:
            raise ValueError(f"Invalid sort field '{field_name}'. Allowed fields: {list(ALLOWED_SORT_FIELDS)}.")
        if f_clean not in cleaned_sort:
            cleaned_sort.append(f_clean)

    dat_cfg = payload.get("DatFormatConfig", cfg.dat_format_config) or dict(DEFAULT_DAT_FORMAT)
    merged_dat = {**DEFAULT_DAT_FORMAT, **dat_cfg}

    cfg.workflow_type = workflow_type
    cfg.enable_copy_receiving = enable_copy_receiving
    cfg.enable_copy_coding = enable_copy_coding
    cfg.enable_barcode_import = enable_barcode_import
    cfg.enable_rollno_copy_coding = enable_rollno_copy_coding
    cfg.enable_three_flap = enable_three_flap
    cfg.enable_omr_generation = enable_omr_generation
    cfg.enable_image_correction = enable_image_correction
    cfg.paper_code_digits = paper_code_digits
    cfg.serial_digits = serial_digits
    cfg.total_code_length = total_code_length
    cfg.rollno_sort_order = cleaned_sort
    cfg.dat_format_config = merged_dat
    cfg.updated_by = performed_by or "System"
    cfg.updated_at = datetime.now(timezone.utc)
    proj.updated_at = datetime.now(timezone.utc)

    log_project_audit(
        db,
        project_id=proj.id,
        operation="UPDATE_PROJECT_CONFIG",
        module="PROJECT_CONFIG",
        entity_id=str(proj.id),
        performed_by=performed_by,
        previous_value=prev,
        updated_value=cfg.to_dict(),
    )
    db.commit()
    db.refresh(cfg)
    return cfg.to_dict()


def get_project_centres(db: Session, project_id: int) -> List[Dict[str, Any]]:
    """Return distinct centres scoped to project, falling back to global ExamCentre rows if none are scoped."""
    get_project_or_404(db, project_id)
    rows = (
        db.query(ExamCentre)
        .filter(ExamCentre.project_id == project_id)
        .order_by(ExamCentre.centre_id.asc())
        .all()
    )
    if not rows:
        rows = (
            db.query(ExamCentre)
            .filter(ExamCentre.project_id.is_(None))
            .order_by(ExamCentre.centre_id.asc())
            .all()
        )

    seen = set()
    centres: List[Dict[str, Any]] = []
    for r in rows:
        cid = (r.centre_id or "").strip()
        if not cid or cid in seen:
            continue
        seen.add(cid)
        centres.append(
            {
                "CENTRE_ID": cid,
                "CENTRE_NAME": (r.centre_name or "").strip() or f"Centre {cid}",
                "CITY": (r.city or "").strip(),
                "COLLEGE_ID": (r.college_id or "").strip(),
                "COLLEGE_NAME": (r.college_name or "").strip(),
                "PROJECT_SCOPED": r.project_id == project_id,
            }
        )
    return centres


def add_project_centre(
    db: Session,
    project_id: int,
    *,
    centre_id: str,
    centre_name: str,
    city: Optional[str] = None,
    college_id: Optional[str] = None,
    college_name: Optional[str] = None,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    proj = get_project_or_404(db, project_id)
    cid = (centre_id or "").strip()
    cname = (centre_name or "").strip()
    if not cid or not cname:
        raise ValueError("Centre ID and Centre Name are required.")

    existing = (
        db.query(ExamCentre)
        .filter(ExamCentre.project_id == project_id, ExamCentre.centre_id == cid)
        .first()
    )
    if existing:
        existing.centre_name = cname
        existing.city = (city or "").strip() or existing.city
        rec = existing
    else:
        rec = ExamCentre(
            project_id=project_id,
            year=proj.exam_session,
            centre_id=cid,
            centre_name=cname,
            city=(city or "").strip() or None,
            college_id=(college_id or "").strip() or None,
            college_name=(college_name or "").strip() or None,
        )
        db.add(rec)

    log_project_audit(
        db,
        project_id=project_id,
        operation="UPSERT_PROJECT_CENTRE",
        module="PROJECT_MASTERS",
        entity_id=cid,
        performed_by=performed_by,
        updated_value={"CENTRE_ID": cid, "CENTRE_NAME": cname},
    )
    db.commit()
    db.refresh(rec)
    return rec.to_dict()


def get_project_papers(db: Session, project_id: int) -> List[Dict[str, Any]]:
    """Return distinct papers scoped to project, falling back to global Scheme rows if none are scoped."""
    get_project_or_404(db, project_id)
    rows = (
        db.query(Scheme)
        .filter(Scheme.project_id == project_id)
        .order_by(Scheme.pap_code.asc())
        .all()
    )
    if not rows:
        rows = (
            db.query(Scheme)
            .filter(Scheme.project_id.is_(None))
            .order_by(Scheme.pap_code.asc())
            .all()
        )

    seen = set()
    papers: List[Dict[str, Any]] = []
    for r in rows:
        pcode = (r.pap_code or "").strip()
        if not pcode or pcode in seen:
            continue
        seen.add(pcode)
        papers.append(
            {
                "PAP_CODE": pcode,
                "PAP_NAME": (r.pap_name or "").strip() or f"Paper {pcode}",
                "COURSE_ID": (r.course_id or "").strip(),
                "COURSE_NAME": (r.course_name or "").strip(),
                "SEMESTER": (r.semester or "").strip(),
                "PAP_TYPE": (r.pap_type or "").strip(),
                "MM": r.mm,
                "PM": r.pm,
                "PROJECT_SCOPED": r.project_id == project_id,
            }
        )
    return papers


def add_project_paper(
    db: Session,
    project_id: int,
    *,
    pap_code: str,
    pap_name: str,
    course_id: Optional[str] = None,
    course_name: Optional[str] = None,
    semester: Optional[str] = None,
    pap_type: Optional[str] = "THEORY",
    mm: Optional[int] = None,
    pm: Optional[int] = None,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    get_project_or_404(db, project_id)
    pcode = (pap_code or "").strip()
    pname = (pap_name or "").strip()
    if not pcode or not pname:
        raise ValueError("Paper Code and Paper Name are required.")

    existing = (
        db.query(Scheme)
        .filter(Scheme.project_id == project_id, Scheme.pap_code == pcode)
        .first()
    )
    if existing:
        existing.pap_name = pname
        existing.course_id = (course_id or "").strip() or existing.course_id
        existing.course_name = (course_name or "").strip() or existing.course_name
        existing.semester = (semester or "").strip() or existing.semester
        existing.pap_type = (pap_type or "").strip() or existing.pap_type
        if mm is not None:
            existing.mm = mm
        if pm is not None:
            existing.pm = pm
        rec = existing
    else:
        rec = Scheme(
            project_id=project_id,
            pap_code=pcode,
            pap_name=pname,
            course_id=(course_id or "").strip() or None,
            course_name=(course_name or "").strip() or None,
            semester=(semester or "").strip() or None,
            pap_type=(pap_type or "THEORY").strip(),
            mm=mm,
            pm=pm,
        )
        db.add(rec)

    log_project_audit(
        db,
        project_id=project_id,
        operation="UPSERT_PROJECT_PAPER",
        module="PROJECT_MASTERS",
        entity_id=pcode,
        performed_by=performed_by,
        updated_value={"PAP_CODE": pcode, "PAP_NAME": pname},
    )
    db.commit()
    db.refresh(rec)
    return rec.to_dict()


def resolve_paper_name(db: Session, project_id: int, paper_code: str) -> Optional[str]:
    pcode = (paper_code or "").strip()
    if not pcode:
        return None
    row = (
        db.query(Scheme)
        .filter(
            or_(Scheme.project_id == project_id, Scheme.project_id.is_(None)),
            Scheme.pap_code == pcode,
        )
        .order_by(Scheme.project_id.desc())
        .first()
    )
    if row and row.pap_name:
        return row.pap_name.strip()
    return None
