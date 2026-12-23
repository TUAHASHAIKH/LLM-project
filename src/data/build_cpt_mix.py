"""Stage 1b: build a CPT mix with a given Urdu token share and English replay.

The held-out validation sets are created first and are identical for every ratio,
so perplexities across ablation runs are comparable.

Output:
    data/processed/urdu_val.jsonl, data/processed/english_val.jsonl   (fixed held-out sets)
    data/processed/english_pool.jsonl                                 (cached English replay docs)
    data/processed/cpt_mix_u{XX}/   (HF DatasetDict: train / validation, columns text, lang)
    outputs/stats/cpt_mix_u{XX}.json

Usage:
    python -m src.data.build_cpt_mix --config configs/data.yaml --urdu-ratio 0.7
"""
from __future__ import annotations

import argparse
import random
from pathlib import Path

from tqdm import tqdm

from src.data.text_utils import load_yaml, normalize_urdu, read_jsonl, write_json, write_jsonl


def count_tokens(tok, texts: list[str], batch: int = 256) -> list[int]:
    out = []
    for i in range(0, len(texts), batch):
        enc = tok(texts[i : i + batch], add_special_tokens=False)["input_ids"]
        out.extend(len(x) for x in enc)
    return out


def english_stream(source: str, min_chars: int):
    from datasets import load_dataset

    if source == "wikipedia":
        ds = load_dataset("wikimedia/wikipedia", "20231101.en", split="train", streaming=True)
    elif source == "fineweb":
        ds = load_dataset("HuggingFaceFW/fineweb-edu", "sample-10BT", split="train", streaming=True)
    else:
        raise ValueError(source)
    ds = ds.shuffle(seed=42, buffer_size=10_000)
    for row in ds:
        t = row["text"].strip()
        if len(t) >= min_chars:
            yield t


def ensure_english(cfg, tok, processed: Path, need_train_tokens: int):
    """Create english_val.jsonl once and grow english_pool.jsonl until it has enough tokens."""
    m = cfg["cpt_mix"]
    val_path = processed / "english_val.jsonl"
    pool_path = processed / "english_pool.jsonl"
    pool = list(read_jsonl(pool_path)) if pool_path.exists() else []
    have = sum(r["n_tokens"] for r in pool)
    if val_path.exists() and have >= need_train_tokens:
        return list(read_jsonl(val_path)), pool

    print(f"streaming English ({m['english_source']}): have {have:,} tokens, need {need_train_tokens:,}")
    stream = english_stream(m["english_source"], m["english_min_chars"])
    # The stream is deterministic (seeded shuffle), so the first N docs are always the val set.
    val = []
    for t in stream:
        val.append({"text": t, "lang": "en"})
        if len(val) >= m["english_val_docs"]:
            break
    if not val_path.exists():
        write_jsonl(val_path, val)
    # skip docs already in the pool
    for _ in range(len(pool)):
        next(stream)
    pbar = tqdm(total=need_train_tokens, initial=have, desc="english tokens")
    buf = []
    for t in stream:
        buf.append(t)
        if len(buf) == 256:
            for text, n in zip(buf, count_tokens(tok, buf)):
                pool.append({"text": text, "lang": "en", "n_tokens": n})
                have += n
                pbar.update(n)
            buf = []
            if have >= need_train_tokens:
                break
    pbar.close()
    write_jsonl(pool_path, pool)
    return list(read_jsonl(val_path)), pool


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/data.yaml")
    ap.add_argument("--urdu-ratio", type=float, required=True, help="share of training TOKENS that are Urdu")
    ap.add_argument("--total-tokens", type=int, default=None, help="override cpt_mix.total_tokens")
    args = ap.parse_args()

    from datasets import Dataset, DatasetDict
    from transformers import AutoTokenizer

    cfg = load_yaml(args.config)
    m = cfg["cpt_mix"]
    processed = Path(cfg["paths"]["processed_dir"])
    total = args.total_tokens or m["total_tokens"]
    ur_target = int(total * args.urdu_ratio)
    en_target = total - ur_target
    tok = AutoTokenizer.from_pretrained(cfg["tokenizer"])
    rng = random.Random(cfg["seed"])

    # ---- Urdu: fixed held-out split (seeded shuffle, independent of ratio)
    urdu_docs = [r["text"] for r in read_jsonl(processed / "urdu_clean.jsonl")]
    order = list(range(len(urdu_docs)))
    random.Random(cfg["seed"]).shuffle(order)
    val_file = m.get("urdu_val_file")
    if val_file and Path(val_file).exists():
        # Use Assignment-1's own val split (already disjoint from its train split)
        vdocs = [normalize_urdu(r["text"]) for r in read_jsonl(val_file)]
        vdocs = [t for t in vdocs if len(t) >= cfg["cleaning"]["min_doc_chars"]]
        random.Random(cfg["seed"]).shuffle(vdocs)
        urdu_val = [{"text": t, "lang": "ur"} for t in vdocs[: m["urdu_val_docs"]]]
        train_idx = order
        print(f"Urdu held-out set: {len(urdu_val)} docs from {val_file}")
    else:
        n_val = min(m["urdu_val_docs"], max(1, len(urdu_docs) // 10))
        urdu_val = [{"text": urdu_docs[i], "lang": "ur"} for i in order[:n_val]]
        train_idx = order[n_val:]
    write_jsonl(processed / "urdu_val.jsonl", urdu_val)

    train_texts = [urdu_docs[i] for i in train_idx]
    ntoks = count_tokens(tok, train_texts)
    ur_available = sum(ntoks)
    ur_rows, ur_tokens, passes = [], 0, 0
    while ur_tokens < ur_target and ur_available > 0:
        passes += 1
        idx = list(range(len(train_texts)))
        rng.shuffle(idx)
        for i in idx:
            ur_rows.append({"text": train_texts[i], "lang": "ur"})
            ur_tokens += ntoks[i]
            if ur_tokens >= ur_target:
                break
    if passes > 1:
        print(f"[warn] Urdu corpus has only {ur_available:,} train tokens; repeated it {passes}x to reach {ur_target:,}")

    # ---- English replay
    en_val, pool = ensure_english(cfg, tok, processed, en_target)
    en_rows, en_tokens = [], 0
    for r in pool:
        if en_tokens >= en_target:
            break
        en_rows.append({"text": r["text"], "lang": "en"})
        en_tokens += r["n_tokens"]

    train = ur_rows + en_rows
    rng.shuffle(train)
    # validation for the training-loss curve: same fixed held-out docs for every ratio
    val = urdu_val[:300] + en_val[:300]

    tag = f"u{round(args.urdu_ratio * 100)}"
    out = processed / f"cpt_mix_{tag}"
    DatasetDict(
        train=Dataset.from_list(train), validation=Dataset.from_list(val)
    ).save_to_disk(str(out))

    stats = {
        "urdu_ratio_target": args.urdu_ratio,
        "total_tokens_target": total,
        "urdu_tokens": ur_tokens,
        "english_tokens": en_tokens,
        "urdu_ratio_actual": ur_tokens / max(1, ur_tokens + en_tokens),
        "urdu_docs": len(ur_rows),
        "english_docs": len(en_rows),
        "urdu_unique_train_tokens": ur_available,
        "urdu_passes": passes,
        "urdu_val_docs": len(urdu_val),
        "english_val_docs": len(en_val),
    }
    write_json(Path(cfg["paths"]["stats_dir"]) / f"cpt_mix_{tag}.json", stats)
    print(f"saved {out}")
    print(stats)


if __name__ == "__main__":
    main()
