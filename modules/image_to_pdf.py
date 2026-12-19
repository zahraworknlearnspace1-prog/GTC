"""Image-to-PDF conversion helpers."""
from __future__ import annotations

import re
from io import BytesIO
from typing import Iterable

from PIL import Image, ImageOps
from reportlab.lib.pagesizes import A4, A5, letter, landscape, portrait
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


PAGE_SIZES = {"A4": A4, "A5": A5, "Letter": letter}


def _safe_name(name: str) -> str:
    base_name = re.sub(r"\.pdf$", "", name.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", base_name).strip("_")
    return cleaned[:70] or "GTC_Image_to_PDF"


def build_pdf(
    files: Iterable[tuple[str, bytes]],
    paper: str = "A4",
    orientation: str = "Portrait",
    margin_mm: int = 8,
    fit_mode: str = "Contain",
    quality: int = 90,
) -> bytes:
    """Create one PDF page per input image, preserving proportions by default."""
    output = BytesIO()
    pages = list(files)
    if not pages:
        raise ValueError("Belum ada gambar untuk dikonversi.")

    pdf = canvas.Canvas(output, pageCompression=1)
    margin = margin_mm * 72 / 25.4

    for _, content in pages:
        with Image.open(BytesIO(content)) as opened:
            image = ImageOps.exif_transpose(opened).convert("RGB")
            if paper == "Original image":
                # 96 DPI gives a practical page size for phone photos.
                page_w = image.width * 72 / 96 + 2 * margin
                page_h = image.height * 72 / 96 + 2 * margin
            else:
                page_w, page_h = PAGE_SIZES.get(paper, A4)
                if orientation == "Landscape":
                    page_w, page_h = landscape((page_w, page_h))
                elif orientation == "Portrait":
                    page_w, page_h = portrait((page_w, page_h))

            draw_w = max(1, page_w - 2 * margin)
            draw_h = max(1, page_h - 2 * margin)
            pdf.setPageSize((page_w, page_h))

            if fit_mode == "Fill":
                target_w = max(2, int(draw_w * 2))
                target_h = max(2, int(draw_h * 2))
                fitted = ImageOps.fit(image, (target_w, target_h), method=Image.Resampling.LANCZOS)
                image_to_draw = fitted
                x, y, actual_w, actual_h = margin, margin, draw_w, draw_h
            else:
                scale = min(draw_w / image.width, draw_h / image.height)
                actual_w = image.width * scale
                actual_h = image.height * scale
                x = margin + (draw_w - actual_w) / 2
                y = margin + (draw_h - actual_h) / 2
                image_to_draw = image

            # Re-encode at the selected quality to keep output size manageable.
            jpeg_buffer = BytesIO()
            image_to_draw.save(jpeg_buffer, format="JPEG", quality=max(50, min(100, quality)), optimize=True)
            jpeg_buffer.seek(0)
            pdf.drawImage(ImageReader(jpeg_buffer), x, y, width=actual_w, height=actual_h, mask="auto")

            pdf.showPage()

    pdf.save()
    return output.getvalue()


def safe_pdf_filename(name: str) -> str:
    return f"{_safe_name(name)}.pdf"
