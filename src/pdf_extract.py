"""Extract text blocks and bounding boxes from PDF pages using PyMuPDF."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import fitz  # PyMuPDF


@dataclass
class TextBlock:
    bbox: tuple[float, float, float, float]  # (x0, y0, x1, y1)
    text: str


@dataclass
class PageBlocks:
    page_num: int
    width: float
    height: float
    blocks: list[TextBlock] = field(default_factory=list)


def _normalize_whitespace(text: str) -> str:
    """Collapse whitespace runs into single spaces, strip edges."""
    return re.sub(r"\s+", " ", text).strip()


def extract_blocks(pdf_path: str) -> list[PageBlocks]:
    """Extract text blocks from every page of a PDF.

    Returns a list of PageBlocks with normalized text and bounding boxes,
    sorted in reading order (top-to-bottom, left-to-right).
    """
    doc = fitz.open(pdf_path)
    all_pages: list[PageBlocks] = []

    for page_num in range(len(doc)):
        page = doc[page_num]
        rect = page.rect
        page_blocks = PageBlocks(
            page_num=page_num,
            width=rect.width,
            height=rect.height,
        )

        raw_blocks = page.get_text("blocks")  # list of (x0,y0,x1,y1,text,block_no,block_type)

        text_blocks: list[TextBlock] = []
        for b in raw_blocks:
            # block_type 0 = text, 1 = image
            if b[6] != 0:
                continue
            text = _normalize_whitespace(b[4])
            if not text:
                continue
            text_blocks.append(TextBlock(
                bbox=(b[0], b[1], b[2], b[3]),
                text=text,
            ))

        # Sort by reading order: group by approximate row, then left-to-right
        text_blocks.sort(key=lambda tb: (round(tb.bbox[1] / 10) * 10, tb.bbox[0]))
        page_blocks.blocks = text_blocks
        all_pages.append(page_blocks)

    doc.close()
    return all_pages


def is_scan_pdf(page_blocks_list: list[PageBlocks]) -> bool:
    """Detect if a PDF is likely scanned (image-based) with little extractable text."""
    if not page_blocks_list:
        return True

    total_chars = sum(
        len(block.text)
        for pb in page_blocks_list
        for block in pb.blocks
    )
    num_pages = len(page_blocks_list)

    # Heuristic: fewer than 50 total chars or fewer than 10 chars per page on average
    if total_chars < 50:
        return True
    if num_pages > 0 and (total_chars / num_pages) < 10:
        return True

    return False
