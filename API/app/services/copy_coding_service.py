from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import CopyCoding, CopyReceiving, ExamMark, OMRMapping, RegData, Scheme
from app.services.audit_service import log_project_audit
from app.services.copy_receiving_service import (
    format_course_short,
    format_paper_display,
    get_paper_centre_completion,
)
from app.services.omr_allocation_service import generate_omr_sequence, validate_starting_omr_no
from app.services.project_service import ALLOWED_SORT_FIELDS, get_project_or_404, resolve_paper_name


def get_next_omr_number(db: Session, project_id: int) -> str:
    """Return next unused 6-digit OMR number for this project (default 200001)."""
    get_project_or_404(db, project_id)
    rows = (
        db.query(CopyCoding.omr_no)
        .filter(CopyCoding.project_id == project_id, CopyCoding.omr_no.isnot(None))
        .distinct()
        .all()
    )
    max_num = 200000
    found = False
    for (val,) in rows:
        s = (val or "").strip()
        if len(s) == 6 and s.isdigit():
            n = int(s)
            if not found or n > max_num:
                max_num = n
                found = True
    next_val = (max_num + 1) if found else 200001
    if next_val > 999999:
        next_val = 999999
    return f"{next_val:06d}"


def _resolve_paper_metadata(db: Session, project_id: int, paper_code: str) -> Dict[str, Any]:
    p_code = (paper_code or "").strip()
    em = (
        db.query(
            func.max(ExamMark.paper_name).label("paper_name"),
            func.max(ExamMark.sub_name).label("sub_name"),
            func.max(ExamMark.sub_type).label("sub_type"),
            func.max(ExamMark.course_name).label("course_name"),
            func.max(ExamMark.course_shrt).label("course_shrt"),
            func.max(ExamMark.semester).label("semester"),
            func.max(ExamMark.mm).label("mm"),
            func.max(ExamMark.pm).label("pm"),
            func.max(ExamMark.adm_session).label("adm_session"),
        )
        .filter(ExamMark.paper_code == p_code)
        .first()
    )
    sc = (
        db.query(Scheme)
        .filter(
            or_(Scheme.project_id == project_id, Scheme.project_id.is_(None)),
            Scheme.pap_code == p_code,
        )
        .order_by(Scheme.project_id.desc())
        .first()
    )
    course_name = (em.course_name if em and em.course_name else None) or (sc.course_name if sc else None)
    course_shrt = em.course_shrt if em and em.course_shrt else None
    semester = (em.semester if em and em.semester else None) or (sc.semester if sc else None)
    sub_type = (em.sub_type if em and em.sub_type else None) or (sc.sub_type if sc else None)
    sub_name = (em.sub_name if em and em.sub_name else None) or (sc.sub_name if sc else None)
    paper_name = (
        (em.paper_name if em and em.paper_name else None)
        or (sc.pap_name if sc else None)
        or resolve_paper_name(db, project_id, p_code)
        or ""
    )
    mm = (em.mm if em and em.mm is not None else None) or (sc.mm if sc else None)
    pm = (em.pm if em and em.pm is not None else None) or (sc.pm if sc else None)
    adm_session = (em.adm_session if em and em.adm_session else None)

    return {
        "PAPER_CODE": p_code,
        "PAPER_NAME": (paper_name or "").strip(),
        "SUB_NAME": (sub_name or "").strip(),
        "SUB_TYPE": (sub_type or "").strip(),
        "COURSE_NAME": (course_name or "").strip(),
        "COURSE_SHORT": format_course_short(course_name, course_shrt),
        "SEMESTER": (semester or "").strip(),
        "MM": mm,
        "PM": pm,
        "ADM_SESSION": (adm_session or "").strip(),
        "PAPER_DISPLAY": format_paper_display(
            p_code,
            course_name=course_name,
            course_shrt=course_shrt,
            semester=semester,
            sub_type=sub_type,
            sub_name=sub_name,
            paper_name=paper_name,
        ),
    }


