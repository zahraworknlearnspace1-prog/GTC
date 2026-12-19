"""OCR and robust text parsing for Payment Method Summary photos."""
from __future__ import annotations

import os
import re
from difflib import SequenceMatcher
from datetime import date
from io import BytesIO
from typing import Any

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

# Prevent Tesseract from oversubscribing the small CPU allocation on cloud hosts.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

SOURCE_ALIASES: dict[str, tuple[str, ...]] = {
    "cash": ("CASH",),
    "gofood": ("GOFOOD INT", "GO FOOD INT", "GOFOOD"),
    "grabfood": ("GRABFOOD INT", "GRAB FOOD INT", "GRABFOOD"),
    "shopeefood": ("SHOPEEFOOD INT", "SHOPEE FOOD INT", "SHOPEEFOOD"),
    "qris_shopee": ("QRIS SHOPEE", "QRIS-SHOPEE"),
    "edc": ("EDC", "CARD EDC"),
    "qris_bni": ("QRIS BNI", "BNI QRIS"),
    "qris_esb": ("QRIS ESB ORDER", "QRIS ESB", "ESB QRIS"),
    "gopay": ("GOPAY", "GO PAY"),
    "reservasi": ("RESERVASI", "RESERVATION"),
    "voucher": ("VOUCHER", "VOUCHERS"),
}

DESTINATION_ROWS: dict[int, tuple[str, str | None]] = {
    7: ("Omset Cash", "cash"),
    8: ("Omset Go Resto", "gofood"),
    9: ("Omset Grab", "grabfood"),
    10: ("Omset Shopeepay", "shopeefood"),
    11: ("Omset Qris Shopee", "qris_shopee"),
    12: ("Omset EDC", "edc"),
    13: ("Omset Qris BNI", "qris_bni"),
    14: ("Omset Qris ESB", "qris_esb"),
    15: ("Omset Gopay", "gopay"),
    16: ("Omset Reservasi", "reservasi"),
    17: ("Omset Voucher", "voucher"),
}


class OCRUnavailableError(RuntimeError):
    """Raised when the Tesseract executable is not available."""


