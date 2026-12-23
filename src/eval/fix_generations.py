"""Trim already-saved generations at the first untrained junk token.

Generations made before src/utils/clean_output.py existed run on past the end of the
answer (see that file). With greedy decoding, cutting the saved text at the first junk
token gives the same answer as regenerating with the junk stopper.
The untouched text is kept in `response_raw`.

Usage:
    python -m src.eval.fix_generations            # all files in outputs/eval/generations
"""
from __future__ import annotations

import argparse
from pathlib import Path

from src.data.text_utils import read_jsonl, write_jsonl
from src.utils.clean_output import has_junk, trim


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="outputs/eval/generations")
    args = ap.parse_args()
    for f in sorted(Path(args.dir).glob("*.jsonl")):
        rows = list(read_jsonl(f))
        n = 0
        for r in rows:
            raw = r.setdefault("response_raw", r["response"])
            if has_junk(raw):
                n += 1
            r["response"] = trim(raw) if r.get("model") != "base" else trim(r["response"])
        write_jsonl(f, rows)
        print(f"{f.name}: {len(rows)} answers, {n} trimmed")


if __name__ == "__main__":
    main()
