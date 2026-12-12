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
from app.services.dat_decoder import DatFormatSpec, decode_dat_content
from app.services.project_service import get_project_or_404

VALID_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}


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
    Workflow 2 (Section 6.1): Upload, decode via dat_decoder, validate, and import into `barcodes`.
    """
    proj = get_project_or_404(db, project_id)
    cfg = proj.configuration
    if not cfg.enable_barcode_import:
        raise PermissionError("Barcode DAT File Import is disabled in Project Configuration.")

    merged_fmt = {**(cfg.dat_format_config or {}), **(format_override or {})}
    fmt_spec = DatFormatSpec.from_dict(merged_fmt)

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
    inserted = 0
    duplicates = 0
    invalid = 0
    failed = 0
    now = datetime.now(timezone.utc)
    user_label = performed_by or "Operator"

    new_records: List[BarcodeRecord] = []
    exceptions_to_add: List[ProcessingException] = []
    sample_preview: List[Dict[str, Any]] = []

    for rec in decoded:
        if not rec.is_valid:
            invalid += 1
            exceptions_to_add.append(
                ProcessingException(
                    project_id=project_id,
                    stage="DAT_IMPORT",
                    source_reference=f"{filename}:line:{rec.line_number}",
                    detected_value=rec.barcode or rec.rollno or None,
                    reason=rec.error_reason or "Invalid DAT record",
                    status="OPEN",
                    created_at=now,
                )
            )
            continue

        b_key = rec.barcode.strip()
        if b_key in seen_in_file or b_key in existing_barcodes:
            duplicates += 1
            exceptions_to_add.append(
                ProcessingException(
                    project_id=project_id,
                    stage="DAT_IMPORT",
                    source_reference=f"{filename}:line:{rec.line_number}",
                    detected_value=b_key,
                    reason="Duplicate barcode in DAT file or already imported in project.",
                    status="OPEN",
                    created_at=now,
                )
            )
            continue

        seen_in_file.add(b_key)
        br = BarcodeRecord(
            project_id=project_id,
            course=rec.course,
            folder=rec.folder,
            barcode=b_key,
            copy_code=b_key,
            paper_code=rec.paper_code,
            rollno=rec.rollno,
            crby=user_label,
            crat=now,
            exam=proj.exam_name,
        )
        new_records.append(br)
        inserted += 1
        if len(sample_preview) < 50:
            sample_preview.append(
                {
                    "Line": rec.line_number,
                    "COURSE": rec.course,
                    "FOLDER": rec.folder,
                    "BARCODE": b_key,
                    "PAPER_CODE": rec.paper_code,
                    "ROLLNO": rec.rollno,
                }
            )

    if new_records:
        db.add_all(new_records)
    if exceptions_to_add:
        db.add_all(exceptions_to_add)

    summary = {
        "ProjectId": project_id,
        "Filename": filename,
        "TotalLines": len(decoded),
        "ImportedCount": inserted,
        "DuplicateCount": duplicates,
        "InvalidCount": invalid,
        "FailedCount": failed,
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


def _safe_copy_destination(dest_dir: Path, target_filename: str, source_file: Path) -> Tuple[Path, bool]:
    """
    Never overwrite an existing unrelated image (Section 11).
    Returns (destination_path, collision_occurred).
    """
    target_path = dest_dir / target_filename
    if not target_path.exists():
        return target_path, False
    # If the exact same filename already exists in output folder, avoid silent overwrite
    return target_path, True


def process_flap_image_correction(
    db: Session,
    project_id: int,
    *,
    source_folder: str,
    output_folder: Optional[str] = None,
    exception_folder: Optional[str] = None,
    performed_by: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Workflow 2 (Section 6.2-6.6):
    - Scan source_folder for flap images
    - Decode barcode on flap image
    - Search decoded barcode in project's imported Barcodes table (and CopyCoding)
    - Compare filename vs Copy Code; copy & rename into output_folder without overwriting unrelated files
    - Copy unmatched/unreadable images into exception_folder and log exceptions
    - Report missing flap images from Barcodes table
    """
    proj = get_project_or_404(db, project_id)
    cfg = proj.configuration
    if not cfg.enable_image_correction or not cfg.enable_barcode_import:
        raise PermissionError("Barcode-Based Image Correction is disabled in Project Configuration.")

    src = Path((source_folder or "").strip())
    if not src.is_dir():
        raise FileNotFoundError(f"Source image folder does not exist: '{source_folder}'.")

    out_dir = Path((output_folder or "").strip()) if (output_folder or "").strip() else (src.parent / f"{src.name}_corrected")
    exc_dir = Path((exception_folder or "").strip()) if (exception_folder or "").strip() else (src.parent / f"{src.name}_exceptions")
    out_dir.mkdir(parents=True, exist_ok=True)
    exc_dir.mkdir(parents=True, exist_ok=True)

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

    barcode_lookup: Dict[str, BarcodeRecord] = {}
    for br in barcode_rows:
        if br.barcode:
            barcode_lookup[br.barcode.strip().lower()] = br
        if br.copy_code:
            barcode_lookup[br.copy_code.strip().lower()] = br

    copy_coding_set = {
        (r[0] or "").strip().lower()
        for r in db.query(CopyCoding.bcode).filter(CopyCoding.project_id == project_id).all()
        if r[0]
    }

    user_label = performed_by or "Operator"
    now = datetime.now(timezone.utc)

    log_row = ImageProcessingLog(
        project_id=project_id,
        source_folder=str(src),
        output_folder=str(out_dir),
        exception_folder=str(exc_dir),
        total_images=len(image_files),
        status="RUNNING",
        processed_by=user_label,
        processed_at=now,
    )
    db.add(log_row)
    db.flush()

    corrected = 0
    unchanged = 0
    unmatched = 0
    failed = 0
    matched_record_ids = set()
    mappings: List[ImageMapping] = []
    exceptions: List[ProcessingException] = []

    for img_path in image_files:
        decoded_code, decode_err = detect_barcode_from_image(str(img_path))
        if not decoded_code:
            failed += 1
            exc_dest = exc_dir / img_path.name
            if not exc_dest.exists():
                shutil.copy2(img_path, exc_dest)
            reason = decode_err or "Barcode unreadable on flap image."
            mappings.append(
                ImageMapping(
                    project_id=project_id,
                    log_id=log_row.id,
                    original_filename=img_path.name,
                    original_path=str(img_path),
                    output_path=str(exc_dest),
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
                    exception_path=str(exc_dest),
                    status="OPEN",
                    created_at=now,
                )
            )
            continue

        matched_br = barcode_lookup.get(decoded_code.strip().lower())
        if matched_br is None:
            unmatched += 1
            exc_dest = exc_dir / img_path.name
            if not exc_dest.exists():
                shutil.copy2(img_path, exc_dest)
            reason = f"Decoded barcode '{decoded_code}' not found in imported Barcodes table."
            mappings.append(
                ImageMapping(
                    project_id=project_id,
                    log_id=log_row.id,
                    original_filename=img_path.name,
                    original_path=str(img_path),
                    output_path=str(exc_dest),
                    detected_barcode=decoded_code,
                    status="UNMATCHED",
                    remarks=reason,
                    created_at=now,
                )
            )
            exceptions.append(
                ProcessingException(
                    project_id=project_id,
                    stage="IMAGE_CORRECTION",
                    source_reference=str(img_path),
                    detected_value=decoded_code,
                    reason=reason,
                    exception_path=str(exc_dest),
                    status="OPEN",
                    created_at=now,
                )
            )
            continue

        # Authoritative Copy Code (Section 6.4): from Barcodes / CopyCoding
        correct_copy_code = (matched_br.copy_code or matched_br.barcode or decoded_code).strip()
        if copy_coding_set and correct_copy_code.lower() not in copy_coding_set:
            unmatched += 1
            exc_dest = exc_dir / img_path.name
            if not exc_dest.exists():
                shutil.copy2(img_path, exc_dest)
            reason = f"Copy Code '{correct_copy_code}' exists in Barcodes but is missing from generated CopyCoding records."
            mappings.append(
                ImageMapping(
                    project_id=project_id,
                    log_id=log_row.id,
                    original_filename=img_path.name,
                    original_path=str(img_path),
                    output_path=str(exc_dest),
                    detected_barcode=decoded_code,
                    copy_code=correct_copy_code,
                    barcode_record_id=matched_br.id,
                    status="UNMATCHED",
                    remarks=reason,
                    created_at=now,
                )
            )
            exceptions.append(
                ProcessingException(
                    project_id=project_id,
                    stage="IMAGE_CORRECTION",
                    source_reference=str(img_path),
                    detected_value=decoded_code,
                    reason=reason,
                    exception_path=str(exc_dest),
                    status="OPEN",
                    created_at=now,
                )
            )
            continue

        target_filename = f"{correct_copy_code}{img_path.suffix}"
        dest_path, collision = _safe_copy_destination(out_dir, target_filename, img_path)
        if collision:
            failed += 1
            exc_dest = exc_dir / f"COLLISION_{img_path.name}"
            if not exc_dest.exists():
                shutil.copy2(img_path, exc_dest)
            reason = f"Target image '{target_filename}' already exists in output folder; skipped to prevent overwrite."
            mappings.append(
                ImageMapping(
                    project_id=project_id,
                    log_id=log_row.id,
                    original_filename=img_path.name,
                    corrected_filename=target_filename,
                    original_path=str(img_path),
                    output_path=str(exc_dest),
                    detected_barcode=decoded_code,
                    copy_code=correct_copy_code,
                    barcode_record_id=matched_br.id,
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
                    detected_value=decoded_code,
                    reason=reason,
                    exception_path=str(exc_dest),
                    status="OPEN",
                    created_at=now,
                )
            )
            continue

        shutil.copy2(img_path, dest_path)
        is_unchanged = img_path.stem.strip().lower() == correct_copy_code.lower()
        if is_unchanged:
            unchanged += 1
            row_status = "UNCHANGED"
        else:
            corrected += 1
            row_status = "CORRECTED"

        matched_br.img = "Y"
        matched_br.img_path = str(dest_path)
        matched_br.copy_code = correct_copy_code
        matched_record_ids.add(matched_br.id)

        mappings.append(
            ImageMapping(
                project_id=project_id,
                log_id=log_row.id,
                original_filename=img_path.name,
                corrected_filename=target_filename,
                original_path=str(img_path),
                output_path=str(dest_path),
                detected_barcode=decoded_code,
                copy_code=correct_copy_code,
                barcode_record_id=matched_br.id,
                status=row_status,
                remarks="Filename matched Copy Code." if is_unchanged else f"Renamed from '{img_path.name}' to '{target_filename}'.",
                created_at=now,
            )
        )

    # Identify missing flap images (Barcode records in project without matched image)
    missing_count = 0
    for br in barcode_rows:
        if br.id not in matched_record_ids and not br.img_path:
            missing_count += 1
            exceptions.append(
                ProcessingException(
                    project_id=project_id,
                    stage="IMAGE_CORRECTION",
                    source_reference=f"barcodes:{br.id}",
                    detected_value=br.barcode,
                    reason=f"Missing flap image for imported barcode '{br.barcode}' (Paper {br.paper_code}).",
                    status="OPEN",
                    created_at=now,
                )
            )

    log_row.corrected_count = corrected
    log_row.unchanged_count = unchanged
    log_row.unmatched_count = unmatched
    log_row.missing_count = missing_count
    log_row.failed_count = failed
    log_row.status = "COMPLETED"
    log_row.details_json = {
        "TotalImages": len(image_files),
        "Corrected": corrected,
        "Unchanged": unchanged,
        "Unmatched": unmatched,
        "MissingFlapImages": missing_count,
        "Failed": failed,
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
