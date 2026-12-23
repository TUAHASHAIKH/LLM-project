"""Stage 2: Continual pre-training (next-token prediction) with LoRA.

Usage:
    python -m src.train.train_cpt --config configs/cpt.yaml \
        --data data/processed/cpt_mix_u70 --out outputs/cpt-u70
Smoke test (CPU):
    python -m src.train.train_cpt --config configs/cpt.yaml --data ... --out ... \
        --max-steps 2 --max-train-docs 50 --seq-len 128 --batch-size 2 --grad-accum 1
"""
from __future__ import annotations

import argparse
from itertools import chain

from src.data.text_utils import load_yaml
from src.train.common import (
    build_lora,
    model_dtype,
    precision_flags,
    print_trainable,
    save_log_history,
)


def pack(dataset, tok, seq_len: int, num_proc: int = 1):
    """Tokenize docs (+EOS), concatenate and cut into fixed-length blocks."""
    eos = tok.eos_token_id

    def tokenize(batch):
        ids = tok(batch["text"], add_special_tokens=False)["input_ids"]
        return {"input_ids": [x + [eos] for x in ids]}

    def group(batch):
        concat = list(chain.from_iterable(batch["input_ids"]))
        n = (len(concat) // seq_len) * seq_len
        blocks = [concat[i : i + seq_len] for i in range(0, n, seq_len)]
        return {"input_ids": blocks, "labels": [b[:] for b in blocks]}

    cols = dataset.column_names
    ds = dataset.map(tokenize, batched=True, remove_columns=cols, num_proc=num_proc, desc="tokenize")
    ds = ds.map(group, batched=True, batch_size=1000, num_proc=num_proc, desc=f"pack {seq_len}")
    return ds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/cpt.yaml")
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--base", default=None, help="override base_model")
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--max-train-docs", type=int, default=None)
    ap.add_argument("--seq-len", type=int, default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    ap.add_argument("--grad-accum", type=int, default=None)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--report-to", default="none", help="none | tensorboard | wandb")
    args = ap.parse_args()

    import torch
    from datasets import load_from_disk
    from peft import get_peft_model
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        Trainer,
        TrainingArguments,
        default_data_collator,
        set_seed,
    )

    cfg = load_yaml(args.config)
    t = cfg["train"]
    set_seed(cfg["seed"])
    base = args.base or cfg["base_model"]
    seq_len = args.seq_len or cfg["max_seq_len"]

    tok = AutoTokenizer.from_pretrained(base)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    data = load_from_disk(args.data)
    train_raw, val_raw = data["train"], data["validation"]
    if args.max_train_docs:
        train_raw = train_raw.select(range(min(args.max_train_docs, len(train_raw))))
        val_raw = val_raw.select(range(min(20, len(val_raw))))
    train_ds = pack(train_raw, tok, seq_len)
    val_ds = pack(val_raw, tok, seq_len)
    if len(val_ds) > t["max_eval_samples"]:
        val_ds = val_ds.shuffle(seed=cfg["seed"]).select(range(t["max_eval_samples"]))
    print(f"train blocks: {len(train_ds):,} ({len(train_ds) * seq_len:,} tokens), val blocks: {len(val_ds)}")

    model = AutoModelForCausalLM.from_pretrained(base, torch_dtype=model_dtype())
    if t["gradient_checkpointing"]:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        model.enable_input_require_grads()
    extra = ["embed_tokens", "lm_head"] if cfg["lora"].get("train_embeddings") else None
    model = get_peft_model(model, build_lora(cfg["lora"], extra))
    print_trainable(model)

    targs = TrainingArguments(
        output_dir=args.out,
        num_train_epochs=t["epochs"],
        max_steps=args.max_steps,
        per_device_train_batch_size=args.batch_size or t["per_device_batch_size"],
        per_device_eval_batch_size=args.batch_size or t["per_device_batch_size"],
        gradient_accumulation_steps=args.grad_accum or t["grad_accum"],
        learning_rate=t["lr"],
        warmup_ratio=t["warmup_ratio"],
        lr_scheduler_type=t["scheduler"],
        weight_decay=t["weight_decay"],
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
    trainer = Trainer(
        model=model,
        args=targs,
        train_dataset=train_ds,
        eval_dataset=val_ds,
        data_collator=default_data_collator,
    )
    trainer.train(resume_from_checkpoint=args.resume or None)
    metrics = trainer.evaluate()
    print({"final_eval_loss": metrics["eval_loss"]})

    model.save_pretrained(f"{args.out}/adapter")
    tok.save_pretrained(f"{args.out}/adapter")
    save_log_history(trainer, args.out)
    print(f"adapter saved to {args.out}/adapter")


if __name__ == "__main__":
    main()
