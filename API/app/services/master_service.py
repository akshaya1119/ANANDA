import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Type

from openpyxl import Workbook, load_workbook
from sqlalchemy import String, asc, cast, desc, func, or_, text
from sqlalchemy.orm import Session

from app.models import (
    AllCollege,
    Category,
    CollegeSubject,
    CopyReceiving,
    ExamCentre,
    ExamForm,
    ExamMark,
    Scheme,
)


@dataclass(frozen=True)
class FieldSpec:
    name: str          # External/JSON/Header name, e.g. "COLLEGE_CODE" or "college_id"
    attr: str          # SQLAlchemy model attribute name, e.g. "college_code"
    label: str         # Human-friendly label
    ftype: str = "str" # "str" | "int" | "datetime"
    required: bool = False
    searchable: bool = False
    filterable: bool = False
    summary: bool = True
    aliases: Tuple[str, ...] = ()


@dataclass(frozen=True)
class MasterSpec:
    key: str
    title: str
    description: str
    model: Type[Any]
    table_name: str
    pk_field: str
    pk_attr: str
    pk_column: str
    pk_auto: bool
    fields: Tuple[FieldSpec, ...]
    sample_rows: Tuple[Dict[str, Any], ...] = field(default_factory=tuple)

    def field_by_name(self) -> Dict[str, FieldSpec]:
        return {f.name: f for f in self.fields}

    def header_lookup(self) -> Dict[str, FieldSpec]:
        mapping: Dict[str, FieldSpec] = {}
        for f in self.fields:
            mapping[f.name.strip().lower()] = f
            mapping[f.attr.strip().lower()] = f
            for alias in f.aliases:
                mapping[alias.strip().lower()] = f
        return mapping


def _f(
    name: str,
    label: Optional[str] = None,
    ftype: str = "str",
    *,
    attr: Optional[str] = None,
    required: bool = False,
    searchable: bool = False,
    filterable: bool = False,
    summary: bool = True,
    aliases: Tuple[str, ...] = (),
) -> FieldSpec:
    return FieldSpec(
        name=name,
        attr=attr or name.lower(),
        label=label or name.replace("_", " ").title(),
        ftype=ftype,
        required=required,
        searchable=searchable,
        filterable=filterable,
        summary=summary,
        aliases=aliases,
    )


