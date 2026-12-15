import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
from sqlalchemy.orm import Session

from app.models import (
    BarcodeRecord,
    CopyCoding,
    ImageMapping,
    ImageProcessingLog,
    ProcessingException,
)
from app.services.audit_service import log_project_audit
from app.services.dat_decoder import decode_dat_content, resolve_dat_format
from app.services.project_service import get_project_or_404

VALID_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}


def _analyze_barcode_dat_file(
    db: Session,
    project_id: int,
    raw_bytes: bytes,
    filename: str,
    format_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    proj = get_project_or_404(db, project_id)
    cfg = proj.configuration
    if not cfg.enable_barcode_import:
        raise PermissionError("Barcode DAT File Import is disabled in Project Configuration.")

    fmt_spec = resolve_dat_format(cfg.dat_format_config, format_override)

    try:
        text_content = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text_content = raw_bytes.decode("latin-1", errors="replace")

    decoded = decode_dat_content(text_content, fmt_spec)
    if not decoded:
        raise ValueError(f"DAT file '{filename}' contains no data rows.")

    existing_barcodes = {
        (r[0] or "").strip()
        for r in db.query(BarcodeRecord.barcode)
        .filter(BarcodeRecord.project_id == project_id, BarcodeRecord.barcode.isnot(None))
        .all()
    }

    seen_in_file = set()
    ready_rows = []
    duplicate_rows = []
    invalid_rows = []
    classified_rows = []
    preview_rows: List[Dict[str, Any]] = []

    for rec in decoded:
        if not rec.is_valid:
            reason = rec.error_reason or "Invalid DAT record"
            invalid_rows.append(rec)
            classified_rows.append((rec, "INVALID", reason))
            if len(preview_rows) < 150:
                preview_rows.append(
                    {
                        "Line": rec.line_number,
                        "BARCODE": rec.barcode,
                        "PAPER_CODE": rec.paper_code,
                        "ROLLNO": rec.rollno,
                        "Status": "INVALID",
                        "Reason": reason,
                    }
                )
            continue

        b_key = rec.barcode.strip()
        if b_key in seen_in_file or b_key in existing_barcodes:
            reason = (
                "Already imported in project."
                if b_key in existing_barcodes
                else "Duplicate barcode within DAT file."
            )
            duplicate_rows.append(rec)
            classified_rows.append((rec, "DUPLICATE", reason))
            if len(preview_rows) < 150:
                preview_rows.append(
                    {
                        "Line": rec.line_number,
                        "BARCODE": b_key,
                        "PAPER_CODE": rec.paper_code,
                        "ROLLNO": rec.rollno,
                        "Status": "DUPLICATE",
                        "Reason": reason,
                    }
                )
            continue

        seen_in_file.add(b_key)
        ready_rows.append(rec)
        classified_rows.append((rec, "READY", ""))
        if len(preview_rows) < 150:
            preview_rows.append(
                {
                    "Line": rec.line_number,
                    "BARCODE": b_key,
                    "PAPER_CODE": rec.paper_code,
                    "ROLLNO": rec.rollno,
                    "Status": "READY",
                    "Reason": "",
                }
            )

    # Sort all records by BARCODE (with line_number tie-breaker)
    classified_rows.sort(
        key=lambda item: (
            (item[0].barcode or "").strip(),
            (item[0].paper_code or "").strip(),
            (item[0].rollno or "").strip(),
            item[0].line_number,
        )
    )

    raw_sample_lines = [
        {"Line": r.line_number, "Text": r.raw_line, "Length": len(r.raw_line)}
        for r in decoded[:5]
    ]

    return {
        "proj": proj,
        "fmt_spec": fmt_spec,
        "decoded": decoded,
        "ready_rows": ready_rows,
        "duplicate_rows": duplicate_rows,
        "invalid_rows": invalid_rows,
        "classified_rows": classified_rows,
        "preview_rows": preview_rows,
        "raw_sample_lines": raw_sample_lines,
    }


def preview_barcode_dat_file(
    db: Session,
    project_id: int,
    raw_bytes: bytes,
    filename: str,
    *,
    format_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Preview extraction of a .DAT file using a selected format preset/offsets without inserting into DB.
    """
    analyzed = _analyze_barcode_dat_file(db, project_id, raw_bytes, filename, format_override)
    return {
        "ProjectId": project_id,
        "Filename": filename,
        "Format": analyzed["fmt_spec"].to_dict(),
        "TotalLines": len(analyzed["decoded"]),
        "ReadyCount": len(analyzed["ready_rows"]),
        "DuplicateCount": len(analyzed["duplicate_rows"]),
        "InvalidCount": len(analyzed["invalid_rows"]),
        "RawSampleLines": analyzed["raw_sample_lines"],
        "PreviewRows": analyzed["preview_rows"],
        "Truncated": len(analyzed["decoded"]) > len(analyzed["preview_rows"]),
    }


def import_barcode_dat_file(
    db: Session,
    project_id: int,
    raw_bytes: bytes,
    filename: str,
    *,
    format_override: Optional[Dict[str, Any]] = None,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Upload, decode via dat_decoder, and import ALL records (valid, duplicate, and invalid)
    into `barcodes` scoped by `project_id`. `course` is omitted and `folder` is left NULL
    until mapped during image correction.
    """
    analyzed = _analyze_barcode_dat_file(db, project_id, raw_bytes, filename, format_override)
    proj = analyzed["proj"]
    fmt_spec = analyzed["fmt_spec"]
    now = datetime.now(timezone.utc)
    user_label = performed_by or "Operator"

    new_records: List[BarcodeRecord] = []
    exceptions_to_add: List[ProcessingException] = []
    sample_preview: List[Dict[str, Any]] = []

    for rec, row_status, reason in analyzed["classified_rows"]:
        b_key = (rec.barcode or "").strip() or None
        p_key = (rec.paper_code or "").strip() or None
        r_key = (rec.rollno or "").strip() or None

        if row_status in ("INVALID", "DUPLICATE"):
            exceptions_to_add.append(
                ProcessingException(
                    project_id=project_id,
                    stage="DAT_IMPORT",
                    source_reference=f"{filename}:line:{rec.line_number}",
                    detected_value=b_key or r_key or None,
                    reason=reason or "DAT record flagged",
                    status="OPEN",
                    created_at=now,
                )
            )

        br = BarcodeRecord(
            project_id=project_id,
            course=None,
            folder=None,
            barcode=b_key,
            copy_code=b_key,
            paper_code=p_key,
            rollno=r_key,
            reg=None,
            err=None,
            chk=None,
            er1=None,
            er2=None,
            crby=user_label,
            crat=now,
            exam=proj.exam_name,
        )
        new_records.append(br)
        if len(sample_preview) < 50:
            sample_preview.append(
                {
                    "Line": rec.line_number,
                    "PROJECT_ID": project_id,
                    "BARCODE": b_key or "",
                    "PAPER_CODE": p_key or "",
                    "ROLLNO": r_key or "",
                    "Status": row_status,
                }
            )

    if new_records:
        db.add_all(new_records)
    if exceptions_to_add:
        db.add_all(exceptions_to_add)

    summary = {
        "ProjectId": project_id,
        "Filename": filename,
        "Format": fmt_spec.to_dict(),
        "TotalLines": len(analyzed["decoded"]),
        "ImportedCount": len(new_records),
        "ValidCount": len(analyzed["ready_rows"]),
        "DuplicateCount": len(analyzed["duplicate_rows"]),
        "InvalidCount": len(analyzed["invalid_rows"]),
        "FailedCount": 0,
        "SampleImported": sample_preview,
    }
    log_project_audit(
        db,
        project_id=project_id,
        operation="IMPORT_BARCODE_DAT",
        module="BARCODE_IMPORT",
        entity_id=filename,
        performed_by=user_label,
        updated_value={k: v for k, v in summary.items() if k != "SampleImported"},
    )
    db.commit()
    return summary


def detect_barcode_from_image(image_path: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Detect and decode barcode from a scanned flap image.
    Tries optional zxingcpp / pyzbar if installed, and OpenCV BarcodeDetector across rotations.
    Returns (decoded_value, error_reason).
    """
    img = cv2.imread(image_path)
    if img is None:
        return None, "Could not read image file (corrupt or unsupported format)."

    # 1. Optional zxingcpp (handles Code128/Code39/ITF/EAN cleanly if installed)
    try:
        import zxingcpp  # type: ignore

        for candidate in (img, cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE), cv2.rotate(img, cv2.ROTATE_180), cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)):
            results = zxingcpp.read_barcodes(candidate)
            for r in results:
                txt = (r.text or "").strip()
                if txt:
                    return txt, None
    except ImportError:
        pass
    except Exception:
        pass

    # 2. Optional pyzbar if installed
    try:
        from pyzbar.pyzbar import decode as pyzbar_decode  # type: ignore

        for candidate in (img, cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)):
            results = pyzbar_decode(candidate)
            for r in results:
                txt = r.data.decode("utf-8", errors="ignore").strip()
                if txt:
                    return txt, None
    except ImportError:
        pass
    except Exception:
        pass

    # 3. Built-in OpenCV BarcodeDetector (always available)
    try:
        detector = cv2.barcode.BarcodeDetector()
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        candidates = [
            img,
            gray,
            cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE),
            cv2.rotate(img, cv2.ROTATE_180),
            cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE),
        ]
        for cand in candidates:
            ok, decoded_info, _, _ = detector.detectAndDecodeWithType(cand)
            if ok and decoded_info:
                for val in decoded_info:
                    cleaned = (val or "").strip()
                    if cleaned:
                        return cleaned, None
    except Exception as exc:
        return None, f"Barcode detector error: {exc}"

    return None, "No readable barcode detected on flap image."


def _copy_unique_file(src_file: Path, dest_dir: Path, preferred_name: str) -> Path:
    """Copy src_file into dest_dir without overwriting an existing file."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    candidate = dest_dir / preferred_name
    if not candidate.exists():
        shutil.copy2(src_file, candidate)
        return candidate
    stem = Path(preferred_name).stem
    suffix = Path(preferred_name).suffix
    idx = 1
    while True:
        alt = dest_dir / f"{stem}_{idx}{suffix}"
        if not alt.exists():
            shutil.copy2(src_file, alt)
            return alt
        idx += 1


def process_flap_image_correction(
    db: Session,
    project_id: int,
    *,
    source_folder: str,
    output_folder: Optional[str] = None,
    not_found_folder: Optional[str] = None,
    duplicate_folder: Optional[str] = None,
    exception_folder: Optional[str] = None,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Flap Barcode Detection & Image Name Correction:
    1. If image filename stem matches an existing valid barcode in `barcodes`, mark `img='Y'`,
       `folder`, and `img_path` in `barcodes` (no rename needed).
    2. If image filename does not match (wrong name), decode the 11-digit barcode from the image;
       if valid and matched in `barcodes` (by decoded barcode or wrong filename entry), rename the
       image to `<11-digit-barcode><ext>` and update/rename the `barcodes` entry (`barcode`,
       `copy_code`, `img='Y'`, `folder`, `img_path`).
    3. Duplicate images: keep the first image as-is and copy subsequent duplicates to `duplicate_folder`.
    4. Images not found in `barcodes` (or unreadable/non-11-digit): copy to `not_found_folder`.
    5. `barcodes` rows with no matching image are left untouched (status not updated).
    """
    proj = get_project_or_404(db, project_id)
    cfg = proj.configuration
    if not cfg.enable_image_correction or not cfg.enable_barcode_import:
        raise PermissionError("Barcode-Based Image Correction is disabled in Project Configuration.")

    src = Path((source_folder or "").strip())
    if not src.is_dir():
        raise FileNotFoundError(f"Source image folder does not exist: '{source_folder}'.")

    in_place = not (output_folder or "").strip()
    out_dir = src if in_place else Path(output_folder.strip())
    nf_raw = (not_found_folder or exception_folder or "").strip()
    not_found_dir = Path(nf_raw) if nf_raw else (src.parent / f"{src.name}_not_found")
    dup_raw = (duplicate_folder or "").strip()
    duplicate_dir = Path(dup_raw) if dup_raw else (src.parent / f"{src.name}_duplicate")

    if not in_place:
        out_dir.mkdir(parents=True, exist_ok=True)
    not_found_dir.mkdir(parents=True, exist_ok=True)
    duplicate_dir.mkdir(parents=True, exist_ok=True)

    image_files = sorted(
        [p for p in src.iterdir() if p.is_file() and p.suffix.lower() in VALID_IMAGE_EXTENSIONS]
    )

    barcode_rows = (
        db.query(BarcodeRecord)
        .filter(BarcodeRecord.project_id == project_id)
        .all()
    )
    if not barcode_rows:
        raise ValueError("No imported Barcode records found for this project. Import a .DAT file first.")

    expected_digits = int(cfg.total_code_length or 11)

    barcode_lookup: Dict[str, List[BarcodeRecord]] = {}
    for br in barcode_rows:
        if br.barcode:
            barcode_lookup.setdefault(br.barcode.strip().lower(), []).append(br)
        if br.copy_code:
            k = br.copy_code.strip().lower()
            lst = barcode_lookup.setdefault(k, [])
            if br not in lst:
                lst.append(br)

    user_label = performed_by or "Operator"
    now = datetime.now(timezone.utc)

    log_row = ImageProcessingLog(
        project_id=project_id,
        source_folder=str(src),
        output_folder=str(out_dir),
        exception_folder=str(not_found_dir),
        total_images=len(image_files),
        status="RUNNING",
        processed_by=user_label,
        processed_at=now,
    )
    db.add(log_row)
    db.flush()

    corrected = 0
    unchanged = 0
    not_found_count = 0
    duplicate_count = 0
    failed = 0
    matched_record_ids = set()
    seen_barcodes = set()
    mappings: List[ImageMapping] = []
    exceptions: List[ProcessingException] = []
    remaining_files: List[Path] = []

    def _mark_barcodes_matched(records: List[BarcodeRecord], code_val: str, dest_path: Path) -> None:
        for m_br in records:
            m_br.barcode = code_val
            m_br.copy_code = code_val
            m_br.img = "Y"
            m_br.img_path = str(dest_path)
            m_br.folder = out_dir.name[:150]
            matched_record_ids.add(m_br.id)

    # Pass 1: Direct filename match against `barcodes`
    for img_path in image_files:
        stem_clean = img_path.stem.strip()
        stem_key = stem_clean.lower()
        if (
            stem_key in barcode_lookup
            and len(stem_clean) == expected_digits
            and stem_clean.isdigit()
        ):
            matched_list = barcode_lookup[stem_key]
            canonical_code = (matched_list[0].barcode or matched_list[0].copy_code or stem_clean).strip()
            canonical_key = canonical_code.lower()

            if canonical_key in seen_barcodes:
                duplicate_count += 1
                dup_dest = _copy_unique_file(img_path, duplicate_dir, img_path.name)
                reason = f"Duplicate image for barcode '{canonical_code}'. Kept first image; copied duplicate to '{duplicate_dir.name}'."
                mappings.append(
                    ImageMapping(
                        project_id=project_id,
                        log_id=log_row.id,
                        original_filename=img_path.name,
                        corrected_filename=dup_dest.name,
                        original_path=str(img_path),
                        output_path=str(dup_dest),
                        detected_barcode=canonical_code,
                        copy_code=canonical_code,
                        barcode_record_id=matched_list[0].id,
                        status="DUPLICATE",
                        remarks=reason,
                        created_at=now,
                    )
                )
                continue

            seen_barcodes.add(canonical_key)
            if in_place:
                dest_path = img_path
            else:
                dest_path = out_dir / f"{canonical_code}{img_path.suffix}"
                if not dest_path.exists():
                    shutil.copy2(img_path, dest_path)

            _mark_barcodes_matched(matched_list, canonical_code, dest_path)
            unchanged += 1
            mappings.append(
                ImageMapping(
                    project_id=project_id,
                    log_id=log_row.id,
                    original_filename=img_path.name,
                    corrected_filename=dest_path.name,
                    original_path=str(img_path),
                    output_path=str(dest_path),
                    detected_barcode=canonical_code,
                    copy_code=canonical_code,
                    barcode_record_id=matched_list[0].id,
                    status="UNCHANGED",
                    remarks="Filename matched Barcodes table; marked IMG='Y'.",
                    created_at=now,
                )
            )
        else:
            remaining_files.append(img_path)

    # Pass 2: Wrong-named / unmatched-filename images -> decode 11-digit barcode from image
    for img_path in remaining_files:
        decoded_code, decode_err = detect_barcode_from_image(str(img_path))
        code_clean = (decoded_code or "").strip()

        if not code_clean:
            failed += 1
            not_found_count += 1
            nf_dest = _copy_unique_file(img_path, not_found_dir, img_path.name)
            reason = decode_err or "Barcode unreadable on flap image; copied to Not Found folder."
            mappings.append(
                ImageMapping(
                    project_id=project_id,
                    log_id=log_row.id,
                    original_filename=img_path.name,
                    original_path=str(img_path),
                    output_path=str(nf_dest),
                    status="FAILED",
                    remarks=reason,
                    created_at=now,
                )
            )
            exceptions.append(
                ProcessingException(
                    project_id=project_id,
                    stage="IMAGE_CORRECTION",
                    source_reference=str(img_path),
                    detected_value=None,
                    reason=reason,
                    exception_path=str(nf_dest),
                    status="OPEN",
                    created_at=now,
                )
            )
            continue

        if len(code_clean) != expected_digits or not code_clean.isdigit():
            not_found_count += 1
            nf_dest = _copy_unique_file(img_path, not_found_dir, img_path.name)
            reason = (
                f"Decoded barcode '{code_clean}' is not a valid {expected_digits}-digit code; "
                f"copied to Not Found folder."
            )
            mappings.append(
                ImageMapping(
                    project_id=project_id,
                    log_id=log_row.id,
                    original_filename=img_path.name,
                    original_path=str(img_path),
                    output_path=str(nf_dest),
                    detected_barcode=code_clean,
                    status="NOT_FOUND",
                    remarks=reason,
                    created_at=now,
                )
            )
            exceptions.append(
                ProcessingException(
                    project_id=project_id,
                    stage="IMAGE_CORRECTION",
                    source_reference=str(img_path),
                    detected_value=code_clean,
                    reason=reason,
                    exception_path=str(nf_dest),
                    status="OPEN",
                    created_at=now,
                )
            )
            continue

        code_key = code_clean.lower()
        stem_key = img_path.stem.strip().lower()
        matched_list = barcode_lookup.get(code_key) or barcode_lookup.get(stem_key)

        if not matched_list:
            not_found_count += 1
            nf_dest = _copy_unique_file(img_path, not_found_dir, img_path.name)
            reason = f"Decoded barcode '{code_clean}' not found in Barcodes table; copied to Not Found folder."
            mappings.append(
                ImageMapping(
                    project_id=project_id,
                    log_id=log_row.id,
                    original_filename=img_path.name,
                    original_path=str(img_path),
                    output_path=str(nf_dest),
                    detected_barcode=code_clean,
                    status="NOT_FOUND",
                    remarks=reason,
                    created_at=now,
                )
            )
            exceptions.append(
                ProcessingException(
                    project_id=project_id,
                    stage="IMAGE_CORRECTION",
                    source_reference=str(img_path),
                    detected_value=code_clean,
                    reason=reason,
                    exception_path=str(nf_dest),
                    status="OPEN",
                    created_at=now,
                )
            )
            continue

        if code_key in seen_barcodes:
            duplicate_count += 1
            dup_dest = _copy_unique_file(img_path, duplicate_dir, img_path.name)
            reason = f"Duplicate image for barcode '{code_clean}'. Kept first image; copied duplicate to '{duplicate_dir.name}'."
            mappings.append(
                ImageMapping(
                    project_id=project_id,
                    log_id=log_row.id,
                    original_filename=img_path.name,
                    corrected_filename=dup_dest.name,
                    original_path=str(img_path),
                    output_path=str(dup_dest),
                    detected_barcode=code_clean,
                    copy_code=code_clean,
                    barcode_record_id=matched_list[0].id,
                    status="DUPLICATE",
                    remarks=reason,
                    created_at=now,
                )
            )
            continue

        target_filename = f"{code_clean}{img_path.suffix}"
        if in_place:
            dest_path = src / target_filename
            if dest_path.exists() and dest_path.resolve() != img_path.resolve():
                duplicate_count += 1
                dup_dest = _copy_unique_file(img_path, duplicate_dir, img_path.name)
                reason = f"Target '{target_filename}' already exists in folder; copied duplicate to '{duplicate_dir.name}'."
                mappings.append(
                    ImageMapping(
                        project_id=project_id,
                        log_id=log_row.id,
                        original_filename=img_path.name,
                        corrected_filename=dup_dest.name,
                        original_path=str(img_path),
                        output_path=str(dup_dest),
                        detected_barcode=code_clean,
                        copy_code=code_clean,
                        barcode_record_id=matched_list[0].id,
                        status="DUPLICATE",
                        remarks=reason,
                        created_at=now,
                    )
                )
                continue
            if dest_path.resolve() != img_path.resolve():
                img_path.rename(dest_path)
        else:
            dest_path = out_dir / target_filename
            if dest_path.exists():
                duplicate_count += 1
                dup_dest = _copy_unique_file(img_path, duplicate_dir, img_path.name)
                reason = f"Target '{target_filename}' already exists in output folder; copied duplicate to '{duplicate_dir.name}'."
                mappings.append(
                    ImageMapping(
                        project_id=project_id,
                        log_id=log_row.id,
                        original_filename=img_path.name,
                        corrected_filename=dup_dest.name,
                        original_path=str(img_path),
                        output_path=str(dup_dest),
                        detected_barcode=code_clean,
                        copy_code=code_clean,
                        barcode_record_id=matched_list[0].id,
                        status="DUPLICATE",
                        remarks=reason,
                        created_at=now,
                    )
                )
                continue
            shutil.copy2(img_path, dest_path)

        seen_barcodes.add(code_key)
        _mark_barcodes_matched(matched_list, code_clean, dest_path)
        corrected += 1
        mappings.append(
            ImageMapping(
                project_id=project_id,
                log_id=log_row.id,
                original_filename=img_path.name,
                corrected_filename=target_filename,
                original_path=str(img_path),
                output_path=str(dest_path),
                detected_barcode=code_clean,
                copy_code=code_clean,
                barcode_record_id=matched_list[0].id,
                status="CORRECTED",
                remarks=f"Renamed '{img_path.name}' -> '{target_filename}' and updated Barcodes table.",
                created_at=now,
            )
        )

    # Leave unmatched rows in `barcodes` untouched (do NOT update status); compute missing count for summary only
    missing_count = sum(
        1 for br in barcode_rows if br.id not in matched_record_ids and not br.img_path
    )

    log_row.corrected_count = corrected
    log_row.unchanged_count = unchanged
    log_row.unmatched_count = not_found_count
    log_row.missing_count = missing_count
    log_row.failed_count = failed
    log_row.status = "COMPLETED"
    log_row.details_json = {
        "TotalImages": len(image_files),
        "Corrected": corrected,
        "Unchanged": unchanged,
        "NotFound": not_found_count,
        "DuplicateCount": duplicate_count,
        "MissingFlapImages": missing_count,
        "Failed": failed,
        "NotFoundFolder": str(not_found_dir),
        "DuplicateFolder": str(duplicate_dir),
        "InPlace": in_place,
    }

    if mappings:
        db.add_all(mappings)
    if exceptions:
        db.add_all(exceptions)

    log_project_audit(
        db,
        project_id=project_id,
        operation="PROCESS_IMAGE_CORRECTION",
        module="IMAGE_CORRECTION",
        entity_id=str(log_row.id),
        performed_by=user_label,
        updated_value=log_row.details_json,
    )
    db.commit()
    db.refresh(log_row)

    return {
        "Log": log_row.to_dict(),
        "Mappings": [m.to_dict() for m in mappings[:200]],
    }
