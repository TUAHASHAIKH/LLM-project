"""Stage 1c: build the bilingual SFT dataset in chat (messages) format.

Sources (see configs/data.yaml -> sft.sources):
    large-traversaal/urdu-instruct  (instruction, output)
    CohereLabs/aya_dataset          (inputs, targets, language == "Urdu")
    yahma/alpaca-cleaned            (instruction, input, output)

Output: data/processed/sft_mix/ (DatasetDict train/validation; columns messages, lang, source)
        outputs/stats/sft_mix.json

Usage:
    python -m src.data.build_sft --config configs/data.yaml
"""
from __future__ import annotations

import argparse
import random
from collections import Counter
from pathlib import Path

from src.data.text_utils import detect_lang, load_yaml, normalize_urdu, read_jsonl, write_json


def _norm_key(s: str) -> str:
    return "".join(s.lower().split())


def load_urdu_instruct(name: str):
    from datasets import load_dataset

    for r in load_dataset(name, split="train"):
        yield r["instruction"], r["output"], "urdu_instruct"


def load_aya_urdu(name: str):
    from datasets import load_dataset

    ds = load_dataset(name, split="train")
    ds = ds.filter(lambda r: r["language"] == "Urdu")
    for r in ds:
        yield r["inputs"], r["targets"], "aya_urdu"


def load_alpaca(name: str):
    from datasets import load_dataset

    for r in load_dataset(name, split="train"):
        instr = r["instruction"].strip()
        if r.get("input", "").strip():
            instr = f"{instr}\n\n{r['input'].strip()}"
        yield instr, r["output"], "alpaca"


LOADERS = {"urdu_instruct": load_urdu_instruct, "aya_urdu": load_aya_urdu, "alpaca": load_alpaca}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/data.yaml")
    ap.add_argument("--judge-prompts", default="data/eval/judge_prompts.jsonl")
    args = ap.parse_args()

    from datasets import Dataset, DatasetDict

    cfg = load_yaml(args.config)
    s = cfg["sft"]
    rng = random.Random(cfg["seed"])

    # leakage guard: never train on our evaluation prompts
    banned = set()
    if Path(args.judge_prompts).exists():
        banned = {_norm_key(r["prompt"]) for r in read_jsonl(args.judge_prompts)}

    pools: dict[str, list[dict]] = {"ur": [], "en": []}
    drops = Counter()
    seen = set()
    for key, src in s["sources"].items():
        rows = []
        for instr, resp, source in LOADERS[key](src["name"]):
            instr, resp = (instr or "").strip(), (resp or "").strip()
            if not instr or not resp:
                drops["empty"] += 1
                continue
            if len(resp) > s["max_response_chars"]:
                drops["too_long"] += 1
                continue
            k = _norm_key(instr)
            if k in banned:
                drops["eval_leak"] += 1
                continue
            if k in seen:
                drops["dup_instruction"] += 1
                continue
            seen.add(k)
            lang = detect_lang(instr)
            if lang == "ur":
                instr, resp = normalize_urdu(instr), normalize_urdu(resp)
            rows.append({"instruction": instr, "response": resp, "lang": lang, "source": source})
        rng.shuffle(rows)
        rows = rows[: src["max"]]
        for r in rows:
            pools[r["lang"]].append(r)
        print(f"{key}: kept {len(rows)}")

    n_ur = min(len(pools["ur"]), int(s["max_examples"] * s["urdu_share"]))
    n_en = min(len(pools["en"]), s["max_examples"] - n_ur)
    rng.shuffle(pools["ur"])
    rng.shuffle(pools["en"])
    rows = pools["ur"][:n_ur] + pools["en"][:n_en]
    rng.shuffle(rows)

    def to_chat(r):
        return {
            "messages": [
                {"role": "system", "content": s["system_prompt"]},
                {"role": "user", "content": r["instruction"]},
                {"role": "assistant", "content": r["response"]},
            ],
            "lang": r["lang"],
            "source": r["source"],
        }

    chats = [to_chat(r) for r in rows]
    val, train = chats[: s["val_size"]], chats[s["val_size"] :]
    out = Path(cfg["paths"]["processed_dir"]) / "sft_mix"
    DatasetDict(train=Dataset.from_list(train), validation=Dataset.from_list(val)).save_to_disk(str(out))

    stats = {
        "train": len(train),
        "validation": len(val),
        "by_lang": dict(Counter(r["lang"] for r in rows)),
        "by_source": dict(Counter(r["source"] for r in rows)),
        "drops": dict(drops),
        "avg_instruction_chars": sum(len(r["instruction"]) for r in rows) / max(1, len(rows)),
        "avg_response_chars": sum(len(r["response"]) for r in rows) / max(1, len(rows)),
    }
    write_json(Path(cfg["paths"]["stats_dir"]) / "sft_mix.json", stats)
    print(f"saved {out}")
    print(stats)


if __name__ == "__main__":
    main()
