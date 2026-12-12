from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import CopyCoding, CopyReceiving, ExamCentre, ExamForm, ExamMark, RegData, Scheme
from app.services.audit_service import log_project_audit
from app.services.project_service import (
    get_project_centres,
    get_project_or_404,
    get_project_papers,
    resolve_paper_name,
)


def format_course_short(course_name: Optional[str], course_shrt: Optional[str] = None) -> str:
    if course_shrt and course_shrt.strip():
        return course_shrt.strip()
    name = (course_name or "").strip().upper()
    if not name:
        return ""
    if "BACHELOR OF SCIENCE" in name or name in ("B.SC", "B.SC.", "BSC"):
        return "B.Sc."
    if "BACHELOR OF ARTS" in name or name in ("B.A", "B.A.", "BA"):
        return "B.A."
    if "BACHELOR OF COMMERCE" in name or name in ("B.COM", "B.COM.", "BCOM"):
        return "B.Com."
    if "COMPUTER APPLICATION" in name or "BCA" in name:
        return "BCA"
    if "MASTER OF ARTS" in name or name.startswith("M.A"):
        return "M.A."
    if "MASTER OF SCIENCE" in name or name.startswith("M.SC"):
        return "M.Sc."
    if "MASTER OF COMMERCE" in name or name.startswith("M.COM"):
        return "M.Com."
    return (course_name or "").strip()


def format_paper_display(
    paper_code: str,
    *,
    course_name: Optional[str] = None,
    course_shrt: Optional[str] = None,
    semester: Optional[str] = None,
    sub_type: Optional[str] = None,
    sub_name: Optional[str] = None,
    paper_name: Optional[str] = None,
) -> str:
    c_short = format_course_short(course_name, course_shrt)
    sem = (semester or "").strip()
    stype = (sub_type or "").strip()
    sname = (sub_name or "").strip()
    pname = (paper_name or "").strip()

    parts = [paper_code]
    course_sem = ""
    if c_short and sem:
        course_sem = f"{c_short}(Sem-{sem})"
    elif c_short:
        course_sem = c_short
    elif sem:
        course_sem = f"Sem-{sem}"

    subj_parts = [p for p in [stype, sname] if p]
    subj_str = "-".join(subj_parts)
    detail = " ".join(p for p in [course_sem, subj_str] if p)
    if pname and pname.lower() != sname.lower():
        detail = f"{detail}({pname})" if detail else pname

    if detail:
        parts.append(detail)
    return "-".join(parts)


def _exam_marks_coding_query(db: Session):
    """
    Query ExamMark rows eligible for Copy Coding.
    If any ExamMark rows have COADING='Y', restrict to COADING='Y';
    otherwise include all ExamMark rows that have centre & paper codes.
    """
    has_coading_flag = (
        db.query(ExamMark.id)
        .filter(func.upper(ExamMark.coading) == "Y")
        .first()
        is not None
    )
    q = db.query(ExamMark)
    if has_coading_flag:
        q = q.filter(func.upper(ExamMark.coading) == "Y")
    return q


def _get_applicable_candidate_count(
    db: Session, project_id: int, center_code: str, paper_code: str
) -> Optional[int]:
    """
    Determine applicable candidate count for (centre, paper_code) from ExamMark, RegData, or ExamForm.
    Returns None if no master records exist for that pair yet.
    """
    em_count = int(
        _exam_marks_coding_query(db)
        .filter(
            ExamMark.center_id == center_code,
            ExamMark.paper_code == paper_code,
        )
        .with_entities(func.count(ExamMark.id))
        .scalar()
        or 0
    )
    if em_count > 0:
        return em_count

    reg_q = db.query(func.count(RegData.id)).filter(
        or_(RegData.project_id == project_id, RegData.project_id.is_(None)),
        RegData.center_id == center_code,
        or_(RegData.paper_code == paper_code, RegData.pcode == paper_code),
    )
    reg_count = int(reg_q.scalar() or 0)
    if reg_count > 0:
        return reg_count

    ef_count = int(
        db.query(func.count(ExamForm.id))
        .filter(
            ExamForm.center_id == center_code,
            ExamForm.paper_code == paper_code,
        )
        .scalar()
        or 0
    )
    return ef_count if ef_count > 0 else None


