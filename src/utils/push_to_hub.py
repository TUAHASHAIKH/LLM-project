"""Upload an adapter or merged model folder to the Hugging Face Hub.

Usage (after `huggingface-cli login` or with HF_TOKEN set):
    python -m src.utils.push_to_hub --folder outputs/cpt70-sft/merged  --repo <user>/qwen2.5-0.5b-urdu-en-chat
    python -m src.utils.push_to_hub --folder outputs/cpt70-sft/adapter --repo <user>/qwen2.5-0.5b-urdu-en-chat-lora
    python -m src.utils.push_to_hub --folder outputs/cpt-u70/merged    --repo <user>/qwen2.5-0.5b-urdu-cpt
"""
from __future__ import annotations

import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--private", action="store_true")
    args = ap.parse_args()

    from huggingface_hub import HfApi

    api = HfApi()
    api.create_repo(args.repo, private=args.private, exist_ok=True)
    api.upload_folder(
        folder_path=args.folder,
        repo_id=args.repo,
        ignore_patterns=["checkpoint-*", "*.pt", "optimizer*", "rng_state*"],
    )
    print(f"https://huggingface.co/{args.repo}")


if __name__ == "__main__":
    main()