MASTER_SPECS: Dict[str, MasterSpec] = {
    "allcolleges": MasterSpec(
        key="allcolleges",
        title="Colleges Master",
        description="Affiliated & constituent colleges directory (allcolleges)",
        model=AllCollege,
        table_name="allcolleges",
        pk_field="COLLEGE_CODE",
        pk_attr="college_code",
        pk_column="college_code",
        pk_auto=False,
        fields=(
            _f("COLLEGE_CODE", "College Code", required=True, searchable=True),
            _f("COLLEGE_NAME", "College Name", searchable=True),
            _f("COLLEGE_NAME_H", "College Name (Hindi)", searchable=True, summary=False),
            _f("COLLEGE_TYPE", "College Type", filterable=True),
            _f("STUDENT_TYPE", "Student Type", filterable=True),
            _f("ADDRESS1", "Address 1", summary=False),
            _f("ADDRESS2", "Address 2", summary=False),
            _f("CITY", "City", searchable=True, filterable=True),
            _f("STATE", "State", filterable=True),
            _f("PIN", "PIN", summary=False),
            _f("CLG_CONTACT", "College Contact", searchable=True),
            _f("CLG_EMAIL", "College Email", searchable=True, summary=False),
            _f("PRINCIPAL_NAME", "Principal Name", searchable=True),
            _f("PRINCIPAL_MOB", "Principal Mobile", summary=False),
            _f("PRINCIPAL_EMAIL", "Principal Email", summary=False),
            _f("STATUS", "Status", filterable=True),
            _f("UPAT", "Updated At", ftype="datetime", summary=False),
            _f("UPBY", "Updated By", summary=False),
        ),
        sample_rows=(
            {
                "COLLEGE_CODE": "503",
                "COLLEGE_NAME": "L.B.G.T. COLLEGE BUXAR",
                "COLLEGE_NAME_H": "एल.बी.जी.टी. महाविद्यालय, बक्सर",
                "COLLEGE_TYPE": "Affiliated Colleges",
                "STUDENT_TYPE": "Co-Ed",
                "ADDRESS1": "GAJADHARGANG CHINNI MILL BUXAR",
                "ADDRESS2": "BUXAR",
                "CITY": "Buxar",
                "STATE": "Bihar",
                "PIN": "802101",
                "CLG_CONTACT": "7979828730",
                "CLG_EMAIL": "LBTCOLLEGE.INFO@GMAIL.COM",
                "PRINCIPAL_NAME": "NIBHA KUMARI",
                "PRINCIPAL_MOB": "6204865810",
                "PRINCIPAL_EMAIL": "LBTCOLLEGE.INFO@GMAIL.COM",
                "STATUS": "OK",
                "UPAT": "2022-12-12 13:39:00.000",
                "UPBY": "503",
            },
        ),
    ),
    "category": MasterSpec(
        key="category",
        title="Category Master",
        description="Reservation & student categories (category)",
        model=Category,
        table_name="category",
        pk_field="ID",
        pk_attr="id",
        pk_column="id",
        pk_auto=True,
        fields=(
            _f("ID", "ID", ftype="int"),
            _f("CATEGORY", "Category", required=True, searchable=True),
        ),
        sample_rows=(
            {"ID": 1, "CATEGORY": "UR"},
            {"ID": 2, "CATEGORY": "BC-1"},
            {"ID": 3, "CATEGORY": "BC-2"},
            {"ID": 4, "CATEGORY": "SC"},
            {"ID": 5, "CATEGORY": "ST"},
        ),
    ),
    "college_subjects": MasterSpec(
        key="college_subjects",
        title="College Subjects Master",
        description="College-wise subject mapping (college_subjects)",
        model=CollegeSubject,
        table_name="college_subjects",
        pk_field="PK",
        pk_attr="pk",
        pk_column="pk",
        pk_auto=True,
        fields=(
            _f("PK", "PK", ftype="int"),
            _f("FACULTY", "Faculty", searchable=True, filterable=True),
            _f("college_id", "College ID", attr="college_id", searchable=True, filterable=True, aliases=("COLLEGE_ID",)),
            _f("COURSE_ID", "Course ID", searchable=True, filterable=True),
            _f("SEMESTER", "Semester", searchable=True, filterable=True),
            _f("SUB_CODE", "Subject Code", searchable=True),
            _f("SUB_NAME", "Subject Name", searchable=True),
            _f("TYPE", "Type", filterable=True),
            _f("SHRT", "Short"),
            _f("STATUS", "Status", filterable=True),
        ),
        sample_rows=(
            {
                "PK": 11,
                "FACULTY": "Science",
                "college_id": "261",
                "COURSE_ID": "1",
                "SEMESTER": "I",
                "SUB_CODE": "201",
                "SUB_NAME": "ACCOUNTS",
                "TYPE": "MDC",
                "SHRT": "3",
                "STATUS": "Y",
            },
        ),
    ),
    "copyreceiving": MasterSpec(
        key="copyreceiving",
        title="Copy Receiving Master",
        description="Exam centre copy receiving & absent counts (copyreceiving)",
        model=CopyReceiving,
        table_name="copyreceiving",
        pk_field="ID",
        pk_attr="id",
        pk_column="id",
        pk_auto=True,
        fields=(
            _f("ID", "ID", ftype="int"),
            _f("CENTER_CODE", "Center Code", searchable=True, filterable=True),
            _f("PAPER_CODE", "Paper Code", searchable=True, filterable=True),
            _f("COPY", "Copy Count", ftype="int"),
            _f("ABSENT", "Absent Count", ftype="int"),
            _f("REC_BY", "Received By", searchable=True, filterable=True),
            _f("REC_AT", "Received At", ftype="datetime"),
        ),
        sample_rows=(
            {
                "ID": 75048,
                "CENTER_CODE": "201",
                "PAPER_CODE": "310101",
                "COPY": 17,
                "ABSENT": 2,
                "REC_BY": "copy",
                "REC_AT": "2026-11-24 11:53:11.000",
            },
        ),
    ),
    "exam_centre": MasterSpec(
        key="exam_centre",
        title="Exam Centre Master",
        description="College to examination centre mapping (exam_centre)",
        model=ExamCentre,
        table_name="exam_centre",
        pk_field="ID",
        pk_attr="id",
        pk_column="id",
        pk_auto=True,
        fields=(
            _f("ID", "ID", ftype="int"),
            _f("EXAM_MODE", "Exam Mode", filterable=True),
            _f("YEAR", "Year", filterable=True),
            _f("COLLEGE_ID", "College ID", searchable=True, filterable=True),
            _f("COLLEGE_NAME", "College Name", searchable=True),
            _f("COURSE_ID", "Course ID", searchable=True, filterable=True),
            _f("SEMESTER", "Semester", filterable=True),
            _f("CENTRE_ID", "Centre ID", searchable=True, filterable=True),
            _f("CENTRE_NAME", "Centre Name", searchable=True),
            _f("CITY", "City", searchable=True, filterable=True),
        ),
        sample_rows=(
            {
                "ID": 1,
                "EXAM_MODE": "C",
                "YEAR": "2026",
                "COLLEGE_ID": "101",
                "COLLEGE_NAME": "DEPARTMENT OF PHYSICS",
                "COURSE_ID": "221",
                "SEMESTER": "III",
                "CENTRE_ID": "203",
                "CENTRE_NAME": "S.B. COLLEGE, ARA",
                "CITY": "Bhojpur",
            },
        ),
    ),
    "exam_form": MasterSpec(
        key="exam_form",
        title="Exam Form Master",
        description="Student exam form submissions & verification (exam_form)",
        model=ExamForm,
        table_name="exam_form",
        pk_field="ID",
        pk_attr="id",
        pk_column="id",
        pk_auto=True,
        fields=(
            _f("ID", "ID", ftype="int"),
            _f("ENROLL_NO", "Enroll No", searchable=True),
            _f("YEAR", "Year", filterable=True),
            _f("EXAM_MODE", "Exam Mode", filterable=True),
            _f("COURSE_ID", "Course ID", searchable=True, filterable=True),
            _f("SEMESTER", "Semester", filterable=True),
            _f("COLLEGE_ID", "College ID", searchable=True, filterable=True),
            _f("CENTER_ID", "Center ID", searchable=True, filterable=True),
            _f("STD_TYPE", "Student Type", summary=False),
            _f("SUB_TYPE", "Subject Type", summary=False),
            _f("SUB_CODE", "Subject Code", searchable=True),
            _f("PAPER_CODE", "Paper Code", searchable=True),
            _f("PAYMENT", "Payment", filterable=True),
            _f("TXN_ID", "Transaction ID", searchable=True, summary=False),
            _f("VERIFICATION", "Verification", filterable=True),
            _f("VERIFICATION_BY", "Verified By", summary=False),
            _f("VERIFICATION_AT", "Verified At", ftype="datetime", summary=False),
            _f("REMARK", "Remark", summary=False),
            _f("ADM_DOWN", "Admit Downloaded", summary=False),
            _f("ADMT", "Admit", summary=False),
            _f("STD_ID", "Student ID", searchable=True, summary=False),
        ),
        sample_rows=(
            {
                "ID": 27535088,
                "ENROLL_NO": "04620310",
                "YEAR": "2026",
                "EXAM_MODE": "C",
                "COURSE_ID": "203",
                "SEMESTER": "III",
                "COLLEGE_ID": "201",
                "CENTER_ID": "202",
                "STD_TYPE": "4",
                "SUB_TYPE": "COMPULSORY",
                "SUB_CODE": "CC-10",
                "PAPER_CODE": "CC-10-TH",
                "PAYMENT": "PAID",
                "TXN_ID": "31652765857",
                "VERIFICATION": "Y",
                "VERIFICATION_BY": "201",
                "VERIFICATION_AT": "2026-11-17 15:29:37.083",
                "REMARK": None,
                "ADM_DOWN": None,
                "ADMT": None,
                "STD_ID": None,
            },
        ),
    ),
    "exam_marks": MasterSpec(
        key="exam_marks",
        title="Exam Marks Master",
        description="Student paper marks, OMR & barcode records (exam_marks)",
        model=ExamMark,
        table_name="exam_marks",
        pk_field="ID",
        pk_attr="id",
        pk_column="id",
        pk_auto=True,
        fields=(
            _f("ID", "ID", ftype="int"),
            _f("COLLEGE_ID", "College ID", searchable=True, filterable=True),
            _f("COLLEGE_NAME", "College Name", searchable=True, summary=False),
            _f("CENTER_ID", "Center ID", searchable=True, filterable=True),
            _f("CENTER_PR", "Center PR", summary=False),
            _f("CENTER_NAME", "Center Name", summary=False),
            _f("ADM_SESSION", "Adm Session", filterable=True, summary=False),
            _f("YEAR", "Year", filterable=True),
            _f("EXAM_MODE", "Exam Mode", filterable=True, summary=False),
            _f("COURSE_ID", "Course ID", searchable=True, filterable=True),
            _f("COURSE_NAME", "Course Name", summary=False),
            _f("SEMESTER", "Semester", filterable=True),
            _f("ENROLL_NO", "Enroll No", searchable=True),
            _f("HONSUB", "Honsub", summary=False),
            _f("HONOURS", "Honours", summary=False),
            _f("ROLLNO", "Roll No", searchable=True),
            _f("STUDENT_TYPE", "Student Type", summary=False),
            _f("NAME", "Student Name", searchable=True),
            _f("FNAME", "Father Name", summary=False),
            _f("MNAME", "Mother Name", summary=False),
            _f("GENDER", "Gender", summary=False),
            _f("DOB", "DOB", summary=False),
            _f("CATEGORY", "Category", filterable=True, summary=False),
            _f("RELIGION", "Religion", summary=False),
            _f("MINORITY", "Minority", summary=False),
            _f("PWD", "PWD", summary=False),
            _f("MOBILE", "Mobile", searchable=True, summary=False),
            _f("PHOTO", "Photo", summary=False),
            _f("SIGN", "Sign", summary=False),
            _f("SUB_CODE", "Subject Code", searchable=True),
            _f("SUB_NAME", "Subject Name", searchable=True, summary=False),
            _f("SUB_TYPE", "Subject Type", summary=False),
            _f("STYPE", "SType", summary=False),
            _f("PAPER_CODE", "Paper Code", searchable=True),
            _f("CONF_CODE", "Conf Code", searchable=True),
            _f("PAPER_NAME", "Paper Name", summary=False),
            _f("PAP_TYPE", "Paper Type", filterable=True),
            _f("MM", "Max Marks", ftype="int", summary=False),
            _f("PM", "Pass Marks", ftype="int", summary=False),
            _f("VERIFY", "Verify", filterable=True),
            _f("MARK1", "Mark 1"),
            _f("MRK1_BY", "Mark1 By", summary=False),
            _f("MRK1_AT", "Mark1 At", ftype="datetime", summary=False),
            _f("MARK2", "Mark 2", summary=False),
            _f("MRK2_BY", "Mark2 By", summary=False),
            _f("MRK2_AT", "Mark2 At", ftype="datetime", summary=False),
            _f("MRK_LOCK", "Mark Lock", summary=False),
            _f("MRK_LOCK_BY", "Mark Lock By", summary=False),
            _f("MRK_LOCK_AT", "Mark Lock At", ftype="datetime", summary=False),
            _f("BARCODE", "Barcode", searchable=True),
            _f("OMR_NO", "OMR No", searchable=True, summary=False),
            _f("OMR_SR", "OMR Sr", summary=False),
            _f("LOCK", "Lock", summary=False),
            _f("EWS", "EWS", summary=False),
            _f("MRK_DT", "Mark Date", summary=False),
            _f("COURSE_SHRT", "Course Short", summary=False),
            _f("RSF", "RSF", summary=False),
            _f("PAP_SR", "Paper Sr", summary=False),
            _f("CREDIT", "Credit", summary=False),
            _f("COADING", "Coading", summary=False),
            _f("REMARK", "Remark", summary=False),
            _f("GRP", "Group", summary=False),
            _f("PRMRK_LAST_DT", "Practical Last Date", summary=False),
        ),
        sample_rows=(
            {
                "ID": 25059527,
                "COLLEGE_ID": "306",
                "COLLEGE_NAME": "ANJABIT SINGH COLLEGE, BIKRAMGANJ, ROHTAS",
                "CENTER_ID": "304",
                "CENTER_PR": None,
                "CENTER_NAME": "ROHTAS MAHILA COLLEGE SASARAM, ROHTAS",
                "ADM_SESSION": "2025-2028",
                "YEAR": "2026",
                "EXAM_MODE": "C",
                "COURSE_ID": "116",
                "COURSE_NAME": "BACHELOR OF COMPUTER APPLICATION",
                "SEMESTER": "II",
                "ENROLL_NO": "25306333025",
                "HONSUB": None,
                "HONOURS": "",
                "ROLLNO": "253061160004",
                "STUDENT_TYPE": "Regular",
                "NAME": "KOMAL SINHA",
                "FNAME": "PRASHANT KUMAR SRIVASTAVA",
                "MNAME": None,
                "GENDER": "Female",
                "DOB": "12/12/2007",
                "CATEGORY": "UR",
                "RELIGION": "Hindu",
                "MINORITY": "NO",
                "PWD": "NO",
                "MOBILE": "8434380631",
                "PHOTO": "25306333025_Photo.jpg",
                "SIGN": "25306333025_Sign.jpg",
                "SUB_CODE": "2BCA-1",
                "SUB_NAME": "DIGITAL COMPUTER ORGANISATION",
                "SUB_TYPE": "Compulsory",
                "STYPE": "Compulsory",
                "PAPER_CODE": "2BCA-1",
                "CONF_CODE": "211601",
                "PAPER_NAME": "PAPER-I",
                "PAP_TYPE": "THEORY",
                "MM": 100,
                "PM": 40,
                "VERIFY": "Verified",
                "MARK1": "82",
                "MRK1_BY": None,
                "MRK1_AT": None,
                "MARK2": None,
                "MRK2_BY": None,
                "MRK2_AT": None,
                "MRK_LOCK": None,
                "MRK_LOCK_BY": None,
                "MRK_LOCK_AT": None,
                "BARCODE": "21160100304",
                "OMR_NO": "200013",
                "OMR_SR": "4",
                "LOCK": None,
                "EWS": None,
                "MRK_DT": None,
                "COURSE_SHRT": None,
                "RSF": None,
                "PAP_SR": None,
                "CREDIT": None,
                "COADING": None,
                "REMARK": None,
                "GRP": None,
                "PRMRK_LAST_DT": None,
            },
        ),
    ),
    "scheme": MasterSpec(
        key="scheme",
        title="Exam Scheme Master",
        description="Course & paper examination scheme rules (scheme)",
        model=Scheme,
        table_name="scheme",
        pk_field="ID",
        pk_attr="id",
        pk_column="id",
        pk_auto=True,
        fields=(
            _f("ID", "ID", ftype="int"),
            _f("EXAM_MODE", "Exam Mode", filterable=True),
            _f("COURSE_ID", "Course ID", searchable=True, filterable=True),
            _f("COURSE_NAME", "Course Name", searchable=True),
            _f("SEMESTER", "Semester", filterable=True),
            _f("SUB_TYPE", "Subject Type", filterable=True),
            _f("SUB_CODE", "Subject Code", searchable=True),
            _f("SUB_NAME", "Subject Name", searchable=True),
            _f("PAP_CODE", "Paper Code", searchable=True),
            _f("PAP_NAME", "Paper Name", searchable=True),
            _f("PAP_TYPE", "Paper Type", filterable=True),
            _f("MM", "MM", ftype="int"),
            _f("PM", "PM", ftype="int"),
            _f("CREDIT", "Credit", summary=False),
            _f("MRK_FLD", "Mark Field", summary=False),
            _f("SUB_MAX", "Subject Max", ftype="int", summary=False),
            _f("SUB_MIN", "Subject Min", ftype="int", summary=False),
            _f("ELECTIVE", "Elective", summary=False),
            _f("ELECT_COUNT", "Elect Count", summary=False),
            _f("ELECT_REMARKS", "Elect Remarks", summary=False),
            _f("STYPE", "SType", summary=False),
            _f("CONF_CODE", "Conf Code", searchable=True),
            _f("SORT", "Sort", ftype="int", summary=False),
            _f("GRP", "Group", summary=False),
            _f("COMP", "Comp", summary=False),
            _f("EXAM_DATE", "Exam Date"),
            _f("EXAM_TIME", "Exam Time", summary=False),
            _f("CONF_OLD", "Conf Old", summary=False),
            _f("PAGES", "Pages", summary=False),
        ),
        sample_rows=(
            {
                "ID": 2054,
                "EXAM_MODE": "C",
                "COURSE_ID": "205",
                "COURSE_NAME": "M.A. (ECONOMICS)",
                "SEMESTER": "IV",
                "SUB_TYPE": "OPTIONAL",
                "SUB_CODE": "DSE-1",
                "SUB_NAME": "ELECTIVE",
                "PAP_CODE": "DSE-1-TH",
                "PAP_NAME": "ELECTIVE",
                "PAP_TYPE": "THEORY",
                "MM": 70,
                "PM": 32,
                "CREDIT": None,
                "MRK_FLD": "TH",
                "SUB_MAX": 100,
                "SUB_MIN": 46,
                "ELECTIVE": None,
                "ELECT_COUNT": None,
                "ELECT_REMARKS": None,
                "STYPE": "Optional",
                "CONF_CODE": "205403",
                "SORT": 3,
                "GRP": "B",
                "COMP": None,
                "EXAM_DATE": "2026-04-28",
                "EXAM_TIME": "02:00 PM TO 05:00 PM",
                "CONF_OLD": None,
                "PAGES": None,
            },
        ),
    ),
}


