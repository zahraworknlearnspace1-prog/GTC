"""Pure calculation helpers for the LPH AR report."""
from __future__ import annotations

import re
from typing import Any


def as_int(value: Any) -> int:
    """Convert an editable Indonesian Rupiah value into an integer.

    Accepts plain digits as well as common user-entered forms such as
    ``18.650.500``, ``Rp 18.650.500`` and ``Rp18.650.500,00``.
    """
    if value is None or value == "":
        return 0
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)

    text = str(value).strip().replace("Rp", "").replace("rp", "").strip()
    if not text:
        return 0

    negative = text.startswith("-") or (text.startswith("(") and text.endswith(")"))
    text = text.strip("() ")
    if text.startswith("-"):
        text = text[1:]

    # Drop a two-digit decimal fraction, when present. Thousands separators
    # remain and are removed below. This supports both 18.650.500,00 and
    # 18,650,500.00 without treating their decimal digits as Rupiah.
    if re.search(r"[,.]\d{2}$", text):
        text = text[:-3]

    digits = re.sub(r"\D", "", text)
    if not digits:
        return 0
    number = int(digits)
    return -number if negative else number


def calculate_lph_values(values: dict[int, Any]) -> dict[int, int]:
    """Return calculated rows using the exact rules supplied for GTC."""
    total_omset = sum(as_int(values.get(row)) for row in range(7, 18))
    nilai_faktur = (
        total_omset
        - as_int(values.get(19))
        - as_int(values.get(20))
        + as_int(values.get(22))
        + as_int(values.get(23))
    )
    sisa_setor = (
        as_int(values.get(7))
        - as_int(values.get(19))
        - as_int(values.get(20))
        + as_int(values.get(22))
        + as_int(values.get(23))
        - as_int(values.get(25))
        - as_int(values.get(23))
    )
    parkir = as_int(values.get(23))
    return {18: total_omset, 24: nilai_faktur, 26: sisa_setor, 27: parkir}