def _normalise_label(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def _clean_amount(text: str) -> int | None:
    """Convert a single OCR money token into an integer amount."""
    cleaned = text.strip().replace("O", "0").replace("o", "0").replace("Q", "0").replace("q", "0")
    cleaned = cleaned.replace("I", "1").replace("i", "1").replace("l", "1").replace("|", "1")
    digits = re.sub(r"\D", "", cleaned)
    if not digits:
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def _total_marker(line: str) -> re.Match[str] | None:
    """Find common OCR spellings of the word Total."""
    return re.search(r"T[O0Q]T[A4]L?\b|T[O0Q]T[A4][I1\]|]", line, re.IGNORECASE)


def _numeric_tokens(text: str) -> list[str]:
    # Capture grouped values such as 18.650.500, 1.097 593, or a single 0.
    return re.findall(
        r"[0-9][0-9OoQqIiLl|., ]*|(?<![A-Za-z0-9])[OoQq](?![A-Za-z])",
        text,
    )


def _amount_after_total(line: str) -> int | None:
    """Read an amount only when it occurs after a Total marker."""
    match = _total_marker(line)
    if not match:
        return None
    candidates = _numeric_tokens(line[match.end():])
    if not candidates:
        return None
    return _clean_amount(candidates[-1])


def _find_source(line: str) -> str | None:
    compact = _normalise_label(line)
    candidates: list[tuple[int, str]] = []
    for key, aliases in SOURCE_ALIASES.items():
        for alias in aliases:
            normalized = _normalise_label(alias)
            if normalized and normalized in compact:
                candidates.append((len(normalized), key))
    if candidates:
        candidates.sort(reverse=True)
        return candidates[0][1]

    # Thermal receipt photos can turn one character into a similar-looking
    # character (for example SHOPEEFOOD -> SHOPEEFOOO). Allow a narrowly
    # bounded fuzzy match for long, isolated headings, while leaving the
    # authoritative payment-method mapping unchanged.
    if not compact or len(compact) < 7 or len(compact) > 28:
        return None
    fuzzy_by_key: dict[str, tuple[float, int, str]] = {}
    for key, aliases in SOURCE_ALIASES.items():
        for alias in aliases:
            normalized = _normalise_label(alias)
            if len(normalized) < 7:
                continue
            ratio = SequenceMatcher(None, compact, normalized).ratio()
            if ratio >= 0.84:
                candidate = (ratio, len(normalized), key)
                if key not in fuzzy_by_key or candidate > fuzzy_by_key[key]:
                    fuzzy_by_key[key] = candidate
    fuzzy = sorted(fuzzy_by_key.values(), reverse=True)
    if not fuzzy:
        return None
    best_ratio, _length, best_key = fuzzy[0]
    # Require a small margin over a different method so ambiguous text is not
    # silently mapped to an incorrect payment source.
    if len(fuzzy) > 1 and best_ratio - fuzzy[1][0] < 0.045:
        return None
    return best_key


def _amount_on_source_line(line: str, source: str) -> int | None:
    """Read an inline amount only when it looks like a grouped money value.

    A bare integer on the same line as a payment method is ambiguous with
    Qty, so it is deliberately not accepted as a transaction amount.
    """
    if re.search(r"\bQ[T7]Y\b", line, re.IGNORECASE):
        return None
    aliases = sorted(SOURCE_ALIASES[source], key=len, reverse=True)
    for alias in aliases:
        tokens = alias.split()
        pattern = r"\b" + r"[\s\-_]*".join(re.escape(token) for token in tokens) + r"\b"
        match = re.search(pattern, line, re.IGNORECASE)
        if not match:
            continue
        tail = line[match.end():]
        if _total_marker(tail):
            return _amount_after_total(tail)
        candidates = _numeric_tokens(tail)
        if candidates:
            candidate = candidates[-1]
            # A grouped value or long digit string is less likely to be Qty.
            if candidate.strip() == "0" or re.search(r"[.,]", candidate) or len(re.sub(r"\D", "", candidate)) >= 5:
                return _clean_amount(candidate)
    return None


def _looks_like_unknown_method_heading(line: str) -> bool:
    """Identify a short text heading that may name an unmapped payment method."""
    if _find_source(line):
        return False
    if re.search(r"\d", line):
        return False
    compact = _normalise_label(line)
    if len(compact) < 4 or len(compact) > 28:
        return False
    excluded = {
        "PAYMENTMETHODSUMMARY", "PAYMENTMETHOD", "SUMMARY", "TOTAL", "END",
        "QTY", "QUANTITY", "METHOD", "GRANDTOTAL", "SUBTOTAL",
    }
    if compact in excluded or any(token in compact for token in ("PAYMENTMETHOD", "SUMMARY", "QUANTITY")):
        return False
    letters = sum(ch.isalpha() for ch in line)
    return letters >= 4 and len(line.strip()) <= 36

def _extract_date(text: str) -> date | None:
    # Supports both dd-mm-yyyy and yyyy-mm-dd, with ., /, or - separators.
    patterns = (
        r"\b(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(20\d{2})\b",
        r"\b(20\d{2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})\b",
    )
    for index, pattern in enumerate(patterns):
        match = re.search(pattern, text)
        if not match:
            continue
        parts = [int(part) for part in match.groups()]
        year, month, day = (parts[2], parts[1], parts[0]) if index == 0 else (parts[0], parts[1], parts[2])
        try:
            return date(year, month, day)
        except ValueError:
            return None
    return None


def parse_payment_summary_text(text: str) -> dict[str, Any]:
    """Parse the receipt while keeping Qty values separate from Total values.

    A number is never assigned to a payment method merely because it appears
    after a method heading. It must follow a Total label, except for a clearly
    grouped amount printed inline with the method label.
    """
    payments: dict[str, int | None] = {key: None for key in SOURCE_ALIASES}
    overall_total: int | None = None
    current_source: str | None = None
    current_unknown: str | None = None
    pending_source_total = False
    pending_unknown_total = False
    pending_overall_total = False
    skip_next_qty_value = False
    unrecognized_methods: list[dict[str, Any]] = []

    def save_unknown(label: str | None, amount: int | None) -> None:
        if label and amount is not None:
            unrecognized_methods.append({"label": label.strip(" :-"), "amount": amount})

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        source = _find_source(line)
        if source:
            current_source = source
            current_unknown = None
            pending_source_total = False
            pending_unknown_total = False
            pending_overall_total = False
            skip_next_qty_value = False
            inline_amount = _amount_after_total(line)
            if inline_amount is None:
                inline_amount = _amount_on_source_line(line, source)
            if inline_amount is not None:
                payments[source] = inline_amount
                current_source = None
            continue

        # A method heading that is not in the configured map is held until its
        # Total is read, then reported visibly instead of silently discarded.
        if _looks_like_unknown_method_heading(line):
            current_source = None
            current_unknown = line
            pending_source_total = False
            pending_unknown_total = False
            pending_overall_total = False
            skip_next_qty_value = False
            continue

        if re.search(r"\bQ[T7]Y\b|\bQUANTIT[Y1]\b", line, re.IGNORECASE):
            # Some printer/OCR layouts put the quantity itself on the next
            # line. That number must not be mistaken for the sales Total.
            qty_tail = re.sub(r"^.*?\bQ[T7]Y\b", "", line, flags=re.IGNORECASE)
            has_qty_value = bool(_numeric_tokens(qty_tail))
            skip_next_qty_value = not has_qty_value
            continue

        total_match = _total_marker(line)
        if total_match:
            amount = _amount_after_total(line)
            if amount is not None:
                if current_source is not None:
                    payments[current_source] = amount
                    current_source = None
                elif current_unknown is not None:
                    save_unknown(current_unknown, amount)
                    current_unknown = None
                else:
                    overall_total = amount
                pending_source_total = False
                pending_unknown_total = False
                pending_overall_total = False
            elif current_source is not None:
                pending_source_total = True
            elif current_unknown is not None:
                pending_unknown_total = True
            else:
                pending_overall_total = True
            skip_next_qty_value = False
            continue

        # Do not accept any number before a Total label. In particular, the
        # number immediately following a standalone Qty line is discarded.
        if re.fullmatch(r"[\s:;.,-]*[0-9OoQqIiLl|][0-9OoQqIiLl|., ]*", line):
            if skip_next_qty_value:
                skip_next_qty_value = False
                continue
            amount = _clean_amount(line)
            if amount is None:
                continue
            if pending_source_total and current_source is not None:
                payments[current_source] = amount
                current_source = None
                pending_source_total = False
            elif pending_unknown_total and current_unknown is not None:
                save_unknown(current_unknown, amount)
                current_unknown = None
                pending_unknown_total = False
            elif pending_overall_total:
                overall_total = amount
                pending_overall_total = False
            continue

        # A non-numeric line ends any pending Qty skip, but leaves a method
        # context active until the next Total/source heading is found.
        if skip_next_qty_value:
            skip_next_qty_value = False

    return {
        "date": _extract_date(text),
        "payments": payments,
        "overall_total": overall_total,
        "unrecognized_methods": unrecognized_methods,
        "raw_text": text,
    }

def _order_quad_points(points: Any):
    import numpy as np

    pts = np.asarray(points, dtype="float32")
    sums = pts.sum(axis=1)
    diffs = np.diff(pts, axis=1).reshape(-1)
    return np.array(
        [pts[sums.argmin()], pts[diffs.argmin()], pts[sums.argmax()], pts[diffs.argmax()]],
        dtype="float32",
    )


def _rectify_receipt(image: Image.Image) -> tuple[Image.Image, bool]:
    """Detect the paper edges and correct perspective when a clear quadrilateral exists."""
    try:
        import cv2
        import numpy as np

        rgb = np.asarray(image.convert("RGB"))
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        otsu, _ = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        threshold = max(75, min(175, int(otsu * 0.79)))
        _, binary = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY)
        kernel_size = max(11, int(round(min(gray.shape[:2]) * 0.017)))
        if kernel_size % 2 == 0:
            kernel_size += 1
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_size, kernel_size))
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        frame_area = gray.shape[0] * gray.shape[1]
        candidates = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < frame_area * 0.22 or area > frame_area * 0.97:
                continue
            perimeter = cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
            if len(approx) == 4 and cv2.isContourConvex(approx):
                candidates.append((area, approx.reshape(4, 2)))
        if not candidates:
            return image, False

        _area, corners = max(candidates, key=lambda item: item[0])
        ordered = _order_quad_points(corners)
        tl, tr, br, bl = ordered
        width = int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl)))
        height = int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl)))
        if width < 250 or height < 350:
            return image, False
        target = np.array(
            [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
            dtype="float32",
        )
        matrix = cv2.getPerspectiveTransform(ordered, target)
        warped = cv2.warpPerspective(rgb, matrix, (width, height))
        return Image.fromarray(warped), True
    except Exception:
        # OpenCV is an enhancement, not a hard requirement for processing an upload.
        return image, False


def _normalise_receipt(image: Image.Image) -> list[Image.Image]:
    """Flatten shadows and create OCR variants from the rectified paper."""
    import cv2
    import numpy as np

    gray = np.asarray(ImageOps.grayscale(image))
    min_side = min(gray.shape[:2])
    kernel_size = max(31, int(round(min_side * 0.065)))
    if kernel_size % 2 == 0:
        kernel_size += 1
    background = cv2.morphologyEx(
        gray,
        cv2.MORPH_CLOSE,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size)),
    )
    flattened = cv2.divide(gray, background, scale=255)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8)).apply(flattened)
    adaptive = cv2.adaptiveThreshold(
        flattened, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 35, 11
    )
    contrast = ImageOps.autocontrast(Image.fromarray(gray), cutoff=1)
    return [
        Image.fromarray(flattened),
        Image.fromarray(clahe),
        Image.fromarray(adaptive),
        contrast,
    ]


