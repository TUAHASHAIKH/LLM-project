"""Generate answers to the judge prompts with one model.

Chat models (instruct / SFT) use the ChatML template with our system prompt.
The raw base model has no chat ability, so it gets a plain completion prompt.

Usage:
    python -m src.eval.generate --model Qwen/Qwen2.5-0.5B            --name base --plain
    python -m src.eval.generate --model Qwen/Qwen2.5-0.5B-Instruct   --name instruct
    python -m src.eval.generate --model outputs/sft-direct/merged    --name sft-direct
    python -m src.eval.generate --model outputs/cpt70-sft/merged     --name cpt70-sft
"""
from __future__ import annotations

import argparse
from pathlib import Path

from tqdm import tqdm

from src.data.text_utils import load_yaml, read_jsonl, write_jsonl
from src.utils.clean_output import junk_stopper, trim
from src.utils.tokenizers import CHAT_TOKENIZER

SYSTEM = (
    "You are a helpful bilingual assistant. Reply in the same language as the user "
    "(Urdu or English) unless asked to translate."
)


def build_inputs(tok, prompt: str, plain: bool) -> str:
    if plain:
        return f"Question: {prompt}\nAnswer:"
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/eval.yaml")
    ap.add_argument("--model", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--plain", action="store_true", help="no chat template (for the base model)")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--batch-size", type=int, default=8)
    args = ap.parse_args()

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    cfg = load_yaml(args.config)
    g = cfg["generation"]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(CHAT_TOKENIZER, padding_side="left")
    model = AutoModelForCausalLM.from_pretrained(
        args.model, dtype=torch.float16 if device == "cuda" else torch.float32
    ).to(device).eval()
    stop_ids = [tok.convert_tokens_to_ids("<|im_end|>"), tok.convert_tokens_to_ids("<|endoftext|>")]

    prompts = list(read_jsonl(cfg["prompts"]))[: args.limit]
    rows = []
    for i in tqdm(range(0, len(prompts), args.batch_size), desc=args.name):
        chunk = prompts[i : i + args.batch_size]
        texts = [build_inputs(tok, p["prompt"], args.plain) for p in chunk]
        enc = tok(texts, return_tensors="pt", padding=True).to(device)
        with torch.no_grad():
            out = model.generate(
                **enc,
                max_new_tokens=g["max_new_tokens"],
                do_sample=g["temperature"] > 0,
                temperature=g["temperature"] if g["temperature"] > 0 else None,
                top_p=None,
                top_k=None,
                repetition_penalty=g["repetition_penalty"],
                eos_token_id=stop_ids,
                pad_token_id=tok.pad_token_id,
                stopping_criteria=None if args.plain else [junk_stopper(tok, enc["input_ids"].shape[1])],
            )
        for p, o in zip(chunk, out):
            resp = tok.decode(o[enc["input_ids"].shape[1] :], skip_special_tokens=True).strip()
            raw = resp
            if args.plain:  # base model rambles on; cut at the next "Question:"
                resp = resp.split("\nQuestion:")[0].strip()
            resp = trim(resp)  # end of answer = first untrained junk token (see src/utils/clean_output.py)
            rows.append({**p, "model": args.name, "response": resp, "response_raw": raw})

    out = Path(cfg["generations_dir"]) / f"{args.name}.jsonl"
    write_jsonl(out, rows)
    print(f"saved {len(rows)} generations -> {out}")


if __name__ == "__main__":
    main()
