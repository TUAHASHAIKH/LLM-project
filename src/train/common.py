"""Shared training helpers."""
from __future__ import annotations

import json
from pathlib import Path

import torch


def precision_flags() -> dict:
    """bf16 on Ampere+, fp16 on T4/V100, fp32 on CPU."""
    if not torch.cuda.is_available():
        return {"bf16": False, "fp16": False}
    if torch.cuda.is_bf16_supported():
        return {"bf16": True, "fp16": False}
    return {"bf16": False, "fp16": True}


def model_dtype() -> torch.dtype:
    # Master weights stay fp32 under fp16 AMP (fp16 weights + GradScaler fails with LoRA).
    if torch.cuda.is_available() and torch.cuda.is_bf16_supported():
        return torch.bfloat16
    return torch.float32


def build_lora(cfg_lora: dict, extra_modules_to_save=None):
    from peft import LoraConfig

    return LoraConfig(
        r=cfg_lora["r"],
        lora_alpha=cfg_lora["alpha"],
        lora_dropout=cfg_lora["dropout"],
        target_modules=cfg_lora["target_modules"],
        modules_to_save=extra_modules_to_save,
        bias="none",
        task_type="CAUSAL_LM",
    )


def save_log_history(trainer, out_dir: str | Path) -> None:
    out = Path(out_dir) / "log_history.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(trainer.state.log_history, indent=2), encoding="utf-8")


def print_trainable(model) -> None:
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"trainable params: {trainable:,} / {total:,} ({100 * trainable / total:.2f}%)")