def get_master_spec(master_key: str) -> Optional[MasterSpec]:
    return MASTER_SPECS.get((master_key or "").strip().lower())


def parse_cell_value(raw: Any, fspec: FieldSpec) -> Tuple[Any, Optional[str]]:
    """Convert raw CSV/Excel/JSON value into target Python/ORM type."""
    if raw is None:
        return None, None

    if isinstance(raw, datetime):
        if fspec.ftype == "datetime":
            return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc), None
        if fspec.ftype == "str":
            return raw.strftime("%Y-%m-%d %H:%M:%S"), None
        return None, f"Invalid integer datetime for {fspec.name}"

    if isinstance(raw, date):
        if fspec.ftype == "datetime":
            return datetime(raw.year, raw.month, raw.day, tzinfo=timezone.utc), None
        if fspec.ftype == "str":
            return raw.strftime("%Y-%m-%d"), None

    if isinstance(raw, bool):
        raw_str = "Y" if raw else "N"
    elif isinstance(raw, float):
        if fspec.ftype == "int":
            if raw.is_integer():
                return int(raw), None
            return None, f"Invalid integer '{raw}' for {fspec.name}"
        raw_str = str(int(raw)) if raw.is_integer() else str(raw)
    elif isinstance(raw, int):
        if fspec.ftype == "int":
            return raw, None
        raw_str = str(raw)
    else:
        raw_str = str(raw)

    trimmed = raw_str.strip()
    if trimmed == "" or trimmed.upper() == "NULL":
        return None, None

    if fspec.ftype == "int":
        try:
            # Handle numeric strings like "100.0"
            if "." in trimmed:
                fval = float(trimmed)
                if fval.is_integer():
                    return int(fval), None
                return None, f"Invalid integer '{trimmed}' for {fspec.name}"
            return int(trimmed), None
        except ValueError:
            return None, f"Invalid integer '{trimmed}' for {fspec.name}"

    if fspec.ftype == "datetime":
        formats = (
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d",
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y",
            "%d-%m-%Y %H:%M:%S",
            "%d-%m-%Y",
        )
        # Try ISO first (handles timezone offsets like +00:00 or Z)
        try:
            iso_str = trimmed.replace("Z", "+00:00")
            dt = datetime.fromisoformat(iso_str)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc), None
        except ValueError:
            pass
        for fmt in formats:
            try:
                dt = datetime.strptime(trimmed, fmt)
                return dt.replace(tzinfo=timezone.utc), None
            except ValueError:
                continue
        return None, f"Invalid datetime '{trimmed}' for {fspec.name}"

    return trimmed, None


