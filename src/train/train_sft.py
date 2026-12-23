"""Stage 3: Supervised fine-tuning with the ChatML template (LoRA).

Trainer: TRL `SFTTrainer` on pre-tokenized ChatML examples. We tokenize ourselves and give
TRL the `labels` (-100 on prompt tokens), so loss is computed only on the assistant reply (+ its <|im_end|>);
system/user tokens are masked. `--no-trl` falls back to a plain transformers Trainer.
The same script trains both the final model (from the merged CPT checkpoint) and the
direct-SFT control (from the raw base model) for RQ2.

Usage:
    python -m src.train.train_sft --config configs/sft.yaml --base outputs/cpt-u70/merged --out outputs/cpt70-sft
    python -m src.train.train_sft --config configs/sft.yaml --base Qwen/Qwen2.5-0.5B      --out outputs/sft-direct
"""
from __future__ import annotations

import argparse
import os

from src.data.text_utils import load_yaml
from src.train.common import (
    build_lora,
    enable_checkpointing,
    make_training_args,
    model_dtype,
    patch_trl_for_old_gpus,
    precision_flags,
    print_trainable,
    save_log_history,
)


def tokenize_chat(example, tok, max_len: int):
    msgs = example["messages"]
    # prompt = everything up to and including "<|im_start|>assistant\n"
    # render to text, then tokenize (apply_chat_template's return type differs across versions)
    prompt_txt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True)
    full_txt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)
    prompt_ids = tok(prompt_txt, add_special_tokens=False)["input_ids"]
    full_ids = tok(full_txt, add_special_tokens=False)["input_ids"]
    # Qwen's template ends with "<|im_end|>\n": cut after the last <|im_end|> so the
    # model learns to emit <|im_end|> (the stop token) and nothing after it.
    im_end = tok.convert_tokens_to_ids("<|im_end|>")
    if im_end in full_ids:
        last = len(full_ids) - 1 - full_ids[::-1].index(im_end)
        full_ids = full_ids[: last + 1]
    full_ids = full_ids[:max_len]
    n_prompt = min(len(prompt_ids), len(full_ids))
    labels = [-100] * n_prompt + full_ids[n_prompt:]
    completion_mask = [0] * n_prompt + [1] * (len(full_ids) - n_prompt)
    return {
        "input_ids": full_ids,
        "labels": labels,
        "completion_mask": completion_mask,
        "n_target": len(full_ids) - n_prompt,
    }


class PadCollator:
    def __init__(self, pad_id: int):
        self.pad_id = pad_id

    def __call__(self, batch):
        import torch

        L = max(len(b["input_ids"]) for b in batch)
        ids, labels, mask = [], [], []
        for b in batch:
            n = len(b["input_ids"])
            ids.append(b["input_ids"] + [self.pad_id] * (L - n))
            labels.append(b["labels"] + [-100] * (L - n))
            mask.append([1] * n + [0] * (L - n))
        return {
            "input_ids": torch.tensor(ids),
            "labels": torch.tensor(labels),
            "attention_mask": torch.tensor(mask),
        }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/sft.yaml")
    ap.add_argument("--base", required=True, help="HF id or path of the model to fine-tune")
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=None)
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--max-train-examples", type=int, default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--grad-accum", type=int, default=None)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--report-to", default="none")
    ap.add_argument("--no-trl", action="store_true", help="use plain transformers Trainer instead of TRL")
    args = ap.parse_args()

    import torch
    from datasets import load_from_disk
    from peft import get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, set_seed

    cfg = load_yaml(args.config)
    t = cfg["train"]
    set_seed(cfg["seed"])

    tok = AutoTokenizer.from_pretrained(os.environ.get("QWEN_TOKENIZER", cfg["chat_template_from"]))
    tok.pad_token = "<|endoftext|>"

    data = load_from_disk(args.data or cfg["data"])
    train_raw, val_raw = data["train"], data["validation"]
    if args.max_train_examples:
        train_raw = train_raw.select(range(min(args.max_train_examples, len(train_raw))))
        val_raw = val_raw.select(range(min(20, len(val_raw))))

    fn = lambda ex: tokenize_chat(ex, tok, cfg["max_seq_len"])  # noqa: E731
    keep = lambda ex: ex["n_target"] > 0  # noqa: E731
    train_ds = train_raw.map(fn, remove_columns=train_raw.column_names, desc="tokenize").filter(keep)
    val_ds = val_raw.map(fn, remove_columns=val_raw.column_names, desc="tokenize").filter(keep)
    print(f"train: {len(train_ds):,}  val: {len(val_ds):,}")

    model = AutoModelForCausalLM.from_pretrained(args.base, dtype=model_dtype())
    if t["gradient_checkpointing"]:
        enable_checkpointing(model)
        model.enable_input_require_grads()
    model = get_peft_model(model, build_lora(cfg["lora"]))
    print_trainable(model)

    common = dict(
        output_dir=args.out,
        num_train_epochs=t["epochs"],
        max_steps=args.max_steps,
        per_device_train_batch_size=args.batch_size or t["per_device_batch_size"],
        per_device_eval_batch_size=args.batch_size or t["per_device_batch_size"],
        gradient_accumulation_steps=args.grad_accum or t["grad_accum"],
        learning_rate=t["lr"],
        warmup_ratio=t["warmup_ratio"],
        lr_scheduler_type=t["scheduler"],
        max_grad_norm=t["max_grad_norm"],
        logging_steps=t["logging_steps"] if args.max_steps < 0 else 1,
        eval_strategy="steps",
        eval_steps=t["eval_steps"] if args.max_steps < 0 else max(1, args.max_steps),
        save_strategy="steps",
        save_steps=t["save_steps"],
        save_total_limit=t["save_total_limit"],
        report_to=args.report_to,
        seed=cfg["seed"],
        dataloader_num_workers=2 if torch.cuda.is_available() else 0,
        **precision_flags(),
    )

    if args.no_trl:
        targs = make_training_args(remove_unused_columns=False, **common)
        trainer = Trainer(
            model=model,
            args=targs,
            train_dataset=train_ds.remove_columns(["n_target", "completion_mask"]),
            eval_dataset=val_ds.remove_columns(["n_target", "completion_mask"]),
            data_collator=PadCollator(tok.pad_token_id),
        )
    else:
        from trl import SFTConfig, SFTTrainer

        patch_trl_for_old_gpus()

        targs = make_training_args(
            SFTConfig,
            max_length=cfg["max_seq_len"],
            packing=False,
            completion_only_loss=True,
            pad_token="<|endoftext|>",
            **common,
        )
        trainer = SFTTrainer(
            model=model,
            args=targs,
            # pre-tokenized: TRL uses our `labels` (-100 on system/user tokens) as is
            train_dataset=train_ds.remove_columns(["n_target", "completion_mask"]),
            eval_dataset=val_ds.remove_columns(["n_target", "completion_mask"]),
            processing_class=tok,
        )
    trainer.train(resume_from_checkpoint=args.resume or None)
    print({"final_eval_loss": trainer.evaluate()["eval_loss"]})

    model.save_pretrained(f"{args.out}/adapter")
    tok.save_pretrained(f"{args.out}/adapter")
    save_log_history(trainer, args.out)
    print(f"adapter saved to {args.out}/adapter")


if __name__ == "__main__":
    main()
