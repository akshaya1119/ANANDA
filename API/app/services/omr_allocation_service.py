from typing import List, Tuple


def validate_starting_omr_no(starting_omr_no: str) -> int:
    """
    Validate that the user-defined starting OMR Number is a valid 6-digit number.
    """
    cleaned = (starting_omr_no or "").strip()
    if len(cleaned) != 6 or not cleaned.isdigit():
        raise ValueError("Starting OMR Number must be a valid 6-digit number (e.g. 200001).")
    val = int(cleaned)
    if val < 100000 or val > 999999:
        raise ValueError("Starting OMR Number must be between 100000 and 999999.")
    return val


def generate_omr_sequence(count: int, starting_omr_no: str) -> List[Tuple[str, int, int]]:
    """
    Reusable OMR Number and OMR Serial Number allocation logic across all workflows.

    Rules (Section 5):
    - First copy receives starting_omr_no and OMR Sr. = 1.
    - Every 25 copies, OMR Number increments by 1 and OMR Sr. restarts at 1.
    - Returns a list of (omr_no, omr_sr, sequence_no) tuples of length `count`.
    """
    if count < 0:
        raise ValueError("Copy count cannot be negative.")
    if count == 0:
        return []

    start_val = validate_starting_omr_no(starting_omr_no)
    max_omr_val = start_val + ((count - 1) // 25)
    if max_omr_val > 999999:
        raise ValueError(
            f"OMR allocation overflows 6-digit capacity (max {max_omr_val}) for {count} copies."
        )

    allocations: List[Tuple[str, int, int]] = []
    for idx in range(count):
        omr_no = f"{start_val + (idx // 25):06d}"
        omr_sr = (idx % 25) + 1
        seq_no = idx + 1
        allocations.append((omr_no, omr_sr, seq_no))
    return allocations
