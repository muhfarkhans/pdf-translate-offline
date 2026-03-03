"""Main translation pipeline: extract -> translate -> render.

Can be used as a module or run from CLI:
    python -m src.main_pipeline --in input.pdf --out output.pdf --to ja
"""

from __future__ import annotations

import argparse
import os
import sys

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from .glossary import apply_glossary, load_glossary
from .pdf_extract import extract_blocks, is_scan_pdf
from .pdf_render import render_translated_pdf
from .translate import Translator
from .utils import ensure_dirs


def run_pipeline(
    input_path: str,
    output_path: str,
    to_lang: str,
    dpi: int = 250,
    debug: bool = False,
    glossary_path: str | None = None,
    model_type: str = "nllb",
) -> dict:
    """Run the full translation pipeline.

    Returns dict with summary: pages_processed, blocks_processed,
    scan_pdf_detected, output_path.
    """
    ensure_dirs()

    # Step 1: Extract text blocks
    page_blocks_list = extract_blocks(input_path)
    scan_detected = is_scan_pdf(page_blocks_list)

    total_blocks = sum(len(pb.blocks) for pb in page_blocks_list)

    if scan_detected or total_blocks == 0:
        return {
            "pages_processed": len(page_blocks_list),
            "blocks_processed": 0,
            "scan_pdf_detected": True,
            "output_path": None,
        }

    # Step 2: Collect all texts for batch translation
    all_texts: list[str] = []
    for pb in page_blocks_list:
        for block in pb.blocks:
            all_texts.append(block.text)

    # Step 3: Translate
    translator = Translator(target_lang=to_lang, model_type=model_type)
    translated_all = translator.translate_texts(all_texts)

    # Step 4: Apply glossary if provided
    if glossary_path:
        glossary = load_glossary(glossary_path)
        translated_all = apply_glossary(translated_all, glossary)

    # Step 5: Map translations back to pages
    translations_by_page: list[list[str]] = []
    idx = 0
    for pb in page_blocks_list:
        page_translations = []
        for _ in pb.blocks:
            page_translations.append(translated_all[idx])
            idx += 1
        translations_by_page.append(page_translations)

    # Step 6: Render output PDF
    render_translated_pdf(
        input_pdf=input_path,
        output_pdf=output_path,
        page_blocks_list=page_blocks_list,
        translations_by_page=translations_by_page,
        dpi=dpi,
        target_lang=to_lang,
        debug=debug,
    )

    return {
        "pages_processed": len(page_blocks_list),
        "blocks_processed": total_blocks,
        "scan_pdf_detected": False,
        "output_path": output_path,
    }


def main():
    parser = argparse.ArgumentParser(description="Offline PDF Translator")
    parser.add_argument("--in", dest="input", required=True, help="Input PDF path")
    parser.add_argument("--out", dest="output", required=True, help="Output PDF path")
    parser.add_argument("--to", dest="to_lang", required=True, choices=["en", "id", "ja"],
                        help="Target language")
    parser.add_argument("--dpi", type=int, default=250, help="Render DPI (default: 250)")
    parser.add_argument("--debug", action="store_true", help="Draw bounding boxes")
    parser.add_argument("--model", default="nllb", choices=["nllb", "marian"],
                        help="Translation model (default: nllb)")
    parser.add_argument("--glossary", default=None, help="Path to glossary CSV")
    args = parser.parse_args()

    result = run_pipeline(
        input_path=args.input,
        output_path=args.output,
        to_lang=args.to_lang,
        dpi=args.dpi,
        debug=args.debug,
        glossary_path=args.glossary,
        model_type=args.model,
    )

    if result["scan_pdf_detected"]:
        print("PDF appears to be scanned; OCR not enabled in MVP.")
        sys.exit(1)

    print(f"Done. Pages: {result['pages_processed']}, Blocks: {result['blocks_processed']}")
    print(f"Output: {result['output_path']}")


if __name__ == "__main__":
    main()
