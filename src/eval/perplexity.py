"""Perplexity on the held-out Urdu and English validation sets.

Token-level PPL = exp(total NLL / total predicted tokens), computed over non-overlapping
windows of --seq-len tokens per document (documents are not concatenated).

Usage:
    python -m src.eval.perplexity \
        --models Qwen/Qwen2.5-0.5B outputs/cpt-u50/merged outputs/cpt-u70/merged outputs/cpt-u90/merged \
        --out outputs/eval/ppl.json
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from src.data.text_utils import read_jsonl
from src.utils.tokenizers import BASE_TOKENIZER


def ppl_for_model(model_id: str, sets: dict[str, list[str]], seq_len: int, batch: int, device: str):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    # All Qwen2.5 checkpoints share the same tokenizer; use the base one so token counts match.
    tok = AutoTokenizer.from_pretrained(BASE_TOKENIZER)
    dtype = torch.float16 if device == "cuda" else torch.float32
    model = AutoModelForCausalLM.from_pretrained(model_id, dtype=dtype).to(device).eval()

    results = {}
    for name, texts in sets.items():
        windows = []
        for t in texts:
            ids = tok(t, add_special_tokens=False)["input_ids"]
            for i in range(0, len(ids), seq_len):
                w = ids[i : i + seq_len]
                if len(w) > 1:
                    windows.append(w)
        nll, n_tok = 0.0, 0
        with torch.no_grad():
            for i in range(0, len(windows), batch):
                chunk = windows[i : i + batch]
                L = max(len(w) for w in chunk)
                ids = torch.full((len(chunk), L), tok.pad_token_id or 0, dtype=torch.long)
                mask = torch.zeros((len(chunk), L), dtype=torch.long)
                for j, w in enumerate(chunk):
                    ids[j, : len(w)] = torch.tensor(w)
                    mask[j, : len(w)] = 1
                ids, mask = ids.to(device), mask.to(device)
                logits = model(input_ids=ids, attention_mask=mask).logits  # fp16 on GPU
                # One row at a time in fp32: a whole batch of 152k-vocab fp32 logits does not fit on a T4.
                for j in range(len(chunk)):
                    n = int(mask[j].sum())
                    nll += torch.nn.functional.cross_entropy(
                        logits[j, : n - 1].float(), ids[j, 1:n], reduction="sum"
                    ).item()
                    n_tok += n - 1
                del logits
        results[name] = {"ppl": math.exp(nll / max(1, n_tok)), "tokens": n_tok, "docs": len(texts)}
        print(f"  {name}: PPL={results[name]['ppl']:.2f} over {n_tok:,} tokens")
    del model
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--urdu-val", default="data/processed/urdu_val.jsonl")
    ap.add_argument("--english-val", default="data/processed/english_val.jsonl")
    ap.add_argument("--max-docs", type=int, default=500)
    ap.add_argument("--seq-len", type=int, default=1024)
    ap.add_argument("--batch-size", type=int, default=4)
    ap.add_argument("--out", default="outputs/eval/ppl.json")
    args = ap.parse_args()

    import torch

    device = "cuda" if torch.cuda.is_available() else "cpu"
    sets = {
        "urdu": [r["text"] for r in read_jsonl(args.urdu_val)][: args.max_docs],
        "english": [r["text"] for r in read_jsonl(args.english_val)][: args.max_docs],
    }
    out_path = Path(args.out)
    all_res = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
    for m in args.models:
        print(f"== {m}")
        all_res[m] = ppl_for_model(m, sets, args.seq_len, args.batch_size, device)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(all_res, indent=2), encoding="utf-8")
    print(f"saved {out_path}")


if __name__ == "__main__":
    main()
