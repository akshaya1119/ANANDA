import csv
import io
from typing import TypedDict

import openpyxl
from sqlalchemy.orm import Session

from app.models import Course

REQUIRED_COLUMNS = ("code", "name")


class ImportRowError(TypedDict):
    row_number: int
    message: str


class ImportPreview(TypedDict):
    to_create: list[dict]
    to_update: list[dict]
    errors: list[ImportRowError]


def parse_upload(file_bytes: bytes, filename: str) -> list[dict]:
    if filename.lower().endswith(".xlsx"):
        workbook = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True)
        sheet = workbook.active
        rows_iter = sheet.iter_rows(values_only=True)
        header = [str(h).strip() if h is not None else "" for h in next(rows_iter)]
        rows = []
        for row in rows_iter:
            if all(v is None for v in row):
                continue
            rows.append({header[i]: row[i] for i in range(len(header))})
        return rows

    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return list(reader)


def diff_against_existing(db: Session, rows: list[dict]) -> ImportPreview:
    errors: list[ImportRowError] = []
    seen_codes: set[str] = set()
    valid_rows: list[dict] = []

    for index, row in enumerate(rows, start=2):
        missing = [col for col in REQUIRED_COLUMNS if not row.get(col)]
        if missing:
            errors.append(
                {
                    "row_number": index,
                    "message": f"Missing required column(s): {', '.join(missing)}",
                }
            )
            continue

        code = row["code"]
        if code in seen_codes:
            errors.append(
                {"row_number": index, "message": f"Duplicate code '{code}' within file"}
            )
            continue

        seen_codes.add(code)
        valid_rows.append(row)

    existing_courses = (
        db.query(Course).filter(Course.code.in_(seen_codes)).all() if seen_codes else []
    )
    existing_codes = {course.code for course in existing_courses}

    to_create = [row for row in valid_rows if row["code"] not in existing_codes]
    to_update = [row for row in valid_rows if row["code"] in existing_codes]

    return {"to_create": to_create, "to_update": to_update, "errors": errors}
