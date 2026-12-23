"""Import the Assignment-1 Urdu corpus (data/{train,val,test}.txt, docs separated by
a line "<|endoftext|>") into this project.

The full train.txt is ~1.4 GB, far more than one CPT run needs (~15M tokens ≈ 70 MB of
Urdu text). We take a uniform random sample of documents (keeps the source mix) so the
upload to Kaggle/Colab stays small. Assignment-1's val.txt becomes our held-out Urdu set,
so the CPT perplexity numbers use the same validation split as Assignment 1.

Output:
    data/raw/urdu/assignment1_train_subset.jsonl     ({"text"})
    data/raw/urdu_val/assignment1_val.jsonl          ({"text"})
    outputs/stats/assignment1_import.json

Usage:
    python -m src.data.import_assignment --assignment-dir "D:/NUST STUDY/7TH SEMESTER/LLMs/ASSIGNMENT" --train-mb 200
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Iterator

from src.data.text_utils import write_json

EOT = "<|endoftext|>"


def iter_docs(path: Path) -> Iterator[str]:
    buf: list[str] = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.strip() == EOT:
                if buf:
                    yield "".join(buf).strip()
                buf = []
            else:
                buf.append(line)
    if buf and "".join(buf).strip():
        yield "".join(buf).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assignment-dir", required=True)
    ap.add_argument("--train-mb", type=float, default=200, help="approx. size of the train sample (UTF-8 MB)")
    ap.add_argument("--out-train", default="data/raw/urdu/assignment1_train_subset.jsonl")
    ap.add_argument("--out-val", default="data/raw/urdu_val/assignment1_val.jsonl")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    adir = Path(args.assignment_dir)
    train_txt, val_txt = adir / "data" / "train.txt", adir / "data" / "val.txt"
    total_bytes = train_txt.stat().st_size
    p = min(1.0, args.train_mb * 1e6 / total_bytes)
    rng = random.Random(args.seed)

    Path(args.out_train).parent.mkdir(parents=True, exist_ok=True)
    n_seen = n_kept = kept_bytes = 0
    with open(args.out_train, "w", encoding="utf-8") as f:
        for doc in iter_docs(train_txt):
            n_seen += 1
            if rng.random() < p:
                f.write(json.dumps({"text": doc}, ensure_ascii=False) + "\n")
                n_kept += 1
                kept_bytes += len(doc.encode("utf-8"))
            if n_seen % 100_000 == 0:
                print(f"  scanned {n_seen:,} docs, kept {n_kept:,}")

    Path(args.out_val).parent.mkdir(parents=True, exist_ok=True)
    n_val = 0
    with open(args.out_val, "w", encoding="utf-8") as f:
        for doc in iter_docs(val_txt):
            f.write(json.dumps({"text": doc}, ensure_ascii=False) + "\n")
            n_val += 1

    stats = {
        "assignment_train_docs": n_seen,
        "assignment_train_bytes": total_bytes,
        "sample_prob": p,
        "subset_docs": n_kept,
        "subset_mb": kept_bytes / 1e6,
        "val_docs": n_val,
    }
    write_json("outputs/stats/assignment1_import.json", stats)
    print(stats)


if __name__ == "__main__":
    main()