def get_expected_centres_by_paper(
    db: Session, project_id: int, paper_codes: Optional[List[str]] = None
) -> Dict[str, Dict[str, Any]]:
    """
    Determine the expected centres and expected candidate counts for each paper_code.
    Checks ExamMark (coding query) first, then falls back to RegData, ExamForm, and project ExamCentre.
    """
    target_codes: Optional[List[str]] = None
    if paper_codes is not None:
        target_codes = sorted({(p or "").strip() for p in paper_codes if (p or "").strip()})
        if not target_codes:
            return {}

    result: Dict[str, Dict[str, Any]] = {}

    em_q = _exam_marks_coding_query(db).filter(
        ExamMark.paper_code.isnot(None),
        ExamMark.paper_code != "",
        ExamMark.center_id.isnot(None),
        ExamMark.center_id != "",
    )
    if target_codes is not None:
        em_q = em_q.filter(ExamMark.paper_code.in_(target_codes))

    for pcode_raw, cid_raw, cnt in (
        em_q.with_entities(
            ExamMark.paper_code,
            ExamMark.center_id,
            func.count(ExamMark.id).label("cnt"),
        )
        .group_by(ExamMark.paper_code, ExamMark.center_id)
        .all()
    ):
        pcode = (pcode_raw or "").strip()
        cid = (cid_raw or "").strip()
        if not pcode or not cid:
            continue
        entry = result.setdefault(pcode, {"centres": set(), "expected_copies": 0, "source": "exam_marks"})
        entry["centres"].add(cid)
        entry["expected_copies"] += int(cnt or 0)

    remaining = [p for p in target_codes if p not in result] if target_codes is not None else None
    if remaining is None or remaining:
        has_scoped_reg = (
            db.query(func.count(RegData.id)).filter(RegData.project_id == project_id).scalar() or 0
        ) > 0
        reg_q = db.query(
            RegData.paper_code,
            RegData.pcode,
            RegData.center_id,
            func.count(RegData.id).label("cnt"),
        ).filter(
            RegData.project_id == project_id if has_scoped_reg else RegData.project_id.is_(None),
            RegData.center_id.isnot(None),
            RegData.center_id != "",
        )
        if remaining is not None:
            reg_q = reg_q.filter(or_(RegData.paper_code.in_(remaining), RegData.pcode.in_(remaining)))

        for p1, p2, cid_raw, cnt in reg_q.group_by(
            RegData.paper_code, RegData.pcode, RegData.center_id
        ).all():
            pcode = (p1 or p2 or "").strip()
            cid = (cid_raw or "").strip()
            if not pcode or not cid:
                continue
            if pcode in result and result[pcode]["source"] == "exam_marks":
                continue
            if remaining is not None and pcode not in remaining:
                continue
            entry = result.setdefault(pcode, {"centres": set(), "expected_copies": 0, "source": "regdata"})
            entry["centres"].add(cid)
            entry["expected_copies"] += int(cnt or 0)

    remaining = [p for p in target_codes if p not in result] if target_codes is not None else None
    if remaining is None or remaining:
        ef_q = db.query(
            ExamForm.paper_code,
            ExamForm.center_id,
            func.count(ExamForm.id).label("cnt"),
        ).filter(
            ExamForm.paper_code.isnot(None),
            ExamForm.paper_code != "",
            ExamForm.center_id.isnot(None),
            ExamForm.center_id != "",
        )
        if remaining is not None:
            ef_q = ef_q.filter(ExamForm.paper_code.in_(remaining))

        for pcode_raw, cid_raw, cnt in ef_q.group_by(ExamForm.paper_code, ExamForm.center_id).all():
            pcode = (pcode_raw or "").strip()
            cid = (cid_raw or "").strip()
            if not pcode or not cid or pcode in result:
                continue
            entry = result.setdefault(pcode, {"centres": set(), "expected_copies": 0, "source": "exam_form"})
            entry["centres"].add(cid)
            entry["expected_copies"] += int(cnt or 0)

    if target_codes is not None:
        still_missing = [p for p in target_codes if p not in result]
        if still_missing:
            proj_centres = {
                (r[0] or "").strip()
                for r in db.query(ExamCentre.centre_id)
                .filter(
                    ExamCentre.project_id == project_id,
                    ExamCentre.centre_id.isnot(None),
                    ExamCentre.centre_id != "",
                )
                .all()
                if (r[0] or "").strip()
            }
            if proj_centres:
                for pcode in still_missing:
                    result[pcode] = {
                        "centres": set(proj_centres),
                        "expected_copies": None,
                        "source": "exam_centre",
                    }

    return result


