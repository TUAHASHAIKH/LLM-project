"""Merge a LoRA adapter into its base model and save a standalone checkpoint.

Usage:
    python -m src.train.merge_lora --adapter outputs/cpt-u70/adapter --out outputs/cpt-u70/merged
"""
from __future__ import annotations

import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    import torch
    from peft import PeftConfig, PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    pcfg = PeftConfig.from_pretrained(args.adapter)
    print(f"base: {pcfg.base_model_name_or_path}")
    base = AutoModelForCausalLM.from_pretrained(pcfg.base_model_name_or_path, torch_dtype=torch.float32)
    model = PeftModel.from_pretrained(base, args.adapter).merge_and_unload()
    tok = AutoTokenizer.from_pretrained(args.adapter)

    # Chat models must stop at <|im_end|> as well as <|endoftext|>
    im_end = tok.convert_tokens_to_ids("<|im_end|>")
    eos = [tok.convert_tokens_to_ids("<|endoftext|>"), im_end]
    model.generation_config.eos_token_id = eos
    model.generation_config.pad_token_id = tok.convert_tokens_to_ids("<|endoftext|>")

    model.to(torch.bfloat16).save_pretrained(args.out, safe_serialization=True)
    tok.save_pretrained(args.out)
    print(f"merged model saved to {args.out}")


if __name__ == "__main__":
    main()
