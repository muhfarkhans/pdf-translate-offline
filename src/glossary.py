"""Optional CSV-based glossary for post-translation term replacement."""

from __future__ import annotations

import csv
from pathlib import Path


def load_glossary(csv_path: str) -> dict[str, str]:
    """Load glossary from CSV file. Expected columns: source, target."""
    glossary: dict[str, str] = {}
    path = Path(csv_path)
    if not path.exists():
        return glossary

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if len(row) >= 2 and row[0].strip() and row[1].strip():
                glossary[row[0].strip()] = row[1].strip()
    return glossary


def apply_glossary(texts: list[str], glossary: dict[str, str]) -> list[str]:
    """Replace glossary terms in translated texts."""
    if not glossary:
        return texts

    result = []
    for text in texts:
        for source, target in glossary.items():
            text = text.replace(source, target)
        result.append(text)
    return result