def get_paper_centre_completion(db: Session, project_id: int, paper_code: str) -> Dict[str, Any]:
    """
    Check whether all expected centres for `paper_code` have completed Copy Receiving.
    """
    p_code = (paper_code or "").strip()
    expected_map = get_expected_centres_by_paper(db, project_id, [p_code])
    exp_info = expected_map.get(p_code)

    received_centres: Set[str] = {
        (r[0] or "").strip()
        for r in db.query(CopyReceiving.center_code)
        .filter(
            CopyReceiving.project_id == project_id,
            CopyReceiving.paper_code == p_code,
            CopyReceiving.center_code.isnot(None),
            CopyReceiving.center_code != "",
        )
        .distinct()
        .all()
        if (r[0] or "").strip()
    }

    expected_centres: Set[str] = set(exp_info["centres"]) if exp_info else set(received_centres)
    missing_centres = sorted(expected_centres - received_centres)
    expected_count = len(expected_centres) if expected_centres else len(received_centres)

    return {
        "paper_code": p_code,
        "expected_centres": sorted(expected_centres),
        "received_centres": sorted(received_centres),
        "missing_centres": missing_centres,
        "expected_centres_count": expected_count,
        "received_centres_count": len(received_centres),
        "pending_centres_count": len(missing_centres),
        "expected_copies": exp_info["expected_copies"] if exp_info else None,
        "all_centres_received": len(received_centres) > 0 and len(missing_centres) == 0,
    }


def get_copy_workflow_stats(db: Session, project_id: int) -> Dict[str, Any]:
    get_project_or_404(db, project_id)

    em_q = _exam_marks_coding_query(db)
    total_copies = int(em_q.with_entities(func.count(ExamMark.id)).scalar() or 0)
    total_students = int(
        em_q.with_entities(func.count(func.distinct(func.coalesce(ExamMark.enroll_no, ExamMark.rollno)))).scalar()
        or 0
    )

    if total_copies == 0:
        reg_q = db.query(RegData).filter(
            or_(RegData.project_id == project_id, RegData.project_id.is_(None))
        )
        total_copies = int(reg_q.with_entities(func.count(RegData.id)).scalar() or 0)
        total_students = int(
            reg_q.with_entities(func.count(func.distinct(RegData.rollno))).scalar() or 0
        )

    total_received = int(
        db.query(func.coalesce(func.sum(CopyReceiving.copy), 0))
        .filter(CopyReceiving.project_id == project_id)
        .scalar()
        or 0
    )
    total_absent = int(
        db.query(func.coalesce(func.sum(CopyReceiving.absent), 0))
        .filter(CopyReceiving.project_id == project_id)
        .scalar()
        or 0
    )
    total_coding_completed = int(
        db.query(func.count(CopyCoding.id))
        .filter(CopyCoding.project_id == project_id)
        .scalar()
        or 0
    )

    return {
        "TotalStudents": total_students,
        "TotalCopies": total_copies,
        "TotalCopiesReceived": total_received,
        "TotalAbsent": total_absent,
        "TotalCodingCompleted": total_coding_completed,
    }


