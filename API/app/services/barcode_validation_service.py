import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session
from app.models import (
    BarcodeCorrectionLog,
    BarcodeLock,
    BarcodeRecord,
    CopyCoding,
    RegData,
)

VALID_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class BarcodeValidationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def scan_and_sync_flap_folder(
        self, folder_path: str, course: Optional[str] = None
    ) -> Dict[str, Any]:
        start = time.perf_counter()

        if not folder_path or not folder_path.strip():
            raise ValueError("Folder path cannot be empty.")

        normalized_folder = folder_path.strip()
        if not os.path.isdir(normalized_folder):
            raise FileNotFoundError(
                f"The specified flap images directory '{normalized_folder}' could not be accessed or does not exist."
            )

        dir_path = Path(normalized_folder)
        files = [
            p
            for p in dir_path.iterdir()
            if p.is_file() and p.suffix.lower() in VALID_IMAGE_EXTENSIONS
        ]

        # Map lowercase stem (barcode filename without extension) -> full file path
        image_map: Dict[str, str] = {}
        for f in files:
            key = f.stem.strip().lower()
            if key and key not in image_map:
                image_map[key] = str(f)

        query = self.db.query(BarcodeRecord)
        if course and course.strip():
            query = query.filter(BarcodeRecord.course == course.strip())

        records = query.all()
        matched_count = 0
        folder_name = dir_path.name

        for rec in records:
            b_val = (rec.barcode or "").strip().lower()
            c_val = (rec.copy_code or "").strip().lower()

            matched_path = image_map.get(b_val) or image_map.get(c_val)
            if matched_path:
                rec.img = "Y"
                rec.img_path = matched_path
                rec.folder = folder_name
                matched_count += 1
            elif rec.img_path and not os.path.exists(rec.img_path):
                rec.img = None
                rec.img_path = None

        self.db.commit()
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

        missing_images_count = sum(1 for r in records if not r.img_path)
        unmatched_images_count = max(0, len(image_map) - matched_count)
        msg = (
            f"Successfully scanned {len(image_map)} flap images and matched "
            f"{matched_count} records in BARCODES table."
        )

        return {
            "FolderPath": normalized_folder,
            "TotalFilesFound": len(files),
            "ValidImagesFound": len(image_map),
            "MatchedDatabaseRecords": matched_count,
            "UnmatchedImagesCount": unmatched_images_count,
            "DatabaseRecordsMissingImages": missing_images_count,
            "ExecutionTimeMs": elapsed_ms,
            "Message": msg,
            # Frontend convenience aliases
            "message": msg,
            "scannedFilesCount": len(image_map),
            "mappedCount": matched_count,
        }

    def run_validation_algorithm(
        self, course: Optional[str] = None, folder: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        High-performance set-based PostgreSQL discrepancy detection across
        regdata, copy_coding, and barcodes.
        """
        start = time.perf_counter()

        params: Dict[str, Any] = {}
        filter_a = ""
        filter_direct = ""

        if course and course.strip():
            params["course"] = course.strip()
            filter_a += " AND a.course = :course"
            filter_direct += " AND course = :course"

        if folder and folder.strip():
            params["folder"] = folder.strip()
            filter_a += " AND a.folder = :folder"
            filter_direct += " AND folder = :folder"

        # Allow up to 5 minutes for multi-million row joins
        self.db.execute(text("SET LOCAL statement_timeout = '300s'"))

        # 1. Reset flags for unchecked records in scope
        self.db.execute(
            text(
                f"""
                UPDATE barcodes
                SET reg = NULL, err = NULL, er1 = NULL, er2 = NULL
                WHERE chk IS NULL {filter_direct}
                """
            ),
            params,
        )

        # 2. Fast Join with regdata: Match rollno and paper_code (pcode / paper_code)
        self.db.execute(
            text(
                f"""
                UPDATE barcodes a
                SET reg = 'Y'
                FROM regdata b
                WHERE a.chk IS NULL
                  AND a.rollno = b.rollno
                  AND (a.paper_code = b.pcode OR a.paper_code = b.paper_code)
                  {filter_a}
                """
            ),
            params,
        )

        # 3. Flag Registration Mismatch (er1 = 'Y', err = 'E') where not matched
        self.db.execute(
            text(
                f"""
                UPDATE barcodes
                SET err = 'E', er1 = 'Y', crby = NULL
                WHERE reg IS NULL AND chk IS NULL AND img IS NOT NULL {filter_direct}
                """
            ),
            params,
        )

        # 4. Check copy_coding master: Flag er2 = 'Y' if 11-digit bcode not found
        self.db.execute(
            text(
                f"""
                UPDATE barcodes a
                SET er2 = 'Y'
                WHERE a.chk IS NULL
                  AND a.img IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM copy_coding c
                      WHERE c.bcode = a.copy_code OR c.bcode = a.barcode
                  )
                  {filter_a}
                """
            ),
            params,
        )

        # 5. Detect duplicate rollno + paper_code scanned in barcodes
        self.db.execute(
            text(
                f"""
                UPDATE barcodes a
                SET err = 'D'
                FROM (
                    SELECT rollno, paper_code
                    FROM barcodes
                    WHERE rollno IS NOT NULL AND rollno <> ''
                      AND paper_code IS NOT NULL AND paper_code <> ''
                      {filter_direct}
                    GROUP BY rollno, paper_code
                    HAVING COUNT(*) > 1
                ) d
                WHERE a.rollno = d.rollno
                  AND a.paper_code = d.paper_code
                  AND a.chk IS NULL
                  {filter_a}
                """
            ),
            params,
        )

        # 6. Detect duplicate copy_code scanned in barcodes
        self.db.execute(
            text(
                f"""
                UPDATE barcodes a
                SET err = 'D', er2 = 'Y'
                FROM (
                    SELECT copy_code
                    FROM barcodes
                    WHERE copy_code IS NOT NULL AND copy_code <> ''
                      {filter_direct}
                    GROUP BY copy_code
                    HAVING COUNT(*) > 1
                ) d
                WHERE a.copy_code = d.copy_code
                  AND a.chk IS NULL
                  {filter_a}
                """
            ),
            params,
        )

        # 7. Clear err on clean matched records
        self.db.execute(
            text(
                f"""
                UPDATE barcodes
                SET err = NULL
                WHERE reg = 'Y'
                  AND er2 IS NULL
                  AND (err IS NULL OR err <> 'D')
                  AND chk IS NULL
                  {filter_direct}
                """
            ),
            params,
        )

        # 8. Aggregate summary
        row = self.db.execute(
            text(
                f"""
                SELECT
                    COUNT(*)::INT AS total_processed,
                    COALESCE(SUM(CASE WHEN reg = 'Y' AND (err IS NULL OR err <> 'E') THEN 1 ELSE 0 END), 0)::INT AS matched_count,
                    COALESCE(SUM(CASE WHEN er1 = 'Y' THEN 1 ELSE 0 END), 0)::INT AS reg_errors,
                    COALESCE(SUM(CASE WHEN er2 = 'Y' THEN 1 ELSE 0 END), 0)::INT AS cc_errors,
                    COALESCE(SUM(CASE WHEN err = 'D' THEN 1 ELSE 0 END), 0)::INT AS dup_errors,
                    COALESCE(SUM(CASE WHEN err IS NOT NULL THEN 1 ELSE 0 END), 0)::INT AS pending
                FROM barcodes
                WHERE chk IS NULL {filter_direct}
                """
            ),
            params,
        ).fetchone()

        self.db.commit()
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

        total = row[0] if row else 0
        matched = row[1] if row else 0
        reg_errors = row[2] if row else 0
        cc_errors = row[3] if row else 0
        dup_errors = row[4] if row else 0
        pending = row[5] if row else 0

        return {
            "TotalProcessed": total,
            "MatchedCount": matched,
            "RegistrationErrors": reg_errors,
            "CopyCodingErrors": cc_errors,
            "DuplicateErrors": dup_errors,
            "UncheckedErrorsPending": pending,
            "ExecutionTimeMs": elapsed_ms,
            # Frontend aliases used by BarcodeCorrectionPage.jsx banner
            "regMatched": matched,
            "regErrors": reg_errors,
            "duplicates": dup_errors,
        }

    def get_discrepancy_comparison(self, barcode_id: int) -> Optional[Dict[str, Any]]:
        record = self.db.query(BarcodeRecord).filter(BarcodeRecord.id == barcode_id).first()
        if record is None:
            return None

        roll = (record.rollno or "").strip()
        paper = (record.paper_code or "").strip()
        copy_code = (record.copy_code or "").strip()
        raw_barcode = (record.barcode or "").strip()

        reg_data = None
        if roll:
            reg_query = self.db.query(RegData).filter(RegData.rollno == roll)
            if paper:
                # Prefer matching paper code first, fallback to any paper for that rollno
                matched_paper = reg_query.filter(
                    or_(RegData.pcode == paper, RegData.paper_code == paper)
                ).first()
                reg_data = matched_paper or reg_query.first()
            else:
                reg_data = reg_query.first()

        target_bcode = copy_code if copy_code else raw_barcode
        copy_coding = None
        if target_bcode:
            copy_coding = (
                self.db.query(CopyCoding)
                .filter(CopyCoding.bcode == target_bcode)
                .first()
            )

        computed_bcode = None
        if paper and raw_barcode:
            clean_barcode = raw_barcode[-5:] if len(raw_barcode) > 5 else raw_barcode
            computed_bcode = f"{paper}{clean_barcode.zfill(5)}"

        discrepancies: List[Dict[str, Any]] = []

        # Check 1: Registration
        if reg_data is None:
            discrepancies.append(
                {
                    "Field": "ROLLNO",
                    "Status": "MISSING",
                    "Description": f"Roll Number '{roll}' not found in student Registration Data.",
                    "ScannedValue": roll,
                    "ExpectedValue": None,
                }
            )
        else:
            reg_paper = (reg_data.pcode or reg_data.paper_code or "").strip()
            if reg_paper.lower() != paper.lower():
                discrepancies.append(
                    {
                        "Field": "PAPER_CODE",
                        "Status": "MISMATCH",
                        "Description": (
                            f"Scanned Paper Code '{paper}' differs from registered Paper Code "
                            f"'{reg_paper}' for student {reg_data.name}."
                        ),
                        "ScannedValue": paper,
                        "ExpectedValue": reg_paper,
                    }
                )
            else:
                discrepancies.append(
                    {
                        "Field": "ROLLNO / PAPER_CODE",
                        "Status": "MATCH",
                        "Description": f"Matched Registration for {reg_data.name} ({reg_data.sub_name}).",
                        "ScannedValue": f"{roll} / {paper}",
                        "ExpectedValue": None,
                    }
                )

        # Check 2: CopyCoding & BCode
        if copy_coding is None:
            discrepancies.append(
                {
                    "Field": "COPY_CODING",
                    "Status": "MISSING",
                    "Description": f"Copy Code '{copy_code}' / Barcode '{raw_barcode}' not found in CopyCoding Master table.",
                    "ScannedValue": copy_code,
                    "ExpectedValue": None,
                }
            )
        else:
            cc_paper = (copy_coding.paper_code or "").strip()
            if cc_paper and cc_paper.lower() != paper.lower():
                discrepancies.append(
                    {
                        "Field": "COPY_CODING_PAPER",
                        "Status": "MISMATCH",
                        "Description": f"CopyCoding paper code '{cc_paper}' does not match scanned paper code '{paper}'.",
                        "ScannedValue": paper,
                        "ExpectedValue": cc_paper,
                    }
                )
            else:
                discrepancies.append(
                    {
                        "Field": "BCODE",
                        "Status": "MATCH",
                        "Description": f"Valid CopyCoding record found (OMR No: {copy_coding.omr_no}, OMR Series: {copy_coding.omr_sr}).",
                        "ScannedValue": copy_coding.bcode,
                        "ExpectedValue": None,
                    }
                )

        # Check 3: Duplicates
        if record.err == "D":
            discrepancies.append(
                {
                    "Field": "DUPLICATE",
                    "Status": "DUPLICATE",
                    "Description": "Duplicate scanned entry detected in Barcodes table.",
                    "ScannedValue": f"{roll} - {raw_barcode}",
                    "ExpectedValue": None,
                }
            )

        # Check 4: Image Availability
        is_img_available = bool(record.img_path and os.path.exists(record.img_path))
        if not is_img_available:
            discrepancies.append(
                {
                    "Field": "FLAP_IMAGE",
                    "Status": "MISSING",
                    "Description": "Flap image file is missing or not located in the configured directory.",
                    "ScannedValue": record.img_path or f"{raw_barcode}.jpg",
                    "ExpectedValue": None,
                }
            )

        return {
            "Barcode": record.to_dict(),
            "RegData": reg_data.to_dict() if reg_data else None,
            "CopyCoding": copy_coding.to_dict() if copy_coding else None,
            "ComputedBCode": computed_bcode,
            "IsImageAvailable": is_img_available,
            "ResolvedImagePath": record.img_path,
            "Discrepancies": discrepancies,
        }

    def acquire_lock(
        self, barcode_id: int, user_name: str
    ) -> Tuple[bool, str, Optional[str], Optional[datetime]]:
        user = (user_name or "").strip() or "Operator"
        now = datetime.now(timezone.utc)
        new_expires = now + timedelta(minutes=5)

        existing = (
            self.db.query(BarcodeLock)
            .filter(BarcodeLock.barcode_id == barcode_id)
            .with_for_update()
            .first()
        )

        if existing and _ensure_utc(existing.expires_at) > now:
            if existing.locked_by.lower() != user.lower():
                return (
                    False,
                    f"Flap #{barcode_id} is currently assigned to and being corrected by '{existing.locked_by}'.",
                    existing.locked_by,
                    existing.expires_at,
                )
            existing.locked_at = now
            existing.expires_at = new_expires
            self.db.commit()
            return (True, "Lock renewed.", user, new_expires)

        if existing:
            existing.locked_by = user
            existing.locked_at = now
            existing.expires_at = new_expires
        else:
            self.db.add(
                BarcodeLock(
                    barcode_id=barcode_id,
                    locked_by=user,
                    locked_at=now,
                    expires_at=new_expires,
                )
            )

        self.db.commit()
        return (True, "Lock acquired successfully.", user, new_expires)

    def heartbeat_lock(self, barcode_id: int, user_name: str) -> bool:
        if not user_name or not user_name.strip():
            return False
        user = user_name.strip()
        now = datetime.now(timezone.utc)

        existing = (
            self.db.query(BarcodeLock)
            .filter(BarcodeLock.barcode_id == barcode_id)
            .first()
        )
        if existing and existing.locked_by.lower() == user.lower():
            existing.expires_at = now + timedelta(minutes=5)
            self.db.commit()
            return True
        return False

    def release_lock(self, barcode_id: int, user_name: str) -> bool:
        if not user_name or not user_name.strip():
            return False
        user = user_name.strip()
        now = datetime.now(timezone.utc)

        existing = (
            self.db.query(BarcodeLock)
            .filter(BarcodeLock.barcode_id == barcode_id)
            .first()
        )
        if existing and (
            existing.locked_by.lower() == user.lower() or _ensure_utc(existing.expires_at) <= now
        ):
            self.db.delete(existing)
            self.db.commit()
            return True
        return False

    def _apply_queue_filters(
        self,
        query,
        course: Optional[str],
        folder: Optional[str],
        error_type: Optional[str],
    ):
        if course and course.strip():
            query = query.filter(BarcodeRecord.course == course.strip())
        if folder and folder.strip():
            query = query.filter(BarcodeRecord.folder == folder.strip())

        et = (error_type or "").strip().upper()
        if et == "E":
            query = query.filter(BarcodeRecord.err == "E")
        elif et == "D":
            query = query.filter(BarcodeRecord.err == "D")
        elif et == "ER1":
            query = query.filter(BarcodeRecord.er1 == "Y")
        elif et == "ER2":
            query = query.filter(BarcodeRecord.er2 == "Y")
        return query

    def assign_batch(
        self,
        course: Optional[str],
        folder: Optional[str],
        error_type: Optional[str],
        user_name: str,
        count: int,
    ) -> Dict[str, Any]:
        """
        Atomically assigns a sequential non-overlapping batch of flaps (default 100)
        using PostgreSQL FOR UPDATE OF b SKIP LOCKED.
        """
        user = (user_name or "").strip() or "Operator"
        if count <= 0:
            count = 100
        if count > 1000:
            count = 1000

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(hours=4)

        # 1. Check active unworked locks already held by this user
        user_locks = (
            self.db.query(BarcodeLock)
            .filter(BarcodeLock.locked_by == user, BarcodeLock.expires_at > now)
            .all()
        )
        held_ids = [l.barcode_id for l in user_locks]

        unworked_held: List[BarcodeRecord] = []
        if held_ids:
            unworked_held = (
                self.db.query(BarcodeRecord)
                .filter(BarcodeRecord.id.in_(held_ids), BarcodeRecord.chk.is_(None))
                .order_by(BarcodeRecord.id.asc())
                .all()
            )
            if len(unworked_held) >= count:
                for l in user_locks:
                    l.expires_at = expires_at
                self.db.commit()
                return {
                    "success": True,
                    "message": f"Active batch of {len(unworked_held)} flaps already assigned to you.",
                    "requestedCount": count,
                    "assignedCount": len(unworked_held),
                    "assignedIds": [r.id for r in unworked_held],
                    "records": [r.to_dict() for r in unworked_held],
                }

        needed = count - len(unworked_held)

        # 2. Atomic PostgreSQL SKIP LOCKED selection for remaining needed count
        params: Dict[str, Any] = {
            "user_name": user,
            "now": now,
            "expires_at": expires_at,
            "limit_count": needed,
        }
        extra_filters = ""
        if course and course.strip():
            params["course"] = course.strip()
            extra_filters += " AND b.course = :course"
        if folder and folder.strip():
            params["folder"] = folder.strip()
            extra_filters += " AND b.folder = :folder"

        et = (error_type or "").strip().upper()
        if et == "E":
            extra_filters += " AND b.err = 'E'"
        elif et == "D":
            extra_filters += " AND b.err = 'D'"
        elif et == "ER1":
            extra_filters += " AND b.er1 = 'Y'"
        elif et == "ER2":
            extra_filters += " AND b.er2 = 'Y'"

        rows = self.db.execute(
            text(
                f"""
                WITH next_batch AS (
                    SELECT b.id
                    FROM barcodes b
                    LEFT JOIN barcode_locks l
                        ON b.id = l.barcode_id AND l.expires_at > :now
                    WHERE b.chk IS NULL
                      AND b.err IS NOT NULL
                      AND l.barcode_id IS NULL
                      {extra_filters}
                    ORDER BY b.id ASC
                    LIMIT :limit_count
                    FOR UPDATE OF b SKIP LOCKED
                )
                INSERT INTO barcode_locks (barcode_id, locked_by, locked_at, expires_at)
                SELECT id, :user_name, :now, :expires_at
                FROM next_batch
                ON CONFLICT (barcode_id) DO UPDATE
                SET locked_by = EXCLUDED.locked_by,
                    locked_at = EXCLUDED.locked_at,
                    expires_at = EXCLUDED.expires_at
                RETURNING barcode_id;
                """
            ),
            params,
        ).fetchall()

        self.db.commit()

        new_ids = [r[0] for r in rows]
        newly_assigned: List[BarcodeRecord] = []
        if new_ids:
            newly_assigned = (
                self.db.query(BarcodeRecord)
                .filter(BarcodeRecord.id.in_(new_ids))
                .order_by(BarcodeRecord.id.asc())
                .all()
            )

        combined = sorted(unworked_held + newly_assigned, key=lambda r: r.id)
        if combined:
            msg = f"Assigned {len(combined)} flaps to you (Record #{combined[0].id} to #{combined[-1].id})."
        else:
            msg = "No more unassigned discrepancy flaps found."

        return {
            "success": True,
            "message": msg,
            "requestedCount": count,
            "assignedCount": len(combined),
            "assignedIds": [r.id for r in combined],
            "records": [r.to_dict() for r in combined],
        }

    def release_batch(self, user_name: str) -> int:
        if not user_name or not user_name.strip():
            return 0
        user = user_name.strip()
        deleted = (
            self.db.query(BarcodeLock)
            .filter(func.lower(BarcodeLock.locked_by) == user.lower())
            .delete(synchronize_session=False)
        )
        self.db.commit()
        return deleted

    def get_next_assignee_flap(
        self,
        course: Optional[str],
        folder: Optional[str],
        error_type: Optional[str],
        user_name: str,
    ) -> Optional[BarcodeRecord]:
        res = self.assign_batch(course, folder, error_type, user_name, count=1)
        recs = res.get("assignedIds", [])
        if not recs:
            return None
        return self.db.query(BarcodeRecord).filter(BarcodeRecord.id == recs[0]).first()

    def save_correction_transactional(
        self,
        barcode_id: int,
        roll_no: Optional[str],
        paper_code: Optional[str],
        copy_code: Optional[str],
        corrected_by: Optional[str],
        remarks: Optional[str] = None,
    ) -> Tuple[bool, str]:
        clean_roll = (roll_no or "").strip()
        clean_paper = (paper_code or "").strip()
        user = (corrected_by or "").strip() or "Operator"
        now = datetime.now(timezone.utc)

        try:
            record = (
                self.db.query(BarcodeRecord)
                .filter(BarcodeRecord.id == barcode_id)
                .with_for_update()
                .first()
            )
            if record is None:
                return (False, "Record not found in Barcodes table.")

            existing_lock = (
                self.db.query(BarcodeLock)
                .filter(BarcodeLock.barcode_id == barcode_id)
                .first()
            )
            if (
                existing_lock
                and _ensure_utc(existing_lock.expires_at) > now
                and existing_lock.locked_by.lower() != user.lower()
            ):
                return (
                    False,
                    f"Concurrency Conflict: Flap #{barcode_id} is currently locked by '{existing_lock.locked_by}'. You cannot save over another user's active session.",
                )

            existing_copy = (record.copy_code or "").strip()
            existing_bar = (record.barcode or "").strip()
            clean_copy_code = (
                copy_code.strip()
                if (copy_code and copy_code.strip())
                else (existing_copy or existing_bar)
            )

            # 1. Validation: 11-digit BCode check
            if clean_copy_code and len(clean_copy_code) != 11:
                return (
                    False,
                    f"Validation failed: BCode / Copy Code must be exactly 11 digits (current: '{clean_copy_code}').",
                )

            # 2. Prevent accidental duplicate barcode entry ONLY if changing to a different barcode
            if (
                clean_copy_code
                and clean_copy_code != existing_copy
                and clean_copy_code != existing_bar
            ):
                is_dup = (
                    self.db.query(BarcodeRecord.id)
                    .filter(
                        BarcodeRecord.id != barcode_id,
                        or_(
                            BarcodeRecord.copy_code == clean_copy_code,
                            BarcodeRecord.barcode == clean_copy_code,
                        ),
                    )
                    .first()
                    is not None
                )
                if is_dup:
                    return (
                        False,
                        f"Validation failed: Barcode / Copy Code '{clean_copy_code}' is already assigned to another record in the Barcodes table.",
                    )

            # Log RollNo change
            if (record.rollno or "") != clean_roll:
                self.db.add(
                    BarcodeCorrectionLog(
                        barcode_id=record.id,
                        barcode=record.barcode,
                        field_name="ROLLNO",
                        old_value=record.rollno,
                        new_value=clean_roll,
                        corrected_by=user,
                        corrected_at=now,
                        remarks=remarks,
                    )
                )
                record.rollno = clean_roll

            if clean_copy_code and not clean_paper and len(clean_copy_code) >= 6:
                clean_paper = clean_copy_code[:6]

            # Log PaperCode change
            if (record.paper_code or "") != clean_paper:
                self.db.add(
                    BarcodeCorrectionLog(
                        barcode_id=record.id,
                        barcode=record.barcode,
                        field_name="PAPER_CODE",
                        old_value=record.paper_code,
                        new_value=clean_paper,
                        corrected_by=user,
                        corrected_at=now,
                        remarks=remarks,
                    )
                )
                record.paper_code = clean_paper

            # Log Barcode/CopyCode change
            if (record.copy_code or "") != clean_copy_code or (record.barcode or "") != clean_copy_code:
                self.db.add(
                    BarcodeCorrectionLog(
                        barcode_id=record.id,
                        barcode=record.barcode,
                        field_name="BARCODE",
                        old_value=f"{record.barcode} / {record.copy_code}",
                        new_value=clean_copy_code,
                        corrected_by=user,
                        corrected_at=now,
                        remarks=remarks,
                    )
                )
                record.copy_code = clean_copy_code
                record.barcode = clean_copy_code

            record.crby = user
            record.crat = now

            # Re-verify against regdata (never modify regdata!)
            reg_match = (
                self.db.query(RegData.id)
                .filter(
                    RegData.rollno == record.rollno,
                    or_(
                        RegData.pcode == record.paper_code,
                        RegData.paper_code == record.paper_code,
                    ),
                )
                .first()
                is not None
            )
            if reg_match:
                record.reg = "Y"
                record.err = None
                record.er1 = None

            # Re-verify against copy_coding (never modify copy_coding!)
            cc_match = (
                self.db.query(CopyCoding.id)
                .filter(CopyCoding.bcode == record.copy_code)
                .first()
                is not None
            )
            if cc_match:
                record.er2 = None

            # Mark verified
            record.chk = "Y"

            if existing_lock:
                self.db.delete(existing_lock)

            self.db.commit()
            return (True, "Correction successfully saved and audit log updated.")
        except Exception as ex:
            self.db.rollback()
            return (False, f"Transaction error while saving correction: {ex}")
