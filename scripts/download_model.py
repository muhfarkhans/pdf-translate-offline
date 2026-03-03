"""Download translation models and fonts for offline use.

Run this script once while you have internet access:
    python scripts/download_model.py --model nllb
    python scripts/download_model.py --model marian
    python scripts/download_model.py --fonts-only
"""

import argparse
import os
import sys
import urllib.request

# Avoid TensorFlow import conflicts with NumPy
os.environ.setdefault("USE_TF", "0")
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = PROJECT_ROOT / "assets" / "fonts"

FONT_URLS = {
    "NotoSans-Regular.ttf": (
        "https://github.com/notofonts/latin-greek-cyrillic/releases/download/NotoSans-v2.015/NotoSans-v2.015.zip",
        None,  # Will download directly
    ),
    "NotoSansJP-Regular.ttf": (
        "https://github.com/notofonts/cjk/releases/download/Sans2.004/08_NotoSansCJKjp.zip",
        None,
    ),
}

# Direct TTF URLs (more reliable)
FONT_DIRECT_URLS = {
    "NotoSans-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/notosans/NotoSans%5Bwdth%2Cwght%5D.ttf",
    "NotoSansJP-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/notosansjp/NotoSansJP%5Bwght%5D.ttf",
}

NLLB_MODEL = "facebook/nllb-200-distilled-600M"

MARIAN_MODELS = [
    "Helsinki-NLP/opus-mt-en-id",
    "Helsinki-NLP/opus-mt-id-en",
    "Helsinki-NLP/opus-mt-en-jap",
    "Helsinki-NLP/opus-mt-jap-en",
]


def download_fonts():
    """Download Noto Sans fonts for PDF rendering."""
    FONTS_DIR.mkdir(parents=True, exist_ok=True)

    for filename, url in FONT_DIRECT_URLS.items():
        dest = FONTS_DIR / filename
        if dest.exists():
            print(f"  Font already exists: {filename}")
            continue
        print(f"  Downloading {filename}...")
        try:
            urllib.request.urlretrieve(url, dest)
            print(f"  Saved {filename} ({dest.stat().st_size // 1024} KB)")
        except Exception as e:
            print(f"  WARNING: Could not download {filename}: {e}")
            print(f"  Please manually place {filename} in {FONTS_DIR}/")


def download_nllb():
    """Download NLLB-200-distilled-600M model."""
    # Ensure offline mode is OFF for download
    os.environ.pop("HF_HUB_OFFLINE", None)
    os.environ.pop("TRANSFORMERS_OFFLINE", None)

    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    print(f"  Downloading tokenizer for {NLLB_MODEL}...")
    AutoTokenizer.from_pretrained(NLLB_MODEL)
    print(f"  Downloading model for {NLLB_MODEL}...")
    AutoModelForSeq2SeqLM.from_pretrained(NLLB_MODEL)
    print("  NLLB model downloaded and cached.")


def download_marian():
    """Download MarianMT models for EN<->ID and EN<->JA."""
    os.environ.pop("HF_HUB_OFFLINE", None)
    os.environ.pop("TRANSFORMERS_OFFLINE", None)

    from transformers import MarianMTModel, MarianTokenizer

    for model_name in MARIAN_MODELS:
        print(f"  Downloading {model_name}...")
        try:
            MarianTokenizer.from_pretrained(model_name)
            MarianMTModel.from_pretrained(model_name)
            print(f"  {model_name} downloaded.")
        except Exception as e:
            print(f"  WARNING: Could not download {model_name}: {e}")


def main():
    parser = argparse.ArgumentParser(description="Download models and fonts for offline PDF translation")
    parser.add_argument("--model", choices=["nllb", "marian", "all"], default=None,
                        help="Which translation model to download")
    parser.add_argument("--fonts-only", action="store_true",
                        help="Only download fonts, skip models")
    args = parser.parse_args()

    print("=== Downloading fonts ===")
    download_fonts()

    if args.fonts_only:
        print("\nDone (fonts only).")
        return

    if args.model is None:
        print("\nNo --model specified. Use --model nllb or --model marian to download translation models.")
        return

    if args.model in ("nllb", "all"):
        print("\n=== Downloading NLLB model ===")
        download_nllb()

    if args.model in ("marian", "all"):
        print("\n=== Downloading MarianMT models ===")
        download_marian()

    print("\nDone. You can now run the translator offline.")


if __name__ == "__main__":
    main()
