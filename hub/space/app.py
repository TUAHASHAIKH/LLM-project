"""Hugging Face Space for tuahashaikh/qwen2.5-0.5b-urdu-en-chat.

Same app as app/demo.py in https://github.com/TUAHASHAIKH/LLM-project, with the model fixed.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from threading import Thread


import gradio as gr
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, TextIteratorStreamer

from clean_output import junk_stopper, trim

SYSTEM = (
    "You are a helpful bilingual assistant. Reply in the same language as the user "
    "(Urdu or English) unless asked to translate."
)
EXAMPLES = [
    "پاکستان کا قومی پھول کون سا ہے؟",
    "Translate into Urdu: Knowledge is power.",
    "اس جملے کا انگریزی میں ترجمہ کریں: آج موسم بہت خوشگوار ہے۔",
    "Explain photosynthesis in two sentences.",
    "علامہ اقبال کون تھے؟ مختصر جواب دیں۔",
]


def main():
    model_id = os.environ.get("MODEL_ID", "tuahashaikh/qwen2.5-0.5b-urdu-en-chat")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(os.environ.get("QWEN_TOKENIZER", "Qwen/Qwen2.5-0.5B-Instruct"))
    model = AutoModelForCausalLM.from_pretrained(
        model_id, dtype=torch.float16 if device == "cuda" else torch.float32
    ).to(device).eval()
    stop = [tok.convert_tokens_to_ids("<|im_end|>"), tok.convert_tokens_to_ids("<|endoftext|>")]

    def respond(message, history, temperature, max_new_tokens):
        msgs = [{"role": "system", "content": SYSTEM}]
        for turn in history:  # gradio "messages" format
            content = turn["content"]
            if isinstance(content, list):  # newer gradio: list of parts
                content = " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
            msgs.append({"role": turn["role"], "content": str(content)})
        msgs.append({"role": "user", "content": message})
        text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        enc = tok(text, return_tensors="pt").to(device)
        streamer = TextIteratorStreamer(tok, skip_prompt=True, skip_special_tokens=True)
        kwargs = dict(
            **enc,
            streamer=streamer,
            max_new_tokens=int(max_new_tokens),
            do_sample=temperature > 0,
            temperature=temperature if temperature > 0 else None,
            top_p=0.9 if temperature > 0 else None,
            top_k=None,
            repetition_penalty=1.1,
            eos_token_id=stop,
            pad_token_id=tok.pad_token_id,
            stopping_criteria=[junk_stopper(tok, enc["input_ids"].shape[1])],
        )
        Thread(target=model.generate, kwargs=kwargs).start()
        out = ""
        for piece in streamer:
            out += piece
            yield trim(out)

    css = ".message { direction: auto; unicode-bidi: plaintext; font-size: 1.05em; }"
    import inspect

    ci_params = inspect.signature(gr.ChatInterface).parameters
    kwargs = dict(
        title="Urdu–English Qwen2.5-0.5B",
        description=(
            "A small bilingual Urdu–English assistant: Qwen2.5-0.5B after continued pretraining on Urdu "
            "(with English replay) and instruction fine-tuning. A NUST LLMs course project. "
            "It runs on a free CPU, so an answer takes up to a minute, and as a 0.5B model it often "
            "gets facts wrong, especially in Urdu. "
            "[Model](https://huggingface.co/tuahashaikh/qwen2.5-0.5b-urdu-en-chat) · "
            "[Code and report](https://github.com/TUAHASHAIKH/LLM-project)<br>"
            "اردو یا انگریزی میں سوال پوچھیں۔"
        ),
        examples=[[e, 0.0, 150] for e in EXAMPLES],
        additional_inputs=[
            gr.Slider(0.0, 1.2, value=0.0, step=0.05, label="temperature (0 = greedy, as in our evaluation)"),
            gr.Slider(32, 1024, value=150, step=8, label="max new tokens (short answers drift less)"),
        ],
    )
    if "type" in ci_params:
        kwargs["type"] = "messages"
    if "css" in ci_params:
        kwargs["css"] = css
    demo = gr.ChatInterface(respond, **{k: v for k, v in kwargs.items() if k in ci_params})
    demo.launch()


if __name__ == "__main__":
    main()