def _upscale_for_ocr(image: Image.Image, scale: int = 3) -> Image.Image:
    return image.resize((image.width * scale, image.height * scale), Image.Resampling.LANCZOS)


def _parse_spatial_ocr_lines(
    image: Image.Image,
    pytesseract_module: Any,
    psm: int = 6,
    scale: int = 2,
) -> tuple[dict[str, Any], str]:
    """Rebuild OCR text from Tesseract word boxes, preserving receipt row order.

    Tesseract's plain-text output can split a payment label and its Total amount
    into separate columns/lines. Grouping words by their detected line and
    sorting them left-to-right often preserves the relationship better.
    """
    from pytesseract import Output

    data = pytesseract_module.image_to_data(
        _upscale_for_ocr(image, scale),
        config=f"--oem 3 --psm {psm} -c preserve_interword_spaces=1",
        output_type=Output.DATAFRAME,
    )
    if data.empty:
        empty_text = ""
        return parse_payment_summary_text(empty_text), empty_text

    data = data.copy()
    data["text"] = data["text"].fillna("").astype(str).str.strip()
    data = data[(data["text"] != "") & (data["conf"].astype(float) >= 0)]
    if data.empty:
        empty_text = ""
        return parse_payment_summary_text(empty_text), empty_text

    line_keys = [column for column in ("page_num", "block_num", "par_num", "line_num") if column in data.columns]
    lines: list[tuple[float, str]] = []
    for _key, group in data.groupby(line_keys, sort=False):
        group = group.sort_values("left")
        text = " ".join(group["text"].tolist()).strip()
        if text:
            top = float(group["top"].min())
            lines.append((top, text))

    raw_text = "\n".join(text for _top, text in sorted(lines, key=lambda item: item[0]))
    return parse_payment_summary_text(raw_text), raw_text


