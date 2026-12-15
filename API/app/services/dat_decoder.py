from dataclasses import dataclass
from typing import Any, Dict, List, Optional


DAT_EXTRACTION_PRESETS: Dict[str, Dict[str, Any]] = {
    "NEP_FLAP": {
        "key": "NEP_FLAP",
        "label": "NEP_FLAP (Barcode @41, Paper @41, RollNo @52)",
        "description": "Standard NEP flap layout: BARCODE(41,11), PAPER_CODE(41,6), ROLLNO(52,12)",
        "barcode_start": 41,
        "barcode_length": 11,
        "paper_code_start": 41,
        "paper_code_length": 6,
        "rollno_start": 52,
        "rollno_length": 12,
    },
    "DATA_94": {
        "key": "DATA_94",
        "label": "DATA_94 (Barcode @41, Paper @71, RollNo @77)",
        "description": "94+ char layout: BARCODE(41,11), PAPER_CODE(71,6), ROLLNO(77,12)",
        "barcode_start": 41,
        "barcode_length": 11,
        "paper_code_start": 71,
        "paper_code_length": 6,
        "rollno_start": 77,
        "rollno_length": 12,
    },
    "DATA_102": {
        "key": "DATA_102",
        "label": "DATA_102 (Barcode @41, Paper @80, RollNo @86)",
        "description": "102+ char layout: BARCODE(41,11), PAPER_CODE(80,6), ROLLNO(86,12)",
        "barcode_start": 41,
        "barcode_length": 11,
        "paper_code_start": 80,
        "paper_code_length": 6,
        "rollno_start": 86,
        "rollno_length": 12,
    },
    "DATA_131": {
        "key": "DATA_131",
        "label": "DATA_131 (Barcode @41, Paper @109, RollNo @115)",
        "description": "131+ char layout: BARCODE(41,11), PAPER_CODE(109,6), ROLLNO(115,12)",
        "barcode_start": 41,
        "barcode_length": 11,
        "paper_code_start": 109,
        "paper_code_length": 6,
        "rollno_start": 115,
        "rollno_length": 12,
    },
}


def get_dat_extraction_presets() -> List[Dict[str, Any]]:
    result: List[Dict[str, Any]] = []
    for preset in DAT_EXTRACTION_PRESETS.values():
        min_len = max(
            preset["barcode_start"] - 1 + preset["barcode_length"],
            preset["paper_code_start"] - 1 + preset["paper_code_length"],
            preset["rollno_start"] - 1 + preset["rollno_length"],
        )
        result.append({**preset, "min_line_length": min_len})
    return result


@dataclass(frozen=True)
class DatFormatSpec:
    preset: str = "NEP_FLAP"
    barcode_start: int = 41       # 1-based character position
    barcode_length: int = 11
    paper_code_start: int = 41    # 1-based character position
    paper_code_length: int = 6
    rollno_start: int = 52        # 1-based character position
    rollno_length: int = 12

    @property
    def min_line_length(self) -> int:
        return max(
            self.barcode_start - 1 + self.barcode_length,
            self.paper_code_start - 1 + self.paper_code_length,
            self.rollno_start - 1 + self.rollno_length,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "preset": self.preset,
            "barcode_start": self.barcode_start,
            "barcode_length": self.barcode_length,
            "paper_code_start": self.paper_code_start,
            "paper_code_length": self.paper_code_length,
            "rollno_start": self.rollno_start,
            "rollno_length": self.rollno_length,
            "min_line_length": self.min_line_length,
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "DatFormatSpec":
        d = data or {}
        preset_key = str(d.get("preset") or "").strip().upper()
        base = dict(DAT_EXTRACTION_PRESETS.get(preset_key, DAT_EXTRACTION_PRESETS["NEP_FLAP"]))
        if preset_key and preset_key not in DAT_EXTRACTION_PRESETS:
            base["key"] = preset_key

        def _pos_int(val: Any, fallback: int) -> int:
            try:
                num = int(val)
                return num if num >= 1 else fallback
            except (TypeError, ValueError):
                return fallback

        # If a known preset was explicitly chosen without explicit field overrides, use the preset's offsets
        b_start = _pos_int(d.get("barcode_start"), base["barcode_start"])
        b_len = _pos_int(d.get("barcode_length"), base["barcode_length"])
        p_start = _pos_int(d.get("paper_code_start"), base["paper_code_start"])
        p_len = _pos_int(d.get("paper_code_length"), base["paper_code_length"])
        r_start = _pos_int(d.get("rollno_start"), base["rollno_start"])
        r_len = _pos_int(d.get("rollno_length"), base["rollno_length"])

        return cls(
            preset=base["key"] if preset_key else "NEP_FLAP",
            barcode_start=b_start,
            barcode_length=b_len,
            paper_code_start=p_start,
            paper_code_length=p_len,
            rollno_start=r_start,
            rollno_length=r_len,
        )


def resolve_dat_format(
    project_default: Optional[Dict[str, Any]],
    override: Optional[Dict[str, Any]] = None,
) -> DatFormatSpec:
    """
    Resolve effective DatFormatSpec.
    When an override specifies a preset (e.g. DATA_94, DATA_102, DATA_131),
    its preset offsets take precedence over old project_default offsets.
    """
    ovr = override or {}
    preset_key = str(ovr.get("preset") or "").strip().upper()
    if preset_key and preset_key in DAT_EXTRACTION_PRESETS:
        merged = {**DAT_EXTRACTION_PRESETS[preset_key], **ovr}
        return DatFormatSpec.from_dict(merged)
    merged = {**(project_default or {}), **ovr}
    return DatFormatSpec.from_dict(merged)


@dataclass
class DecodedDatRecord:
    line_number: int
    raw_line: str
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
    Standalone, maintainable .DAT file decoder module.

    Supports fixed-width OMR/flap .DAT lines (using 1-based SUBSTRING offsets
    for BARCODE, PAPER_CODE, and ROLLNO) as well as delimited CSV/TSV lines.
    """
    spec = fmt or DatFormatSpec()
    records: List[DecodedDatRecord] = []
    min_len = spec.min_line_length

    for line_no, raw_line in enumerate(raw_text.splitlines(), start=1):
        line = raw_line.rstrip("\r\n")
        if not line.strip():
            continue

        # Support delimited rows cleanly if tabs or commas are explicitly present
        if "\t" in line or "," in line:
            sep = "\t" if "\t" in line else ","
            parts = [p.strip() for p in line.split(sep)]
            if parts and parts[0].upper() in {"COURSE", "BARCODE", "LINE", "PAPER_CODE"}:
                continue
            if len(parts) >= 5:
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
                        barcode="",
                        paper_code="",
                        rollno="",
                        is_valid=False,
                        error_reason="Malformed delimited DAT record (fewer than 3 columns).",
                    )
                )
                continue
        else:
            if len(line) < min_len:
                records.append(
                    DecodedDatRecord(
                        line_number=line_no,
                        raw_line=line,
                        barcode="",
                        paper_code="",
                        rollno="",
                        is_valid=False,
                        error_reason=f"Line too short ({len(line)} chars; expected at least {min_len} for {spec.preset}).",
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
        elif "*" in paper_code:
            error_reasons.append(f"Unscanned/bad paper code read ('{paper_code}')")

        records.append(
            DecodedDatRecord(
                line_number=line_no,
                raw_line=line,
                barcode=barcode,
                paper_code=paper_code,
                rollno=rollno,
                is_valid=len(error_reasons) == 0,
                error_reason="; ".join(error_reasons) if error_reasons else None,
            )
        )

    return records
