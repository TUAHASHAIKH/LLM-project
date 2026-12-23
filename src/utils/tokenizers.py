"""Tokenizer ids used across scripts.

All Qwen2.5 checkpoints share one vocabulary. Chat models use the Instruct tokenizer
(ChatML template). Set QWEN_TOKENIZER to a local folder to work offline (smoke test).
"""
import os

CHAT_TOKENIZER = os.environ.get("QWEN_TOKENIZER", "Qwen/Qwen2.5-0.5B-Instruct")
BASE_TOKENIZER = os.environ.get("QWEN_TOKENIZER", "Qwen/Qwen2.5-0.5B")
