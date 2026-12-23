"""Shared text helpers: Urdu normalization, script detection, IO."""
from __future__ import annotations

import html
import json
import os
import unicodedata
from pathlib import Path
from typing import Iterable, Iterator

import regex as re

try:
    import ftfy
except ImportError:  # optional
    ftfy = None

# Arabic-script block + supplements + presentation forms
URDU_CHAR = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
LATIN_CHAR = re.compile(r"[A-Za-z]")
LETTER = re.compile(r"\p{L}")

HTML_TAG = re.compile(r"<[^>]{1,500}>")
URL = re.compile(r"(https?://\S+|www\.\S+)")
EMAIL = re.compile(r"\S+@\S+\.\S+")
ZERO_WIDTH = re.compile(r"[\u200b\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")  # keep ZWNJ (\u200c)
CONTROL = re.compile(r"[\p{Cc}--[\n\t]]", flags=re.V1)
REPEAT_PUNCT = re.compile(r"([!?.،۔,\-_=*~#])\1{2,}")
MULTI_SPACE = re.compile(r"[ \t\u00a0]+")
MULTI_NEWLINE = re.compile(r"\n{3,}")

# Arabic code points commonly found in Urdu web text -> preferred Urdu forms
ARABIC_TO_URDU = {
    "\u064a": "\u06cc",  # ي -> ی
    "\u0649": "\u06cc",  # ى -> ی
    "\u0643": "\u06a9",  # ك -> ک
    "\u0647": "\u06c1",  # ه -> ہ
    "\u06d5": "\u06c1",  # ە -> ہ
    "\u0660": "\u06f0", "\u0661": "\u06f1", "\u0662": "\u06f2", "\u0663": "\u06f3", "\u0664": "\u06f4",
    "\u0665": "\u06f5", "\u0666": "\u06f6", "\u0667": "\u06f7", "\u0668": "\u06f8", "\u0669": "\u06f9",
}
ARABIC_TRANS = str.maketrans(ARABIC_TO_URDU)
LATIN_TO_URDU_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def urdu_ratio(text: str) -> float:
    """Share of letters that are Arabic-script."""
    letters = LETTER.findall(text)
    if not letters:
        return 0.0
    return sum(1 for c in letters if URDU_CHAR.match(c)) / len(letters)


def detect_lang(text: str, threshold: float = 0.5) -> str:
    """Very simple ur/en detector based on script."""
    return "ur" if urdu_ratio(text) >= threshold else "en"


def normalize_urdu(text: str, convert_digits: bool = False) -> str:
    if ftfy is not None:
        text = ftfy.fix_text(text)
    text = html.unescape(text)
    # NFKC folds Arabic presentation forms (U+FB50-FEFF) back to base letters
    # and normalizes full-width / compatibility characters.
    text = unicodedata.normalize("NFKC", text)
    text = HTML_TAG.sub(" ", text)
    text = URL.sub(" ", text)
    text = EMAIL.sub(" ", text)
    text = ZERO_WIDTH.sub("", text)
    text = CONTROL.sub(" ", text)
    text = text.translate(ARABIC_TRANS)
    if convert_digits:
        text = text.translate(LATIN_TO_URDU_DIGITS)
    text = REPEAT_PUNCT.sub(r"\1", text)
    text = MULTI_SPACE.sub(" ", text)
    text = "\n".join(line.strip() for line in text.split("\n"))
    text = MULTI_NEWLINE.sub("\n\n", text)
    return text.strip()


def read_jsonl(path: str | os.PathLike) -> Iterator[dict]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def write_jsonl(path: str | os.PathLike, rows: Iterable[dict]) -> int:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


def write_json(path: str | os.PathLike, obj) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def load_yaml(path: str) -> dict:
    import yaml

    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)