def _extract_date_from_image(image: Image.Image, pytesseract_module: Any) -> tuple[date | None, int]:
    """Read the date independently from the receipt header, not from the full-page pass."""
    x1, x2 = int(image.width * 0.43), int(image.width * 0.985)
    y1, y2 = int(image.height * 0.09), int(image.height * 0.235)
    crop = image.crop((x1, y1, x2, y2))
    readings: list[date] = []
    for psm in (6, 11):
        text = pytesseract_module.image_to_string(
            _upscale_for_ocr(crop, 5),
            config=f"--oem 3 --psm {psm} -c tessedit_char_whitelist=0123456789/-",
        )
        found = _extract_date(text)
        if found:
            readings.append(found)
    if not readings:
        return None, 0
    counts: dict[date, int] = {}
    for found in readings:
        counts[found] = counts.get(found, 0) + 1
    selected = max(counts, key=counts.get)
    return selected, counts[selected]


def _numeric_amount_candidates(text: str) -> list[int]:
    values: list[int] = []
    for token in re.findall(r"[0-9][0-9OoQqIiLl|.,]*", text):
        amount = _clean_amount(token)
        if amount is not None:
            values.append(amount)
    return values


def _extract_overall_total_from_image(
    image: Image.Image,
    pytesseract_module: Any,
) -> tuple[int | None, int, str]:
    """Find the bottom-most TOTAL label, then OCR only the value aligned to it."""
    from pytesseract import Output

    scaled = _upscale_for_ocr(image, 3)
    total_y: float | None = None
    for psm in (11, 6, 4):
        data = pytesseract_module.image_to_data(
            scaled,
            config=f"--oem 3 --psm {psm}",
            output_type=Output.DATAFRAME,
        )
        if data.empty:
            continue
        hits = []
        for row in data.itertuples():
            word = str(row.text or "").strip()
            compact = _normalise_label(word)
            if not compact.startswith("TOTA"):
                continue
            center_x = (float(row.left) + float(row.width) / 2) / 3
            center_y = (float(row.top) + float(row.height) / 2) / 3
            if center_x < image.width * 0.48 and center_y > image.height * 0.62:
                hits.append(center_y)
        if hits:
            total_y = max(hits)
            break

    if total_y is None:
        # Fallback for a badly-recognised label: the grand total normally sits
        # in the last 20% of this receipt, above the printed END line.
        y1, y2 = int(image.height * 0.82), int(image.height * 0.92)
    else:
        y1 = max(0, int(total_y - image.height * 0.032))
        y2 = min(image.height, int(total_y + image.height * 0.032))

    x1, x2 = int(image.width * 0.70), int(image.width * 0.99)
    crop = image.crop((x1, y1, x2, y2))
    readings: list[tuple[int, str]] = []
    for psm in (6, 7, 11):
        text = pytesseract_module.image_to_string(
            _upscale_for_ocr(crop, 6),
            config=f"--oem 3 --psm {psm} -c tessedit_char_whitelist=0123456789.,",
        )
        readings.extend((value, text.strip()) for value in _numeric_amount_candidates(text))

    if not readings:
        return None, 0, ""
    counts: dict[int, int] = {}
    for value, _text in readings:
        counts[value] = counts.get(value, 0) + 1
    selected = max(counts, key=counts.get)
    evidence = " | ".join(dict.fromkeys(text for value, text in readings if value == selected))
    return selected, counts[selected], evidence


