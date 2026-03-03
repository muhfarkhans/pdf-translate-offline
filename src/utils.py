"""Shared utility functions."""

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def sanitize_filename(name: str) -> str:
    """Remove or replace characters unsafe for filenames."""
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    name = name.strip(". ")
    return name or "document"


def ensure_dirs():
    """Create tmp/ and output/ directories if they don't exist."""
    (PROJECT_ROOT / "tmp").mkdir(exist_ok=True)
    (PROJECT_ROOT / "output").mkdir(exist_ok=True)