def get_receiving_centres(db: Session, project_id: int) -> List[Dict[str, Any]]:
    """
    Return distinct centres whose data exists in exam_marks (for Copy Receiving Entry),
    falling back to project/global ExamCentre rows if exam_marks has no records.
    """
    get_project_or_404(db, project_id)
    rows = (
        _exam_marks_coding_query(db)
        .filter(ExamMark.center_id.isnot(None), ExamMark.center_id != "")
        .with_entities(
            ExamMark.center_id,
            func.max(ExamMark.center_name).label("center_name"),
            func.count(ExamMark.id).label("copies_count"),
        )
        .group_by(ExamMark.center_id)
        .order_by(ExamMark.center_id.asc())
        .all()
    )
    if rows:
        return [
            {
                "CENTRE_ID": (r.center_id or "").strip(),
                "CENTRE_NAME": (r.center_name or "").strip() or f"Centre {r.center_id}",
                "DISPLAY_LABEL": f"{(r.center_id or '').strip()} / {(r.center_name or '').strip() or f'Centre {r.center_id}'}",
                "COPIES_COUNT": int(r.copies_count or 0),
                "SOURCE": "exam_marks",
            }
            for r in rows
            if (r.center_id or "").strip()
        ]

    centres = get_project_centres(db, project_id)
    for c in centres:
        c["DISPLAY_LABEL"] = f"{c['CENTRE_ID']} / {c['CENTRE_NAME']}"
        c["SOURCE"] = "exam_centre"
    return centres


