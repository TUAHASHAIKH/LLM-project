"""Shared training helpers."""
from __future__ import annotations

import json
from pathlib import Path

import torch


def native_bf16() -> bool:
    """True only on GPUs with real bf16 hardware (Ampere+, compute capability >= 8).

    torch.cuda.is_bf16_supported() also returns True on T4/V100 because bf16 can be *emulated*
    there; that is ~10x slower and breaks TRL's bf16 kernels, so we check the hardware instead.
    """
    return torch.cuda.is_available() and torch.cuda.get_device_capability()[0] >= 8


def precision_flags() -> dict:
    """bf16 on Ampere+, fp16 AMP on T4/V100, fp32 on CPU."""
    if not torch.cuda.is_available():
        return {"bf16": False, "fp16": False}
    if native_bf16():
        return {"bf16": True, "fp16": False}
    return {"bf16": False, "fp16": True}


def model_dtype() -> torch.dtype:
    # Master weights stay fp32 under fp16 AMP (fp16 weights + GradScaler fails with LoRA).
    return torch.bfloat16 if native_bf16() else torch.float32


def patch_trl_for_old_gpus() -> None:
    """TRL's chunked-logprob kernel uses addmm(out_dtype=fp32), which needs compute capability 8.0+.
    On T4/V100 switch it to its plain fp32 fallback (same maths)."""
    if torch.cuda.is_available() and not native_bf16():
        try:
            import trl.kernels.chunked_logprob as k

            k._MM_OUT_DTYPE = False
        except Exception:  # older/newer TRL without this kernel
            pass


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


def make_training_args(args_cls=None, **kw):
    """TrainingArguments (or TRL's SFTConfig via args_cls) that work on transformers 4.x and 5.x.

    v5 folded `warmup_ratio` into a float `warmup_steps` and dropped `group_by_length`.
    Unknown keys are dropped with a notice instead of crashing.
    """
    from transformers import TrainingArguments

    TrainingArguments = args_cls or TrainingArguments  # noqa: N806
    fields = TrainingArguments.__dataclass_fields__
    if "warmup_ratio" in kw and "warmup_ratio" not in fields:
        kw["warmup_steps"] = kw.pop("warmup_ratio")
    for k in [k for k in kw if k not in fields]:
        print(f"[compat] TrainingArguments has no '{k}' in this transformers version; ignoring")
        kw.pop(k)
    return TrainingArguments(**kw)


def enable_checkpointing(model) -> None:
    """Gradient (activation) checkpointing; method was renamed in transformers 5."""
    kwargs = {"use_reentrant": False}
    if hasattr(model, "activation_checkpointing_enable"):
        model.activation_checkpointing_enable(activation_checkpointing_kwargs=kwargs)
    else:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs=kwargs)