def preview_or_generate_coded_copy_coding(
    db: Session,
    project_id: int,
    *,
    paper_code: str,
    starting_omr_no: Optional[str] = None,
    coding_type: Optional[str] = None,
    preview: bool = True,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Workflow 1 (Standard Copy Coding) & Workflow 4 (Three-Flap Copy Coding).
    Generates sequential Copy Codes from consolidated CopyReceiving totals,
    storing Paper Code part and Serial Number part separately + OMR allocation.
    """
    proj = get_project_or_404(db, project_id)
    cfg = proj.configuration

    if cfg.enable_rollno_copy_coding or cfg.workflow_type == "ROLL_NUMBER_BASED":
        raise PermissionError(
            "This project uses Roll Number-Based Copy Coding. Standard/Three-Flap code generation is disabled."
        )
    if not cfg.enable_copy_coding and not cfg.enable_three_flap:
        raise PermissionError("Copy Coding is not enabled in Project Configuration.")

    p_code = (paper_code or "").strip()
    if not p_code:
        raise ValueError("Paper Code is required.")

    paper_digits = int(cfg.paper_code_digits or 6)
    serial_digits = int(cfg.serial_digits or 5)
    total_len = int(cfg.total_code_length or (paper_digits + serial_digits))
    if paper_digits + serial_digits != total_len:
        raise ValueError("Project digit configuration is invalid (PaperCodeDigits + SerialDigits != TotalCodeLength).")

    if len(p_code) > paper_digits:
        raise ValueError(
            f"Paper Code '{p_code}' ({len(p_code)} chars) exceeds configured Paper Code digit length ({paper_digits})."
        )
    paper_part = p_code.zfill(paper_digits)

    total_copies = int(
        db.query(func.coalesce(func.sum(CopyReceiving.copy), 0))
        .filter(CopyReceiving.project_id == project_id, CopyReceiving.paper_code == p_code)
        .scalar()
        or 0
    )
    centre_status = get_paper_centre_completion(db, project_id, p_code)
    if centre_status["received_centres_count"] == 0:
        raise ValueError(
            f"No received copies found in Copy Receiving for Paper Code '{p_code}'. Complete Copy Receiving first."
        )
    if not centre_status["all_centres_received"]:
        missing = centre_status["missing_centres"]
        sample = ", ".join(missing[:5])
        more = f" (+{len(missing) - 5} more)" if len(missing) > 5 else ""
        raise ValueError(
            f"Cannot generate OMR / Copy Coding for Paper '{p_code}': "
            f"received {centre_status['received_centres_count']} of {centre_status['expected_centres_count']} centre(s). "
            f"Pending {centre_status['pending_centres_count']} centre(s): {sample}{more}. "
            f"Receive copies from all centres first."
        )
    if total_copies <= 0:
        raise ValueError(
            f"No present copies received for Paper Code '{p_code}' (all candidates marked absent)."
        )

    max_serial_capacity = (10 ** serial_digits) - 1
    if total_copies > max_serial_capacity:
        raise ValueError(
            f"Total copies ({total_copies}) exceeds serial capacity ({max_serial_capacity}) for {serial_digits}-digit serial numbers."
        )

    existing_count = (
        db.query(func.count(CopyCoding.id))
        .filter(CopyCoding.project_id == project_id, CopyCoding.paper_code == p_code)
        .scalar()
        or 0
    )
    if existing_count >= total_copies:
        raise ValueError(
            f"Copy coding has already been generated for Paper Code '{p_code}' ({existing_count} records)."
        )

    copies_to_generate = total_copies - existing_count
    max_existing_serial = int(
        db.query(func.coalesce(func.max(CopyCoding.serial_int), 0))
        .filter(CopyCoding.project_id == project_id, CopyCoding.paper_code == p_code)
        .scalar()
        or 0
    )
    start_serial = max(max_existing_serial, existing_count) + 1

    omr_allocations = None
    if cfg.enable_omr_generation:
        if not starting_omr_no:
            raise ValueError("Starting OMR Number (6 digits) is required when OMR Generation is enabled.")
        validate_starting_omr_no(starting_omr_no)
        omr_allocations = generate_omr_sequence(copies_to_generate, starting_omr_no)

    paper_meta = _resolve_paper_metadata(db, project_id, p_code)
    paper_name = paper_meta["PAPER_NAME"]
    if not paper_name:
        rec_row = (
            db.query(CopyReceiving.paper_name)
            .filter(CopyReceiving.project_id == project_id, CopyReceiving.paper_code == p_code)
            .first()
        )
        if rec_row and rec_row[0]:
            paper_name = rec_row[0]

    effective_cd_type = (coding_type or "").strip() or "Award Sheet"
    effective_session = paper_meta["ADM_SESSION"] or proj.exam_session

    # Build records
    generated_rows: List[Dict[str, Any]] = []
    candidate_codes: List[str] = []
    for idx in range(copies_to_generate):
        serial_int = start_serial + idx
        serial_part = str(serial_int).zfill(serial_digits)
        copy_code = f"{paper_part}{serial_part}"
        omr_no, omr_sr, seq_no = omr_allocations[idx] if omr_allocations else (None, None, serial_int)
        candidate_codes.append(copy_code)
        generated_rows.append(
            {
                "PROJECT_ID": project_id,
                "PAPER_CODE": p_code,
                "PAPER_NAME": paper_name,
                "PAPER_CODE_PART": paper_part,
                "SERIAL_NUMBER_PART": serial_part,
                "SERIAL_INT": serial_int,
                "COPY_CODE": copy_code,
                "OMR_NO": omr_no,
                "OMR_SR": omr_sr,
                "SEQUENCE_NO": serial_int,
                "CD_TYPE": effective_cd_type,
            }
        )

    # Ensure no collision with any existing Copy Code in the project
    if candidate_codes:
        existing_collision = (
            db.query(CopyCoding.bcode)
            .filter(CopyCoding.project_id == project_id, CopyCoding.bcode.in_(candidate_codes[:500]))
            .first()
        )
        if existing_collision:
            raise ValueError(f"Duplicate Copy Code detected: '{existing_collision[0]}' already exists in project.")

    if preview:
        sample = generated_rows if len(generated_rows) <= 200 else (generated_rows[:100] + generated_rows[-25:])
        return {
            "Preview": True,
            "ProjectId": project_id,
            "WorkflowType": cfg.workflow_type,
            "CodingType": effective_cd_type,
            "PaperCode": p_code,
            "PaperName": paper_name,
            "PaperCodeDigits": paper_digits,
            "SerialDigits": serial_digits,
            "TotalCodeLength": total_len,
            "TotalCopies": copies_to_generate,
            "TotalReceivedCopies": total_copies,
            "StartingOMRNo": starting_omr_no if cfg.enable_omr_generation else None,
            "EndingOMRNo": generated_rows[-1]["OMR_NO"] if generated_rows else None,
            "FirstCopyCode": generated_rows[0]["COPY_CODE"],
            "LastCopyCode": generated_rows[-1]["COPY_CODE"],
            "PreviewRows": sample,
            "Truncated": len(generated_rows) > len(sample),
        }

    now = datetime.now(timezone.utc)
    user_label = performed_by or "Operator"
    cc_objects: List[CopyCoding] = []
    for row in generated_rows:
        cc_objects.append(
            CopyCoding(
                project_id=project_id,
                paper_code=p_code,
                paper_name=paper_name,
                paper_code_part=row["PAPER_CODE_PART"],
                serial_number_part=row["SERIAL_NUMBER_PART"],
                serial_int=row["SERIAL_INT"],
                barcode=row["COPY_CODE"],
                bcode=row["COPY_CODE"],
                omr_no=row["OMR_NO"],
                omr_sr=str(row["OMR_SR"]) if row["OMR_SR"] is not None else None,
                starting_omr_no=starting_omr_no if cfg.enable_omr_generation else None,
                workflow_type=cfg.workflow_type,
                status="CONFIRMED",
                crat=now,
                crby=user_label,
                adm_session=effective_session,
                cd_type=effective_cd_type,
            )
        )
    db.add_all(cc_objects)
    db.flush()

    if cfg.enable_omr_generation:
        omr_objects = [
            OMRMapping(
                project_id=project_id,
                copy_coding_id=cc_obj.id,
                paper_code=p_code,
                copy_code=cc_obj.bcode,
                rollno=None,
                starting_omr_no=starting_omr_no,
                omr_no=cc_obj.omr_no,
                omr_sr=int(cc_obj.omr_sr),
                sequence_no=generated_rows[idx]["SEQUENCE_NO"],
                created_by=user_label,
                created_at=now,
            )
            for idx, cc_obj in enumerate(cc_objects)
        ]
        db.add_all(omr_objects)

    log_project_audit(
        db,
        project_id=project_id,
        operation="GENERATE_COPY_CODING",
        module="COPY_CODING",
        entity_id=p_code,
        performed_by=user_label,
        updated_value={
            "WorkflowType": cfg.workflow_type,
            "CodingType": effective_cd_type,
            "PaperCode": p_code,
            "Count": copies_to_generate,
            "FirstCopyCode": generated_rows[0]["COPY_CODE"],
            "LastCopyCode": generated_rows[-1]["COPY_CODE"],
            "StartingOMRNo": starting_omr_no,
            "EndingOMRNo": generated_rows[-1]["OMR_NO"] if generated_rows else None,
        },
    )
    db.commit()

    return {
        "Preview": False,
        "ProjectId": project_id,
        "WorkflowType": cfg.workflow_type,
        "CodingType": effective_cd_type,
        "PaperCode": p_code,
        "PaperName": paper_name,
        "GeneratedCount": copies_to_generate,
        "FirstCopyCode": generated_rows[0]["COPY_CODE"],
        "LastCopyCode": generated_rows[-1]["COPY_CODE"],
        "StartingOMRNo": starting_omr_no if cfg.enable_omr_generation else None,
        "EndingOMRNo": generated_rows[-1]["OMR_NO"] if generated_rows else None,
        "Message": f"Generated {copies_to_generate} Copy Codes for Paper {p_code} (OMR {starting_omr_no} → {generated_rows[-1]['OMR_NO']}).",
    }


def _extract_sort_value(row: RegData, field_name: str) -> str:
    if field_name == "course_id":
        return (row.course_id or "").strip()
    if field_name == "paper_code":
        return (row.paper_code or row.pcode or "").strip()
    if field_name == "center_id":
        return (row.center_id or "").strip()
    if field_name == "college_id":
        return (row.college_id or "").strip()
    if field_name == "rollno":
        return (row.rollno or "").strip()
    return ""


def preview_or_generate_rollno_copy_coding(
    db: Session,
    project_id: int,
    *,
    paper_code: Optional[str] = None,
    starting_omr_map: Optional[Dict[str, str]] = None,
    default_starting_omr_no: Optional[str] = None,
    sort_order: Optional[List[str]] = None,
    preview: bool = True,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Workflow 3: Roll Number-Based Identification (Copy Coding Disabled).
    Sorts RegData by configurable sort order (default: CourseID -> PaperCode -> CentreCode -> CollegeCode -> RollNo)
    and allocates independent OMR sequences per Paper Code.
    """
    proj = get_project_or_404(db, project_id)
    cfg = proj.configuration

    if not cfg.enable_rollno_copy_coding and cfg.workflow_type != "ROLL_NUMBER_BASED":
        raise PermissionError(
            "Roll Number-Based Copy Coding is disabled for this project."
        )

    effective_sort = sort_order or cfg.rollno_sort_order or list(ALLOWED_SORT_FIELDS)
    cleaned_sort: List[str] = []
    for f in effective_sort:
        fn = str(f).strip().lower()
        if fn not in ALLOWED_SORT_FIELDS:
            raise ValueError(f"Invalid sort field '{f}'. Allowed: {list(ALLOWED_SORT_FIELDS)}.")
        if fn not in cleaned_sort:
            cleaned_sort.append(fn)
    if not cleaned_sort:
        cleaned_sort = list(ALLOWED_SORT_FIELDS)

    # Prefer project-scoped RegData if present; otherwise use global RegData
    has_scoped_reg = (
        db.query(func.count(RegData.id)).filter(RegData.project_id == project_id).scalar() or 0
    ) > 0
    reg_q = db.query(RegData).filter(
        RegData.project_id == project_id if has_scoped_reg else RegData.project_id.is_(None)
    )
    if paper_code and paper_code.strip():
        p_clean = paper_code.strip()
        reg_q = reg_q.filter(or_(RegData.paper_code == p_clean, RegData.pcode == p_clean))

    reg_rows = reg_q.all()
    if not reg_rows:
        raise ValueError("No RegData candidate records found for Roll Number-Based Copy Coding.")

    # Sort dynamically using configured order
    reg_rows.sort(key=lambda r: tuple(_extract_sort_value(r, f) for f in cleaned_sort) + (r.id,))

    # Group sequentially by paper_code (keeping sorted order within each paper)
    existing_pairs = {
        (r[0] or "", r[1] or "")
        for r in db.query(CopyCoding.paper_code, CopyCoding.rollno)
        .filter(CopyCoding.project_id == project_id)
        .all()
    }

    per_paper_rows: Dict[str, List[RegData]] = {}
    seen_in_batch = set()
    for r in reg_rows:
        pcode = (r.paper_code or r.pcode or "").strip()
        rno = (r.rollno or "").strip()
        if not pcode or not rno:
            continue
        pair = (pcode, rno)
        if pair in existing_pairs or pair in seen_in_batch:
            continue
        seen_in_batch.add(pair)
        per_paper_rows.setdefault(pcode, []).append(r)

    if not per_paper_rows:
        raise ValueError("All matching RegData records already have Roll Number copy coding generated (or lack RollNo/PaperCode).")

    starting_omr_map = starting_omr_map or {}
    generated_rows: List[Dict[str, Any]] = []
    paper_summaries: List[Dict[str, Any]] = []

    for pcode, group in per_paper_rows.items():
        omr_allocs = None
        paper_start_omr = starting_omr_map.get(pcode) or default_starting_omr_no
        if cfg.enable_omr_generation:
            if not paper_start_omr:
                raise ValueError(
                    f"Starting OMR Number (6 digits) is required for Paper Code '{pcode}'."
                )
            validate_starting_omr_no(paper_start_omr)
            omr_allocs = generate_omr_sequence(len(group), paper_start_omr)

        paper_name = resolve_paper_name(db, project_id, pcode) or (group[0].sub_name or "")
        for idx, r in enumerate(group):
            omr_no, omr_sr, seq_no = omr_allocs[idx] if omr_allocs else (None, None, idx + 1)
            generated_rows.append(
                {
                    "PROJECT_ID": project_id,
                    "COURSE_ID": (r.course_id or "").strip(),
                    "PAPER_CODE": pcode,
                    "PAPER_NAME": paper_name,
                    "CENTER_CODE": (r.center_id or "").strip(),
                    "COLLEGE_ID": (r.college_id or "").strip(),
                    "ROLLNO": (r.rollno or "").strip(),
                    "OMR_NO": omr_no,
                    "OMR_SR": omr_sr,
                    "SEQUENCE_NO": seq_no,
                    "STARTING_OMR_NO": paper_start_omr if cfg.enable_omr_generation else None,
                }
            )

        paper_summaries.append(
            {
                "PAPER_CODE": pcode,
                "PAPER_NAME": paper_name,
                "COUNT": len(group),
                "STARTING_OMR_NO": paper_start_omr if cfg.enable_omr_generation else None,
                "ENDING_OMR_NO": omr_allocs[-1][0] if omr_allocs else None,
            }
        )

    if preview:
        sample = generated_rows if len(generated_rows) <= 200 else (generated_rows[:120] + generated_rows[-30:])
        return {
            "Preview": True,
            "ProjectId": project_id,
            "WorkflowType": "ROLL_NUMBER_BASED",
            "SortOrder": cleaned_sort,
            "TotalRecords": len(generated_rows),
            "PaperSummaries": paper_summaries,
            "PreviewRows": sample,
            "Truncated": len(generated_rows) > len(sample),
        }

    now = datetime.now(timezone.utc)
    user_label = performed_by or "Operator"
    cc_objects: List[CopyCoding] = []
    for row in generated_rows:
        cc_objects.append(
            CopyCoding(
                project_id=project_id,
                paper_code=row["PAPER_CODE"],
                paper_name=row["PAPER_NAME"],
                rollno=row["ROLLNO"],
                bcode=row["ROLLNO"],
                barcode=row["ROLLNO"],
                center_code=row["CENTER_CODE"],
                course_id=row["COURSE_ID"],
                college_id=row["COLLEGE_ID"],
                omr_no=row["OMR_NO"],
                omr_sr=str(row["OMR_SR"]) if row["OMR_SR"] is not None else None,
                starting_omr_no=row["STARTING_OMR_NO"],
                workflow_type="ROLL_NUMBER_BASED",
                status="CONFIRMED",
                crat=now,
                crby=user_label,
                adm_session=proj.exam_session,
                cd_type="ROLL_NUMBER_BASED",
            )
        )
    db.add_all(cc_objects)
    db.flush()

    if cfg.enable_omr_generation:
        omr_objects = [
            OMRMapping(
                project_id=project_id,
                copy_coding_id=cc_obj.id,
                paper_code=cc_obj.paper_code,
                copy_code=None,
                rollno=cc_obj.rollno,
                starting_omr_no=cc_obj.starting_omr_no or "100000",
                omr_no=cc_obj.omr_no,
                omr_sr=int(cc_obj.omr_sr),
                sequence_no=generated_rows[idx]["SEQUENCE_NO"],
                created_by=user_label,
                created_at=now,
            )
            for idx, cc_obj in enumerate(cc_objects)
        ]
        db.add_all(omr_objects)

    log_project_audit(
        db,
        project_id=project_id,
        operation="GENERATE_ROLLNO_COPY_CODING",
        module="COPY_CODING",
        entity_id=paper_code or "ALL_PAPERS",
        performed_by=user_label,
        updated_value={"SortOrder": cleaned_sort, "GeneratedCount": len(generated_rows), "Papers": paper_summaries},
    )
    db.commit()

    return {
        "Preview": False,
        "ProjectId": project_id,
        "WorkflowType": "ROLL_NUMBER_BASED",
        "SortOrder": cleaned_sort,
        "GeneratedCount": len(generated_rows),
        "PaperSummaries": paper_summaries,
        "Message": f"Generated {len(generated_rows)} Roll Number-based copy coding records.",
    }


def list_copy_coding_records(
    db: Session,
    project_id: int,
    *,
    paper_code: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    get_project_or_404(db, project_id)
    query = db.query(CopyCoding).filter(CopyCoding.project_id == project_id)
    if paper_code and paper_code.strip():
        query = query.filter(CopyCoding.paper_code == paper_code.strip())
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                CopyCoding.bcode.ilike(term),
                CopyCoding.rollno.ilike(term),
                CopyCoding.paper_code.ilike(term),
                CopyCoding.omr_no.ilike(term),
            )
        )
    total = query.count()
    items = (
        query.order_by(CopyCoding.paper_code.asc(), CopyCoding.id.asc())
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


def get_award_sheets_for_print(
    db: Session,
    project_id: int,
    *,
    omr_from: str,
    omr_to: Optional[str] = None,
    coding_type: Optional[str] = None,
    paper_code: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Build structured OMR Award Sheet pages (25 rows per OMR No.) for a requested OMR No. range.
    """
    proj = get_project_or_404(db, project_id)
    start_val = validate_starting_omr_no(omr_from)
    end_clean = (omr_to or "").strip() or omr_from.strip()
    end_val = validate_starting_omr_no(end_clean)
    if end_val < start_val:
        raise ValueError("OMR No. To must be greater than or equal to OMR No. From.")
    if (end_val - start_val) > 500:
        raise ValueError("Please print at most 500 OMR sheets at a time.")

    omr_from_str = f"{start_val:06d}"
    omr_to_str = f"{end_val:06d}"

    query = db.query(CopyCoding).filter(
        CopyCoding.project_id == project_id,
        CopyCoding.omr_no >= omr_from_str,
        CopyCoding.omr_no <= omr_to_str,
    )
    if paper_code and paper_code.strip():
        query = query.filter(CopyCoding.paper_code == paper_code.strip())
    if coding_type and coding_type.strip() and coding_type.strip().upper() != "ALL":
        ct = coding_type.strip()
        if ct.lower() == "award sheet":
            query = query.filter(
                or_(
                    CopyCoding.cd_type == ct,
                    CopyCoding.cd_type == "STANDARD_COPY_CODING",
                    CopyCoding.cd_type == "THREE_FLAP",
                    CopyCoding.cd_type == "ROLL_NUMBER_BASED",
                    CopyCoding.cd_type.is_(None),
                )
            )
        else:
            query = query.filter(CopyCoding.cd_type == ct)

    rows = query.all()
    if not rows:
        raise LookupError(f"No OMR Award Sheet records found for OMR No. range {omr_from_str} to {omr_to_str}.")

    def _sr_int(rec: CopyCoding) -> int:
        try:
            return int(rec.omr_sr or 0)
        except (TypeError, ValueError):
            return 0

    rows.sort(key=lambda r: ((r.omr_no or ""), _sr_int(r), r.id))

    grouped: Dict[str, List[CopyCoding]] = {}
    for r in rows:
        omr = (r.omr_no or "").strip()
        if omr:
            grouped.setdefault(omr, []).append(r)

    paper_meta_cache: Dict[str, Dict[str, Any]] = {}
    sheets: List[Dict[str, Any]] = []
    for omr_no in sorted(grouped.keys()):
        items = grouped[omr_no]
        first = items[0]
        pcode = (first.paper_code or "").strip()
        if pcode not in paper_meta_cache:
            paper_meta_cache[pcode] = _resolve_paper_metadata(db, project_id, pcode)
        meta = paper_meta_cache[pcode]

        sheets.append(
            {
                "OMR_NO": omr_no,
                "PAPER_CODE": pcode,
                "PAPER_NAME": meta["PAPER_NAME"] or (first.paper_name or ""),
                "PAPER_DISPLAY": meta["PAPER_DISPLAY"],
                "SUB_TYPE": meta["SUB_TYPE"] or "MJC",
                "SUB_NAME": meta["SUB_NAME"],
                "COURSE_SHORT": meta["COURSE_SHORT"],
                "SEMESTER": meta["SEMESTER"],
                "MM": meta["MM"] if meta["MM"] is not None else "",
                "PM": meta["PM"] if meta["PM"] is not None else "",
                "ADM_SESSION": meta["ADM_SESSION"] or first.adm_session or proj.exam_session,
                "CD_TYPE": first.cd_type or "Award Sheet",
                "COUNT": len(items),
                "CODES": [
                    {
                        "OMR_SR": _sr_int(item),
                        "BCODE": (item.bcode or item.barcode or item.rollno or "").strip(),
                        "BARCODE": (item.barcode or "").strip(),
                        "ROLLNO": (item.rollno or "").strip(),
                    }
                    for item in items
                ],
            }
        )

    return {
        "ProjectId": project_id,
        "OMRFrom": omr_from_str,
        "OMRTo": omr_to_str,
        "CodingType": coding_type or "Award Sheet",
        "TotalSheets": len(sheets),
        "TotalCodes": len(rows),
        "Sheets": sheets,
    }
