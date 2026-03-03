"""Offline NMT translation using NLLB-200 or MarianMT."""

from __future__ import annotations

import os

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

# NLLB language codes
NLLB_LANG_CODES = {
    "en": "eng_Latn",
    "id": "ind_Latn",
    "ja": "jpn_Jpan",
}

# MarianMT model names for each direction
MARIAN_MODELS = {
    ("en", "id"): "Helsinki-NLP/opus-mt-en-id",
    ("id", "en"): "Helsinki-NLP/opus-mt-id-en",
    ("en", "ja"): "Helsinki-NLP/opus-mt-en-jap",
    ("ja", "en"): "Helsinki-NLP/opus-mt-jap-en",
}

NLLB_MODEL_NAME = "facebook/nllb-200-distilled-600M"


def _get_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


class Translator:
    """Offline translator supporting NLLB-200 and MarianMT."""

    def __init__(self, target_lang: str, source_lang: str = "auto", model_type: str = "nllb"):
        self.target_lang = target_lang
        self.model_type = model_type
        self.device = _get_device()
        self._cache: dict[str, str] = {}

        # Resolve source language for "auto"
        if source_lang == "auto":
            # Default: if target is ja, assume English source; otherwise assume English
            self.source_lang = "en" if target_lang != "en" else "id"
        else:
            self.source_lang = source_lang

        if model_type == "nllb":
            self._load_nllb()
        elif model_type == "marian":
            self._load_marian()
        else:
            raise ValueError(f"Unknown model_type: {model_type}")

    def _load_nllb(self):
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(NLLB_MODEL_NAME)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(NLLB_MODEL_NAME).to(self.device)
        except OSError:
            raise RuntimeError(
                f"NLLB model not found in cache. Run: python scripts/download_model.py --model nllb"
            )

        src_code = NLLB_LANG_CODES.get(self.source_lang)
        tgt_code = NLLB_LANG_CODES.get(self.target_lang)
        if not src_code or not tgt_code:
            raise ValueError(f"Unsupported language pair: {self.source_lang} -> {self.target_lang}")

        self.tokenizer.src_lang = src_code
        self._forced_bos_token_id = self.tokenizer.convert_tokens_to_ids(tgt_code)

    def _load_marian(self):
        pair = (self.source_lang, self.target_lang)
        model_name = MARIAN_MODELS.get(pair)
        if not model_name:
            raise ValueError(
                f"No MarianMT model for {self.source_lang} -> {self.target_lang}. "
                f"Available pairs: {list(MARIAN_MODELS.keys())}"
            )
        try:
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
        except OSError:
            raise RuntimeError(
                f"MarianMT model not found in cache. Run: python scripts/download_model.py --model marian"
            )
        self._forced_bos_token_id = None

    def translate_texts(self, texts: list[str], batch_size: int = 8) -> list[str]:
        """Translate a list of strings, using cache for repeated strings."""
        results: list[str] = []
        # Collect uncached texts and their indices
        to_translate: list[tuple[int, str]] = []
        for i, text in enumerate(texts):
            if text in self._cache:
                results.append(self._cache[text])
            else:
                results.append("")  # placeholder
                to_translate.append((i, text))

        # Batch translate uncached texts
        for batch_start in range(0, len(to_translate), batch_size):
            batch = to_translate[batch_start:batch_start + batch_size]
            batch_texts = [t for _, t in batch]

            inputs = self.tokenizer(
                batch_texts,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=512,
            ).to(self.device)

            gen_kwargs = {}
            if self._forced_bos_token_id is not None:
                gen_kwargs["forced_bos_token_id"] = self._forced_bos_token_id

            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=512,
                    **gen_kwargs,
                )

            decoded = self.tokenizer.batch_decode(outputs, skip_special_tokens=True)
            for (idx, original), translated in zip(batch, decoded):
                self._cache[original] = translated
                results[idx] = translated

        return results
