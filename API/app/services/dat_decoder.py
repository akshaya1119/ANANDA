from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class DatFormatSpec:
    course: str = "NEP_V"
    folder: str = "NEP_SEM_V_24_28"
    barcode_start: int = 41       # 1-based character position
    barcode_length: int = 11
    paper_code_start: int = 41    # 1-based character position
    paper_code_length: int = 6
    rollno_start: int = 52        # 1-based character position
    rollno_length: int = 12

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "DatFormatSpec":
        d = data or {}
        return cls(
            course=str(d.get("course") or "NEP_V").strip(),
            folder=str(d.get("folder") or "NEP_SEM_V_24_28").strip(),
            barcode_start=int(d.get("barcode_start") or 41),
            barcode_length=int(d.get("barcode_length") or 11),
            paper_code_start=int(d.get("paper_code_start") or 41),
            paper_code_length=int(d.get("paper_code_length") or 6),
            rollno_start=int(d.get("rollno_start") or 52),
            rollno_length=int(d.get("rollno_length") or 12),
        )


@dataclass
class DecodedDatRecord:
    line_number: int
    raw_line: str
    course: str
    folder: str
    barcode: str
    paper_code: str
    rollno: str
    is_valid: bool
    error_reason: Optional[str] = None


def _slice_1based(line: str, start_1based: int, length: int) -> str:
    if start_1based < 1 or length < 1:
        return ""
    start_idx = start_1based - 1
    return line[start_idx : start_idx + length].strip()


def decode_dat_content(
    raw_text: str,
    fmt: Optional[DatFormatSpec] = None,
) -> List[DecodedDatRecord]:
    """
    Standalone, maintainable .DAT file decoder module (Section 6.1 & 15).

    Supports fixed-width OMR/flap .DAT lines (using 1-based offsets configured per project)
    as well as delimited CSV/TSV lines if a delimiter is detected.
    """
    spec = fmt or DatFormatSpec()
    records: List[DecodedDatRecord] = []

    for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
        line = raw_line.rstrip("\r\n")
        if not line.strip():
            continue

        course = spec.course
        folder = spec.folder

        # Support delimited rows cleanly if tabs or commas are explicitly present
        if "\t" in line or "," in line:
            sep = "\t" if "\t" in line else ","
            parts = [p.strip() for p in line.split(sep)]
            # Header skip heuristic
            if parts and parts[0].upper() in {"COURSE", "BARCODE", "LINE"}:
                continue
            if len(parts) >= 5:
                course = parts[0] or spec.course
                folder = parts[1] or spec.folder
                barcode = parts[2]
                paper_code = parts[3]
                rollno = parts[4]
            elif len(parts) >= 3:
                barcode = parts[0]
                paper_code = parts[1]
                rollno = parts[2]
            else:
                records.append(
                    DecodedDatRecord(
                        line_number=line_no,
                        raw_line=line,
                        course=course,
                        folder=folder,
                        barcode="",
                        paper_code="",
                        rollno="",
                        is_valid=False,
                        error_reason="Malformed delimited DAT record (fewer than 3 columns).",
                    )
                )
                continue
        else:
            min_len = spec.barcode_start - 1 + spec.barcode_length
            if len(line) < min_len:
                records.append(
                    DecodedDatRecord(
                        line_number=line_no,
                        raw_line=line,
                        course=course,
                        folder=folder,
                        barcode="",
                        paper_code="",
                        rollno="",
                        is_valid=False,
                        error_reason=f"Line too short ({len(line)} chars; expected at least {min_len}).",
                    )
                )
                continue

            barcode = _slice_1based(line, spec.barcode_start, spec.barcode_length)
            paper_code = _slice_1based(line, spec.paper_code_start, spec.paper_code_length)
            rollno = _slice_1based(line, spec.rollno_start, spec.rollno_length)

        error_reasons: List[str] = []
        if not barcode:
            error_reasons.append("Empty barcode")
        elif "*" in barcode:
            error_reasons.append(f"Unscanned/bad barcode read ('{barcode}')")

        if rollno and "*" in rollno:
            error_reasons.append(f"Unscanned/bad roll number read ('{rollno}')")

        if not paper_code:
            error_reasons.append("Missing paper code")

        records.append(
            DecodedDatRecord(
                line_number=line_no,
                raw_line=line,
                course=course,
                folder=folder,
                barcode=barcode,
                paper_code=paper_code,
                rollno=rollno,
                is_valid=len(error_reasons) == 0,
                error_reason="; ".join(error_reasons) if error_reasons else None,
            )
        )

    return records