def read_payment_summary(image_bytes: bytes, rotation: int = 0) -> dict[str, Any]:
    """Rectify a receipt, flatten shadows, and select the best multi-pass OCR parse."""
    try:
        import pytesseract
    except Exception as exc:  # pragma: no cover - deployment fallback
        raise OCRUnavailableError("Paket pytesseract belum tersedia.") from exc

    try:
        with Image.open(BytesIO(image_bytes)) as original:
            prepared = ImageOps.exif_transpose(original).convert("RGB")
            if rotation:
                prepared = prepared.rotate(-rotation, expand=True)
            receipt, rectified = _rectify_receipt(prepared)
            variants = _normalise_receipt(receipt)
    except Exception as exc:
        raise ValueError(f"Gambar tidak dapat dibuka atau diproses: {exc}") from exc

    date_value, date_support = _extract_date_from_image(variants[0], pytesseract)
    overall_total, total_support, total_evidence = _extract_overall_total_from_image(variants[0], pytesseract)

    candidates: list[dict[str, Any]] = []
    last_error: Exception | None = None

    def run_passes(pass_variants: list[tuple[int, Image.Image]]) -> None:
        nonlocal last_error
        for variant_index, variant in pass_variants:
            for psm in (4, 6):
                try:
                    # On the primary shadow-flattened image, PSM 6's word boxes
                    # are more reliable than its plain-text columns for joining
                    # each payment heading to the correct Total amount.
                    if variant_index == 0 and psm == 6:
                        parsed, raw_text = _parse_spatial_ocr_lines(variant, pytesseract, psm=psm, scale=2)
                    else:
                        raw_text = pytesseract.image_to_string(
                            _upscale_for_ocr(variant, 2),
                            config=f"--oem 3 --psm {psm} -c preserve_interword_spaces=1",
                        )
                        parsed = parse_payment_summary_text(raw_text)
                    detected_values = [value for value in parsed["payments"].values() if value is not None]
                    detected = len(detected_values)
                    parsed_sum = sum(detected_values)
                    parsed["date"] = date_value or parsed.get("date")
                    parsed["overall_total"] = overall_total if overall_total is not None else parsed.get("overall_total")
                    target_total = parsed["overall_total"]
                    score = detected * 14
                    if parsed["date"]:
                        score += 10
                    if target_total is not None:
                        score += 12
                        difference = abs(parsed_sum - target_total)
                        if difference == 0:
                            score += 320
                        else:
                            relative_difference = difference / max(1, target_total)
                            score -= min(240, relative_difference * 300)
                    score -= len(parsed.get("unrecognized_methods", [])) * 8
                    score -= variant_index * 0.02
                    parsed.update({
                        "score": score,
                        "detected_count": detected,
                        "ocr_psm": psm,
                        "ocr_variant": variant_index,
                        "parsed_sum": parsed_sum,
                        "rectified": rectified,
                        "date_support": date_support,
                        "total_support": total_support,
                        "total_evidence": total_evidence,
                        "preprocessing": ["shadow_flattening", "clahe", "adaptive_threshold", "autocontrast"][variant_index],
                    })
                    candidates.append(parsed)
                except Exception as exc:  # try another segmentation before failing
                    last_error = exc

    # Two high-value variants are normally enough. The two stronger fallbacks
    # are only run when no primary read reconciles with the receipt's printed total.
    run_passes([(0, variants[0]), (1, variants[1])])
    has_exact_total = any(
        item["overall_total"] is not None and item["parsed_sum"] == item["overall_total"]
        for item in candidates
    )
    if not has_exact_total:
        run_passes([(2, variants[2]), (3, variants[3])])

    if not candidates:
        if last_error and "tesseract" in str(last_error).lower():
            raise OCRUnavailableError("Tesseract belum terpasang atau tidak dapat dijalankan.") from last_error
        raise RuntimeError(f"OCR gagal dijalankan: {last_error or 'hasil kosong'}")

    for candidate in candidates:
        consensus_count = 0
        agreement_score = 0
        for key, value in candidate["payments"].items():
            if value is None:
                continue
            matching = sum(
                other["payments"].get(key) == value
                for other in candidates
                if other is not candidate and other["payments"].get(key) is not None
            )
            if matching:
                consensus_count += 1
            agreement_score += matching
        candidate["consensus_count"] = consensus_count
        candidate["agreement_score"] = agreement_score
        candidate["score"] += agreement_score * 0.45 + consensus_count * 3

    best = max(candidates, key=lambda item: item["score"])
    best["ocr_pass_count"] = len(candidates)
    best["candidate_summary"] = [
        {
            "psm": item["ocr_psm"],
            "preprocessing": item["preprocessing"],
            "detected_count": item["detected_count"],
            "parsed_sum": item["parsed_sum"],
            "matches_receipt_total": item["overall_total"] is not None and item["parsed_sum"] == item["overall_total"],
        }
        for item in sorted(candidates, key=lambda item: item["score"], reverse=True)[:6]
    ]
    return best
