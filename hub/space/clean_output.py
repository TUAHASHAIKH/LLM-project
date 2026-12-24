"""Cut SFT model output at the point where the answer has ended.

Why: Qwen2.5-0.5B *base* never trained the `<|im_end|>` embedding, and LoRA leaves the
(tied) embeddings frozen. After SFT the model knows *when* the answer is over, but at
that position its next-token distribution is almost flat (top token ~0% probability),
so greedy decoding picks a rare, untrained token instead of stopping: Hangul / CJK
characters, U+FFFD, Thai pieces, and a few code-identifier tokens
(`FilterWhere`, `PostalCodes`, `_Parms`, `RowAtIndexPath`). None of these belong in an Urdu or
English answer, so the first one marks the end of the answer.

    trim(text)               -> text before the first junk token
    JunkStop(tok, prompt_len) -> StoppingCriteria that stops generation there
"""
from __future__ import annotations

import regex as re

JUNK_RE = re.compile(
    r"[\p{Hangul}\p{Han}\p{Hiragana}\p{Katakana}\p{Thai}\uFFFD]|FilterWhere|PostalCodes|_Parms|RowAtIndexPath"
)
# While streaming, a token window can start mid-character and decode to U+FFFD even for
# clean Urdu, so the stopping check leaves U+FFFD out (trim() on the full text keeps it).
_STREAM_RE = re.compile(r"[\p{Hangul}\p{Han}\p{Hiragana}\p{Katakana}\p{Thai}]|FilterWhere|PostalCodes|_Parms|RowAtIndexPath")


def trim(text: str) -> str:
    m = JUNK_RE.search(text)
    return (text[: m.start()] if m else text).strip()


def has_junk(text: str) -> bool:
    return JUNK_RE.search(text) is not None


def junk_stopper(tok, prompt_len: int):
    """StoppingCriteria: per-sequence stop once the generated part contains a junk token."""
    import torch
    from transformers import StoppingCriteria

    class JunkStop(StoppingCriteria):
        def __call__(self, input_ids, scores, **kwargs):
            tails = tok.batch_decode(input_ids[:, max(prompt_len, input_ids.shape[1] - 4):])
            return torch.tensor([_STREAM_RE.search(t) is not None for t in tails], device=input_ids.device)

    return JunkStop()