def _detect_delimiter(sample_text: str) -> str:
    first_line = ""
    for line in sample_text.splitlines():
        if line.strip():
            first_line = line
            break
    if not first_line:
        return ","
    candidates = ["\t", ",", ";", "|"]
    counts = {d: first_line.count(d) for d in candidates}
    best = max(candidates, key=lambda d: counts[d])
    return best if counts[best] > 0 else ","


def parse_tabular_input(
    spec: MasterSpec,
    *,
    file_bytes: Optional[bytes] = None,
    filename: Optional[str] = None,
    raw_text: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Parse uploaded XLSX/CSV/TSV/TXT or pasted text into normalized rows + column diagnostics.
    """
    headers: List[str] = []
    raw_rows: List[List[Any]] = []
    detected_format = "text"

    if file_bytes is not None:
        ext = (filename or "").lower().rsplit(".", 1)[-1] if filename and "." in filename else ""
        if ext in ("xlsx", "xlsm"):
            detected_format = "xlsx"
            wb = load_workbook(filename=io.BytesIO(file_bytes), read_only=True, data_only=True)
            try:
                ws = wb.active
                row_iter = ws.iter_rows(values_only=True)
                for r in row_iter:
                    if r and any(cell is not None and str(cell).strip() != "" for cell in r):
                        headers = [str(c).strip() if c is not None else "" for c in r]
                        break
                for r in row_iter:
                    if r and any(cell is not None and str(cell).strip() != "" for cell in r):
                        raw_rows.append(list(r))
            finally:
                wb.close()
        else:
            detected_format = ext or "csv"
            # Decode UTF-8 with BOM fallback to cp1252 / latin-1
            text_content: Optional[str] = None
            for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
                try:
                    text_content = file_bytes.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            if text_content is None:
                raise ValueError("Unable to decode file text encoding.")
            raw_text = text_content

    if raw_text is not None and detected_format != "xlsx":
        cleaned_text = raw_text.lstrip("\ufeff")
        if not cleaned_text.strip():
            raise ValueError("Uploaded file or pasted text is empty.")
        delim = _detect_delimiter(cleaned_text)
        detected_format = "tsv" if delim == "\t" else "csv"
        reader = csv.reader(io.StringIO(cleaned_text), delimiter=delim)
        for row in reader:
            if row and any(c.strip() != "" for c in row):
                if not headers:
                    headers = [c.strip() for c in row]
                else:
                    raw_rows.append(row)

    if not headers:
        raise ValueError("Could not find a header row in the uploaded data.")

    lookup = spec.header_lookup()
    col_map: List[Optional[FieldSpec]] = []
    matched_columns: List[str] = []
    unmapped_columns: List[str] = []

    for h in headers:
        fspec = lookup.get(h.strip().lower())
        col_map.append(fspec)
        if fspec:
            matched_columns.append(fspec.name)
        elif h.strip():
            unmapped_columns.append(h.strip())

    if not matched_columns:
        expected = ", ".join(f.name for f in spec.fields[:8])
        raise ValueError(
            f"No columns matched {spec.title}. Found headers: {', '.join(headers[:8])}. Expected e.g.: {expected}"
        )

    parsed_rows: List[Dict[str, Any]] = []
    row_errors: List[Dict[str, Any]] = []

    for row_idx, row in enumerate(raw_rows, start=2):
        record: Dict[str, Any] = {}
        errors_in_row: List[str] = []

        for col_idx, fspec in enumerate(col_map):
            if fspec is None:
                continue
            raw_val = row[col_idx] if col_idx < len(row) else None
            val, err = parse_cell_value(raw_val, fspec)
            if err:
                errors_in_row.append(err)
            record[fspec.name] = val

        # Check required fields (non-auto PK or explicit required fields)
        for fspec in spec.fields:
            if fspec.required and fspec.name in matched_columns and record.get(fspec.name) is None:
                errors_in_row.append(f"Missing required field {fspec.name}")
            elif fspec.required and fspec.name not in matched_columns:
                errors_in_row.append(f"Missing required column {fspec.name}")

        if errors_in_row:
            row_errors.append({"row": row_idx, "errors": errors_in_row})

        parsed_rows.append(record)

    return {
        "format": detected_format,
        "headers": headers,
        "matchedColumns": matched_columns,
        "unmappedColumns": unmapped_columns,
        "totalRows": len(parsed_rows),
        "rows": parsed_rows,
        "rowErrors": row_errors,
    }


def _sync_postgres_sequence(db: Session, spec: MasterSpec) -> None:
    if not spec.pk_auto:
        return
    bind = db.get_bind()
    if bind is None or bind.dialect.name != "postgresql":
        return
    db.execute(
        text(
            f"SELECT setval(pg_get_serial_sequence(:tbl, :col), "
            f"COALESCE((SELECT MAX({spec.pk_column}) FROM {spec.table_name}), 1), true);"
        ),
        {"tbl": spec.table_name, "col": spec.pk_column},
    )


def build_record_kwargs(spec: MasterSpec, payload: Dict[str, Any], *, partial: bool = False) -> Tuple[Dict[str, Any], List[str]]:
    kwargs: Dict[str, Any] = {}
    errors: List[str] = []
    lookup = spec.header_lookup()

    normalized_payload: Dict[str, Any] = {}
    for k, v in payload.items():
        fspec = lookup.get(k.strip().lower())
        if fspec:
            normalized_payload[fspec.name] = v

    for fspec in spec.fields:
        if fspec.name not in normalized_payload:
            if not partial and fspec.required:
                errors.append(f"{fspec.name} is required.")
            continue

        val, err = parse_cell_value(normalized_payload[fspec.name], fspec)
        if err:
            errors.append(err)
            continue
        if fspec.required and val is None:
            errors.append(f"{fspec.name} is required.")
            continue
        if fspec.name == spec.pk_field and spec.pk_auto and val is None:
            # Let database identity generate PK when omitted/null
            continue
        kwargs[fspec.attr] = val

    return kwargs, errors


def import_parsed_rows(
    db: Session,
    spec: MasterSpec,
    parsed: Dict[str, Any],
    *,
    mode: str = "upsert",
) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = parsed["rows"]
    row_error_map = {e["row"]: e["errors"] for e in parsed["rowErrors"]}

    inserted = 0
    updated = 0
    skipped = 0
    failed = 0
    errors: List[Dict[str, Any]] = []

    pk_present = spec.pk_field in parsed["matchedColumns"]
    model = spec.model
    pk_col = getattr(model, spec.pk_attr)
    field_map = spec.field_by_name()

    batch_size = 500
    for start in range(0, len(rows), batch_size):
        chunk = rows[start : start + batch_size]

        # Preload existing records in chunk by PK for fast upsert/skip
        existing_by_pk: Dict[Any, Any] = {}
        if pk_present:
            pks = [r.get(spec.pk_field) for r in chunk if r.get(spec.pk_field) is not None]
            if pks:
                existing_objs = db.query(model).filter(pk_col.in_(pks)).all()
                existing_by_pk = {getattr(obj, spec.pk_attr): obj for obj in existing_objs}

        for offset, row_data in enumerate(chunk):
            excel_row_num = start + offset + 2
            if excel_row_num in row_error_map:
                failed += 1
                if len(errors) < 100:
                    errors.append({"row": excel_row_num, "errors": row_error_map[excel_row_num]})
                continue

            pk_val = row_data.get(spec.pk_field)
            if not spec.pk_auto and (pk_val is None or str(pk_val).strip() == ""):
                failed += 1
                if len(errors) < 100:
                    errors.append({"row": excel_row_num, "errors": [f"Missing primary key {spec.pk_field}"]})
                continue

            existing_obj = existing_by_pk.get(pk_val) if pk_val is not None else None
            if existing_obj is not None:
                if mode == "insert_skip":
                    skipped += 1
                    continue
                for col_name, val in row_data.items():
                    fspec = field_map.get(col_name)
                    if fspec and fspec.name != spec.pk_field:
                        setattr(existing_obj, fspec.attr, val)
                updated += 1
            else:
                obj_kwargs: Dict[str, Any] = {}
                for col_name, val in row_data.items():
                    fspec = field_map.get(col_name)
                    if not fspec:
                        continue
                    if fspec.name == spec.pk_field and spec.pk_auto and val is None:
                        continue
                    obj_kwargs[fspec.attr] = val
                new_obj = model(**obj_kwargs)
                db.add(new_obj)
                if pk_val is not None:
                    existing_by_pk[pk_val] = new_obj
                inserted += 1

        db.flush()

    _sync_postgres_sequence(db, spec)
    db.commit()

    return {
        "master": spec.key,
        "mode": mode,
        "totalRows": len(rows),
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "failed": failed,
        "errors": errors,
    }


def query_master_records(
    db: Session,
    spec: MasterSpec,
    *,
    page: int = 1,
    page_size: int = 25,
    search: str = "",
    sort_by: Optional[str] = None,
    sort_order: str = "desc",
    filters: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    model = spec.model
    query = db.query(model)

    if search and search.strip():
        term = f"%{search.strip()}%"
        search_clauses = []
        for fspec in spec.fields:
            if fspec.searchable:
                col = getattr(model, fspec.attr)
                search_clauses.append(col.ilike(term))
        if search_clauses:
            query = query.filter(or_(*search_clauses))

    if filters:
        lookup = spec.header_lookup()
        for key, val in filters.items():
            if not val or val.strip() == "" or val.strip().upper() == "ALL":
                continue
            fspec = lookup.get(key.strip().lower())
            if fspec:
                col = getattr(model, fspec.attr)
                query = query.filter(func.lower(cast(col, String)) == val.strip().lower())

    total_count = query.count()

    # Sorting
    lookup = spec.header_lookup()
    sort_spec = lookup.get((sort_by or "").strip().lower()) if sort_by else None
    sort_col = getattr(model, sort_spec.attr if sort_spec else spec.pk_attr)
    order_fn = asc if (sort_order or "").lower() == "asc" else desc
    query = query.order_by(order_fn(sort_col))

    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 500))
    total_pages = max(1, (total_count + safe_size - 1) // safe_size)
    if safe_page > total_pages:
        safe_page = total_pages

    items = query.offset((safe_page - 1) * safe_size).limit(safe_size).all()
    return {
        "Items": [item.to_dict() for item in items],
        "TotalCount": total_count,
        "Page": safe_page,
        "PageSize": safe_size,
        "TotalPages": total_pages,
    }


def export_records_bytes(
    spec: MasterSpec,
    rows: List[Dict[str, Any]],
    *,
    fmt: str = "csv",
) -> Tuple[bytes, str, str]:
    headers = [f.name for f in spec.fields]
    if fmt.lower() == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = spec.key[:31]
        ws.append(headers)
        for row in rows:
            ws.append([row.get(h) for h in headers])
        buf = io.BytesIO()
        wb.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"{spec.key}.xlsx",
        )

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if row.get(h) is None else row.get(h) for h in headers])
    csv_bytes = ("\ufeff" + out.getvalue()).encode("utf-8")
    return csv_bytes, "text/csv; charset=utf-8", f"{spec.key}.csv"
