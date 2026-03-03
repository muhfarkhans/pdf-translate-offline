"""Render translated PDF with background page image and text overlays."""

from __future__ import annotations

import io
import os
from pathlib import Path

import fitz  # PyMuPDF
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .pdf_extract import PageBlocks

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = PROJECT_ROOT / "assets" / "fonts"

_fonts_registered = False


def _register_fonts():
    """Register Noto Sans fonts with ReportLab (once)."""
    global _fonts_registered
    if _fonts_registered:
        return

    latin_font = FONTS_DIR / "NotoSans-Regular.ttf"
    jp_font = FONTS_DIR / "NotoSansJP-Regular.ttf"

    if latin_font.exists():
        pdfmetrics.registerFont(TTFont("NotoSans", str(latin_font)))
    else:
        raise FileNotFoundError(
            f"Font not found: {latin_font}\nRun: python scripts/download_model.py --fonts-only"
        )

    if jp_font.exists():
        pdfmetrics.registerFont(TTFont("NotoSansJP", str(jp_font)))
    else:
        raise FileNotFoundError(
            f"Font not found: {jp_font}\nRun: python scripts/download_model.py --fonts-only"
        )

    _fonts_registered = True


def _get_font_name(target_lang: str) -> str:
    return "NotoSansJP" if target_lang == "ja" else "NotoSans"


def _wrap_text(text: str, target_lang: str) -> list[str]:
    """Split text into wrappable units. Character-based for CJK, word-based otherwise."""
    if target_lang == "ja":
        return list(text)
    return text.split()


def _wrap_to_width(text: str, max_width: float, font_name: str, font_size: float,
                   target_lang: str) -> list[str]:
    """Wrap text into lines that fit within max_width."""
    units = _wrap_text(text, target_lang)
    if not units:
        return []

    lines: list[str] = []
    current_line = ""

    for unit in units:
        if target_lang == "ja":
            test_line = current_line + unit
        else:
            test_line = (current_line + " " + unit) if current_line else unit

        width = pdfmetrics.stringWidth(test_line, font_name, font_size)
        if width <= max_width and "\n" not in unit:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = unit

    if current_line:
        lines.append(current_line)

    return lines


def render_translated_pdf(
    input_pdf: str,
    output_pdf: str,
    page_blocks_list: list[PageBlocks],
    translations_by_page: list[list[str]],
    dpi: int = 250,
    target_lang: str = "en",
    debug: bool = False,
):
    """Render translated PDF: background image + translated text overlay.

    Args:
        input_pdf: Path to original PDF.
        output_pdf: Path for output PDF.
        page_blocks_list: Extracted page blocks from pdf_extract.
        translations_by_page: Translated text for each block, per page.
        dpi: Resolution for background page rendering.
        target_lang: Target language code.
        debug: If True, draw bounding box rectangles.
    """
    _register_fonts()
    font_name = _get_font_name(target_lang)

    doc = fitz.open(input_pdf)
    c = canvas.Canvas(output_pdf)

    scale = dpi / 72.0

    for page_idx, page_blocks in enumerate(page_blocks_list):
        page = doc[page_blocks.page_num]
        page_width = page_blocks.width
        page_height = page_blocks.height

        # Render page to PNG image
        mat = fitz.Matrix(scale, scale)
        pix = page.get_pixmap(matrix=mat)
        img_data = pix.tobytes("png")
        img_reader = ImageReader(io.BytesIO(img_data))

        # Set canvas page size
        c.setPageSize((page_width, page_height))

        # Draw background image (full page)
        c.drawImage(img_reader, 0, 0, width=page_width, height=page_height)

        # Get translations for this page
        translations = translations_by_page[page_idx] if page_idx < len(translations_by_page) else []

        for block_idx, block in enumerate(page_blocks.blocks):
            if block_idx >= len(translations):
                break

            translated_text = translations[block_idx]
            if not translated_text:
                continue

            x0, y0, x1, y1 = block.bbox
            box_width = x1 - x0
            box_height = y1 - y0

            # Convert PyMuPDF coords (top-left origin) to ReportLab (bottom-left origin)
            rl_x = x0
            rl_y_bottom = page_height - y1  # bottom of box in RL coords

            padding = 2.0
            inner_width = box_width - 2 * padding
            inner_height = box_height - 2 * padding

            if inner_width <= 0 or inner_height <= 0:
                continue

            # Draw white background over original text
            c.setFillColorRGB(1, 1, 1)
            c.setStrokeColorRGB(1, 1, 1)
            c.rect(rl_x, rl_y_bottom, box_width, box_height, fill=1, stroke=0)

            # Auto-shrink font to fit
            font_size = 14.0
            min_font_size = 4.0
            lines = []

            while font_size >= min_font_size:
                lines = _wrap_to_width(translated_text, inner_width, font_name, font_size, target_lang)
                line_height = font_size * 1.3
                total_text_height = len(lines) * line_height
                if total_text_height <= inner_height:
                    break
                font_size -= 0.5

            # If still doesn't fit, truncate with ellipsis
            if font_size < min_font_size:
                font_size = min_font_size
                lines = _wrap_to_width(translated_text, inner_width, font_name, font_size, target_lang)
                line_height = font_size * 1.3
                max_lines = max(1, int(inner_height / line_height))
                if len(lines) > max_lines:
                    lines = lines[:max_lines]
                    if lines[-1]:
                        lines[-1] = lines[-1][:-1] + "\u2026"

            # Draw text
            c.setFillColorRGB(0, 0, 0)
            c.setFont(font_name, font_size)
            line_height = font_size * 1.3
            text_x = rl_x + padding
            # Start from top of box (in RL: top = rl_y_bottom + box_height)
            text_y = rl_y_bottom + box_height - padding - font_size

            for line in lines:
                if text_y < rl_y_bottom + padding:
                    break
                c.drawString(text_x, text_y, line)
                text_y -= line_height

            # Debug: draw bounding box
            if debug:
                c.setStrokeColorRGB(1, 0, 0)
                c.setLineWidth(0.5)
                c.rect(rl_x, rl_y_bottom, box_width, box_height, fill=0, stroke=1)

        c.showPage()

    c.save()
    doc.close()
