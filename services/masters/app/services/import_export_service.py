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


class ImportFileError(Exception):
    """The uploaded file cannot be read as a table; the message is safe to show the user."""


def _cell_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # Excel may store the code 305 as 305.0
    return str(value).strip()


def parse_upload(file_bytes: bytes, filename: str) -> list[dict]:
    if filename.lower().endswith(".xlsx"):
        try:
            workbook = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True)
            table = list(workbook.active.iter_rows(values_only=True))
        except Exception as exc:  # openpyxl raises many unrelated types on corrupt files
            raise ImportFileError("File is not a readable XLSX workbook") from exc
    else:
        try:
            text = file_bytes.decode("utf-8-sig")
            table = list(csv.reader(io.StringIO(text, newline="")))
        except UnicodeDecodeError as exc:
            raise ImportFileError(
                "CSV file is not UTF-8 encoded; save it as 'CSV UTF-8' and retry"
            ) from exc
        except csv.Error as exc:
            raise ImportFileError(f"CSV file could not be parsed: {exc}") from exc

    table = [[_cell_text(value) for value in row] for row in table]
    rows = [dict(zip(table[0], row)) for row in table[1:] if any(row)]
    if not rows:
        raise ImportFileError("File contains no data rows")
    return rows


def _too_long(column: str, value: str) -> bool:
    # NVARCHAR(n) counts UTF-16 units, not characters
    return len(value.encode("utf-16-le")) // 2 > getattr(Course, column).type.length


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

        too_long = [col for col in REQUIRED_COLUMNS if _too_long(col, row[col])]
        if too_long:
            errors.append(
                {"row_number": index, "message": f"Value too long in column(s): {', '.join(too_long)}"}
            )
            continue

        code = row["code"]
        # the database collation is case-insensitive
        if code.casefold() in seen_codes:
            errors.append(
                {"row_number": index, "message": f"Duplicate code '{code}' within file"}
            )
            continue

        seen_codes.add(code.casefold())
        valid_rows.append(row)

    existing_courses = (
        db.query(Course).filter(Course.code.in_([row["code"] for row in valid_rows])).all()
        if valid_rows
        else []
    )
    existing_codes = {course.code.strip().casefold() for course in existing_courses}

    to_create = [row for row in valid_rows if row["code"].casefold() not in existing_codes]
    to_update = [row for row in valid_rows if row["code"].casefold() in existing_codes]

    return {"to_create": to_create, "to_update": to_update, "errors": errors}
