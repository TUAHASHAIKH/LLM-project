"""Stage 1a: clean, filter and deduplicate the Assignment-1 Urdu corpus.

Input : data/raw/urdu/**/*.{txt,jsonl,csv}
Output: data/processed/urdu_clean.jsonl  ({"text", "source"})
        outputs/stats/urdu_cleaning.json

Usage:
    python -m src.data.clean_urdu --config configs/data.yaml
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from collections import Counter
from pathlib import Path
from typing import Iterator

from tqdm import tqdm

from src.data.text_utils import (
    load_yaml,
    normalize_urdu,
    read_jsonl,
    urdu_ratio,
    write_json,
    write_jsonl,
)

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))


def iter_raw_docs(raw_dir: Path, split_paragraphs: bool) -> Iterator[tuple[str, str]]:
    """Yield (text, source_file) from every supported file under raw_dir."""
    files = sorted(p for p in raw_dir.rglob("*") if p.is_file())
    for p in files:
        suffix = p.suffix.lower()
        try:
            if suffix == ".txt":
                text = p.read_text(encoding="utf-8", errors="replace")
                if split_paragraphs:
                    for block in text.split("\n\n"):
                        yield block, p.name
                else:
                    yield text, p.name
            elif suffix == ".jsonl":
                for row in read_jsonl(p):
                    t = row.get("text") or row.get("content") or row.get("body") or ""
                    yield t, p.name
            elif suffix == ".csv":
                with open(p, encoding="utf-8", errors="replace", newline="") as f:
                    for row in csv.DictReader(f):
                        t = row.get("text") or row.get("content") or row.get("body") or ""
                        yield t, p.name
        except Exception as e:  # keep going on a single bad file
            print(f"[warn] skipping {p}: {e}")


def filter_lines(text: str, min_chars: int, min_ratio: float) -> str:
    kept = []
    for line in text.split("\n"):
        if not line:
            kept.append("")
            continue
        if len(line) < min_chars or urdu_ratio(line) < min_ratio:
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def wikipedia_topup(max_docs: int) -> Iterator[tuple[str, str]]:
    from datasets import load_dataset

    ds = load_dataset("wikimedia/wikipedia", "20231101.ur", split="train", streaming=True)
    for i, row in enumerate(ds):
        if i >= max_docs:
            break
        yield row["text"], "wikipedia_ur"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/data.yaml")
    args = ap.parse_args()
    cfg = load_yaml(args.config)
    c = cfg["cleaning"]
    raw_dir = Path(cfg["paths"]["raw_urdu_dir"])
    out_dir = Path(cfg["paths"]["processed_dir"])
    stats_dir = Path(cfg["paths"]["stats_dir"])

    sources = [iter_raw_docs(raw_dir, c["split_paragraphs"])]
    if c.get("urdu_topup_wikipedia"):
        sources.append(wikipedia_topup(c["urdu_topup_max_docs"]))

    stats = Counter()
    chars = Counter()
    seen_hashes: set[str] = set()
    docs: list[dict] = []

    for src in sources:
        for raw, source in tqdm(src, desc="cleaning"):
            stats["raw_docs"] += 1
            chars["raw"] += len(raw)
            text = normalize_urdu(raw, convert_digits=c["convert_digits"])
            text = filter_lines(text, c["min_line_chars"], c["min_line_urdu_ratio"])
            if len(text) < c["min_doc_chars"]:
                stats["drop_too_short"] += 1
                continue
            if len(text) > c["max_doc_chars"]:
                text = text[: c["max_doc_chars"]]
                stats["truncated_long"] += 1
            if urdu_ratio(text) < c["min_doc_urdu_ratio"]:
                stats["drop_low_urdu_ratio"] += 1
                continue
            h = hashlib.md5("".join(text.split()).encode("utf-8")).hexdigest()
            if h in seen_hashes:
                stats["drop_exact_dup"] += 1
                continue
            seen_hashes.add(h)
            docs.append({"text": text, "source": source})

    stats["after_exact_dedup"] = len(docs)

    if c.get("near_dedup") and docs:
        docs, n_near = near_dedup(docs, c["minhash_threshold"], c["minhash_num_perm"])
        stats["drop_near_dup"] = n_near

    stats["final_docs"] = len(docs)
    chars["final"] = sum(len(d["text"]) for d in docs)
    by_source = Counter(d["source"] for d in docs)

    out_path = out_dir / "urdu_clean.jsonl"
    write_jsonl(out_path, docs)
    report = {
        "counts": dict(stats),
        "chars": dict(chars),
        "avg_doc_chars": chars["final"] / max(1, len(docs)),
        "docs_by_source": dict(by_source.most_common(50)),
    }
    write_json(stats_dir / "urdu_cleaning.json", report)
    print(f"wrote {len(docs)} docs -> {out_path}")
    print(report["counts"])


def near_dedup(docs: list[dict], threshold: float, num_perm: int) -> tuple[list[dict], int]:
    from datasketch import MinHash, MinHashLSH

    lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
    kept: list[dict] = []
    dropped = 0
    for i, d in enumerate(tqdm(docs, desc="near-dedup")):
        words = d["text"].split()
        shingles = {" ".join(words[j : j + 5]) for j in range(max(1, len(words) - 4))}
        m = MinHash(num_perm=num_perm)
        for s in shingles:
            m.update(s.encode("utf-8"))
        if lsh.query(m):
            dropped += 1
            continue
        lsh.insert(str(i), m)
        kept.append(d)
    return kept, dropped


if __name__ == "__main__":
    main()