def get_receiving_papers(
    db: Session, project_id: int, center_code: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Return distinct papers from exam_marks (filtered by center_code if supplied),
    enriched with expected candidate counts and existing CopyReceiving entries.
    Falls back to Scheme/project papers if exam_marks has no matching records.
    """
    get_project_or_404(db, project_id)
    q = _exam_marks_coding_query(db).filter(
        ExamMark.paper_code.isnot(None), ExamMark.paper_code != ""
    )
    c_clean = (center_code or "").strip()
    if c_clean:
        q = q.filter(ExamMark.center_id == c_clean)

    rows = (
        q.with_entities(
            ExamMark.paper_code,
            func.max(ExamMark.paper_name).label("paper_name"),
            func.max(ExamMark.sub_code).label("sub_code"),
            func.max(ExamMark.sub_name).label("sub_name"),
            func.max(ExamMark.sub_type).label("sub_type"),
            func.max(ExamMark.course_name).label("course_name"),
            func.max(ExamMark.course_shrt).label("course_shrt"),
            func.max(ExamMark.semester).label("semester"),
            func.max(ExamMark.mm).label("mm"),
            func.max(ExamMark.pm).label("pm"),
            func.max(ExamMark.adm_session).label("adm_session"),
            func.count(ExamMark.id).label("expected_copies"),
        )
        .group_by(ExamMark.paper_code)
        .order_by(ExamMark.paper_code.asc())
        .all()
    )

    existing_recv: Dict[str, CopyReceiving] = {}
    if c_clean:
        for rec in (
            db.query(CopyReceiving)
            .filter(
                CopyReceiving.project_id == project_id,
                CopyReceiving.center_code == c_clean,
            )
            .all()
        ):
            if rec.paper_code:
                existing_recv[rec.paper_code.strip()] = rec

    if rows:
        papers: List[Dict[str, Any]] = []
        for r in rows:
            pcode = (r.paper_code or "").strip()
            if not pcode:
                continue
            rec = existing_recv.get(pcode)
            display_label = format_paper_display(
                pcode,
                course_name=r.course_name,
                course_shrt=r.course_shrt,
                semester=r.semester,
                sub_type=r.sub_type,
                sub_name=r.sub_name,
                paper_name=r.paper_name,
            )
            papers.append(
                {
                    "PAP_CODE": pcode,
                    "PAP_NAME": (r.paper_name or r.sub_name or "").strip() or f"Paper {pcode}",
                    "SUB_CODE": (r.sub_code or "").strip(),
                    "SUB_NAME": (r.sub_name or "").strip(),
                    "SUB_TYPE": (r.sub_type or "").strip(),
                    "COURSE_NAME": (r.course_name or "").strip(),
                    "COURSE_SHORT": format_course_short(r.course_name, r.course_shrt),
                    "SEMESTER": (r.semester or "").strip(),
                    "MM": r.mm,
                    "PM": r.pm,
                    "ADM_SESSION": (r.adm_session or "").strip(),
                    "EXPECTED_COPIES": int(r.expected_copies or 0),
                    "DISPLAY_LABEL": display_label,
                    "ALREADY_RECEIVED": rec is not None,
                    "RECEIVED_COPY": rec.copy if rec else None,
                    "RECEIVED_ABSENT": rec.absent if rec else None,
                    "RECEIVED_ID": rec.id if rec else None,
                }
            )
        return papers

    fallback = get_project_papers(db, project_id)
    for p in fallback:
        rec = existing_recv.get(p["PAP_CODE"])
        p["DISPLAY_LABEL"] = format_paper_display(
            p["PAP_CODE"],
            course_name=p.get("COURSE_NAME"),
            semester=p.get("SEMESTER"),
            paper_name=p.get("PAP_NAME"),
        )
        p["EXPECTED_COPIES"] = None
        p["ALREADY_RECEIVED"] = rec is not None
        p["RECEIVED_COPY"] = rec.copy if rec else None
        p["RECEIVED_ABSENT"] = rec.absent if rec else None
        p["RECEIVED_ID"] = rec.id if rec else None
    return fallback


def _ensure_receiving_enabled(db: Session, project_id: int):
    proj = get_project_or_404(db, project_id)
    cfg = proj.configuration
    if not cfg.enable_copy_receiving:
        raise PermissionError(
            f"Copy Receiving is disabled in Project Configuration for '{proj.project_name}'."
        )
    return proj


def _resolve_exam_mark_paper_name(db: Session, paper_code: str) -> Optional[str]:
    row = (
        db.query(ExamMark.paper_name, ExamMark.sub_name)
        .filter(ExamMark.paper_code == paper_code)
        .first()
    )
    if row:
        return (row.paper_name or row.sub_name or "").strip() or None
    return None


def list_copy_receiving(
    db: Session,
    project_id: int,
    center_code: Optional[str] = None,
    paper_code: Optional[str] = None,
) -> List[Dict[str, Any]]:
    get_project_or_404(db, project_id)
    query = db.query(CopyReceiving).filter(CopyReceiving.project_id == project_id)
    if center_code and center_code.strip():
        query = query.filter(CopyReceiving.center_code == center_code.strip())
    if paper_code and paper_code.strip():
        query = query.filter(CopyReceiving.paper_code == paper_code.strip())

    rows = query.order_by(CopyReceiving.id.desc()).all()
    centre_map = {c["CENTRE_ID"]: c["CENTRE_NAME"] for c in get_receiving_centres(db, project_id)}
    # Merge fallback ExamCentre names if any
    for c in get_project_centres(db, project_id):
        centre_map.setdefault(c["CENTRE_ID"], c["CENTRE_NAME"])

    result: List[Dict[str, Any]] = []
    for r in rows:
        item = r.to_dict()
        item["CENTER_NAME"] = centre_map.get(r.center_code or "", "")
        if not item.get("PAPER_NAME") and r.paper_code:
            item["PAPER_NAME"] = (
                resolve_paper_name(db, project_id, r.paper_code)
                or _resolve_exam_mark_paper_name(db, r.paper_code)
                or ""
            )
        result.append(item)
    return result


def create_copy_receiving(
    db: Session,
    project_id: int,
    *,
    center_code: str,
    paper_code: str,
    copy_count: int,
    absent_count: int,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    _ensure_receiving_enabled(db, project_id)

    c_code = (center_code or "").strip()
    p_code = (paper_code or "").strip()
    if not c_code or not p_code:
        raise ValueError("Centre and Paper Code are required.")

    valid_centres = {c["CENTRE_ID"] for c in get_receiving_centres(db, project_id)}
    if not valid_centres:
        valid_centres = {c["CENTRE_ID"] for c in get_project_centres(db, project_id)}
    if valid_centres and c_code not in valid_centres:
        raise ValueError(f"Centre '{c_code}' is not associated with this project / exam marks.")

    valid_papers = {p["PAP_CODE"]: p["PAP_NAME"] for p in get_receiving_papers(db, project_id, c_code)}
    if not valid_papers:
        valid_papers = {p["PAP_CODE"]: p["PAP_NAME"] for p in get_project_papers(db, project_id)}
    if valid_papers and p_code not in valid_papers:
        raise ValueError(f"Paper Code '{p_code}' is not associated with Centre '{c_code}' / this project.")

    if copy_count < 0 or absent_count < 0:
        raise ValueError("Number of Copies Received and Absentees must be non-negative integers.")

    applicable_count = _get_applicable_candidate_count(db, project_id, c_code, p_code)
    if applicable_count is not None and absent_count > applicable_count:
        raise ValueError(
            f"Absentees ({absent_count}) cannot exceed applicable candidate count ({applicable_count}) for Centre {c_code}, Paper {p_code}."
        )
    if applicable_count is not None and (copy_count + absent_count) > applicable_count:
        raise ValueError(
            f"Copies Received ({copy_count}) + Absentees ({absent_count}) cannot exceed applicable candidate count ({applicable_count})."
        )

    existing = (
        db.query(CopyReceiving)
        .filter(
            CopyReceiving.project_id == project_id,
            CopyReceiving.center_code == c_code,
            CopyReceiving.paper_code == p_code,
        )
        .first()
    )
    if existing:
        raise ValueError(
            f"Copy receiving entry already exists for Centre '{c_code}' and Paper '{p_code}'. Please edit the existing entry instead."
        )

    paper_name = (
        valid_papers.get(p_code)
        or resolve_paper_name(db, project_id, p_code)
        or _resolve_exam_mark_paper_name(db, p_code)
        or ""
    )
    now = datetime.now(timezone.utc)
    rec = CopyReceiving(
        project_id=project_id,
        center_code=c_code,
        paper_code=p_code,
        paper_name=paper_name,
        copy=int(copy_count),
        absent=int(absent_count),
        rec_by=performed_by or "Operator",
        rec_at=now,
        updated_by=performed_by or "Operator",
        updated_at=now,
    )
    db.add(rec)
    db.flush()

    log_project_audit(
        db,
        project_id=project_id,
        operation="CREATE_COPY_RECEIVING",
        module="COPY_RECEIVING",
        entity_id=str(rec.id),
        performed_by=performed_by,
        updated_value=rec.to_dict(),
    )
    db.commit()
    db.refresh(rec)
    out = rec.to_dict()
    out["APPLICABLE_CANDIDATES"] = applicable_count
    return out


def update_copy_receiving(
    db: Session,
    project_id: int,
    record_id: int,
    *,
    copy_count: int,
    absent_count: int,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    _ensure_receiving_enabled(db, project_id)
    rec = (
        db.query(CopyReceiving)
        .filter(CopyReceiving.id == record_id, CopyReceiving.project_id == project_id)
        .first()
    )
    if not rec:
        raise LookupError(f"Copy receiving record {record_id} not found for this project.")

    has_coding = (
        db.query(CopyCoding.id)
        .filter(CopyCoding.project_id == project_id, CopyCoding.paper_code == rec.paper_code)
        .first()
        is not None
    )
    if has_coding:
        raise ValueError(
            f"Cannot update Copy Receiving for Paper '{rec.paper_code}' because OMR / Copy Coding has already been generated."
        )

    if copy_count < 0 or absent_count < 0:
        raise ValueError("Number of Copies Received and Absentees must be non-negative integers.")

    applicable_count = _get_applicable_candidate_count(
        db, project_id, rec.center_code or "", rec.paper_code or ""
    )
    if applicable_count is not None and absent_count > applicable_count:
        raise ValueError(
            f"Absentees ({absent_count}) cannot exceed applicable candidate count ({applicable_count})."
        )
    if applicable_count is not None and (copy_count + absent_count) > applicable_count:
        raise ValueError(
            f"Copies Received ({copy_count}) + Absentees ({absent_count}) cannot exceed applicable candidate count ({applicable_count})."
        )

    prev = rec.to_dict()
    rec.copy = int(copy_count)
    rec.absent = int(absent_count)
    rec.updated_by = performed_by or "Operator"
    rec.updated_at = datetime.now(timezone.utc)

    log_project_audit(
        db,
        project_id=project_id,
        operation="UPDATE_COPY_RECEIVING",
        module="COPY_RECEIVING",
        entity_id=str(rec.id),
        performed_by=performed_by,
        previous_value=prev,
        updated_value=rec.to_dict(),
    )
    db.commit()
    db.refresh(rec)
    return rec.to_dict()


def delete_copy_receiving(
    db: Session,
    project_id: int,
    record_id: int,
    *,
    performed_by: Optional[str] = None,
) -> None:
    _ensure_receiving_enabled(db, project_id)
    rec = (
        db.query(CopyReceiving)
        .filter(CopyReceiving.id == record_id, CopyReceiving.project_id == project_id)
        .first()
    )
    if not rec:
        raise LookupError(f"Copy receiving record {record_id} not found for this project.")

    has_coding = (
        db.query(CopyCoding.id)
        .filter(CopyCoding.project_id == project_id, CopyCoding.paper_code == rec.paper_code)
        .first()
        is not None
    )
    if has_coding:
        raise ValueError(
            f"Cannot delete Copy Receiving for Paper '{rec.paper_code}' because OMR / Copy Coding has already been generated."
        )

    prev = rec.to_dict()
    db.delete(rec)
    log_project_audit(
        db,
        project_id=project_id,
        operation="DELETE_COPY_RECEIVING",
        module="COPY_RECEIVING",
        entity_id=str(record_id),
        performed_by=performed_by,
        previous_value=prev,
    )
    db.commit()


def get_consolidated_summary(db: Session, project_id: int) -> List[Dict[str, Any]]:
    """
    Consolidated Paper Code-wise copy receiving report across all centres.
    """
    get_project_or_404(db, project_id)
    rows = (
        db.query(
            CopyReceiving.paper_code,
            func.max(CopyReceiving.paper_name).label("paper_name"),
            func.count(func.distinct(CopyReceiving.center_code)).label("centres_count"),
            func.coalesce(func.sum(CopyReceiving.copy), 0).label("total_copies"),
            func.coalesce(func.sum(CopyReceiving.absent), 0).label("total_absent"),
        )
        .filter(CopyReceiving.project_id == project_id)
        .group_by(CopyReceiving.paper_code)
        .order_by(CopyReceiving.paper_code.asc())
        .all()
    )

    coded_counts = dict(
        db.query(CopyCoding.paper_code, func.count(CopyCoding.id))
        .filter(CopyCoding.project_id == project_id)
        .group_by(CopyCoding.paper_code)
        .all()
    )

    received_centres_by_paper: Dict[str, Set[str]] = {}
    for p_raw, c_raw in (
        db.query(CopyReceiving.paper_code, CopyReceiving.center_code)
        .filter(CopyReceiving.project_id == project_id)
        .distinct()
        .all()
    ):
        p = (p_raw or "").strip()
        c = (c_raw or "").strip()
        if p and c:
            received_centres_by_paper.setdefault(p, set()).add(c)

    paper_codes = [(r.paper_code or "").strip() for r in rows if (r.paper_code or "").strip()]
    expected_by_paper = get_expected_centres_by_paper(db, project_id, paper_codes)

    em_meta: Dict[str, Any] = {}
    for er in (
        db.query(
            ExamMark.paper_code,
            func.max(ExamMark.paper_name).label("paper_name"),
            func.max(ExamMark.sub_name).label("sub_name"),
            func.max(ExamMark.sub_type).label("sub_type"),
            func.max(ExamMark.course_name).label("course_name"),
            func.max(ExamMark.course_shrt).label("course_shrt"),
            func.max(ExamMark.semester).label("semester"),
            func.max(ExamMark.mm).label("mm"),
            func.max(ExamMark.adm_session).label("adm_session"),
        )
        .filter(ExamMark.paper_code.isnot(None))
        .group_by(ExamMark.paper_code)
        .all()
    ):
        if er.paper_code:
            em_meta[er.paper_code.strip()] = er

    summary: List[Dict[str, Any]] = []
    for r in rows:
        pcode = (r.paper_code or "").strip()
        meta = em_meta.get(pcode)
        pname = (
            r.paper_name
            or resolve_paper_name(db, project_id, pcode)
            or (meta.paper_name if meta else None)
            or (meta.sub_name if meta else None)
            or ""
        )
        total_copies = int(r.total_copies or 0)
        already_coded = int(coded_counts.get(pcode, 0))
        remaining = max(0, total_copies - already_coded)

        rec_centres = received_centres_by_paper.get(pcode, set())
        exp_info = expected_by_paper.get(pcode)
        exp_centres = set(exp_info["centres"]) if exp_info else set(rec_centres)
        missing_centres = sorted(exp_centres - rec_centres)
        expected_centres_count = len(exp_centres) if exp_centres else len(rec_centres)
        pending_centres_count = len(missing_centres)
        all_centres_received = len(rec_centres) > 0 and pending_centres_count == 0
        ready_for_coding = all_centres_received and total_copies > 0 and already_coded < total_copies

        display_label = format_paper_display(
            pcode,
            course_name=meta.course_name if meta else None,
            course_shrt=meta.course_shrt if meta else None,
            semester=meta.semester if meta else None,
            sub_type=meta.sub_type if meta else None,
            sub_name=meta.sub_name if meta else None,
            paper_name=pname,
        )
        summary.append(
            {
                "PAPER_CODE": pcode,
                "PAPER_NAME": pname,
                "DISPLAY_LABEL": display_label,
                "SUB_TYPE": (meta.sub_type or "").strip() if meta else "",
                "MM": meta.mm if meta else None,
                "ADM_SESSION": (meta.adm_session or "").strip() if meta else "",
                "CENTRES_COUNT": int(r.centres_count or 0),
                "EXPECTED_CENTRES_COUNT": expected_centres_count,
                "PENDING_CENTRES_COUNT": pending_centres_count,
                "PENDING_CENTRES": missing_centres[:20],
                "EXPECTED_COPIES": exp_info["expected_copies"] if exp_info else None,
                "ALL_CENTRES_RECEIVED": all_centres_received,
                "READY_FOR_CODING": ready_for_coding,
                "TOTAL_COPIES": total_copies,
                "TOTAL_ABSENT": int(r.total_absent or 0),
                "GENERATED_COPY_CODES": already_coded,
                "REMAINING_COPIES": remaining,
                "IS_CODED": all_centres_received and already_coded >= total_copies and total_copies > 0,
                "PARTIALLY_CODED": 0 < already_coded < total_copies,
            }
        )
    return summary
