"""Upload the model cards and the demo Space to the Hugging Face Hub.

Needs a write token: run `hf auth login` once first.
    python hub/publish.py
"""
from pathlib import Path

from huggingface_hub import HfApi

HERE = Path(__file__).parent
USER = "tuahashaikh"
CARDS = {
    "qwen2.5-0.5b-urdu-en-chat": "chat.md",
    "qwen2.5-0.5b-urdu-cpt": "cpt.md",
    "qwen2.5-0.5b-urdu-en-sft-direct": "sft-direct.md",
}
SPACE = f"{USER}/urdu-english-chat"

api = HfApi()
print("logged in as", api.whoami()["name"])
for repo, card in CARDS.items():
    api.upload_file(path_or_fileobj=str(HERE / "cards" / card), path_in_repo="README.md",
                    repo_id=f"{USER}/{repo}", commit_message="Add model card")
    print(f"card -> https://huggingface.co/{USER}/{repo}")

api.create_repo(SPACE, repo_type="space", space_sdk="gradio", exist_ok=True)
api.upload_folder(folder_path=str(HERE / "space"), repo_id=SPACE, repo_type="space",
                  commit_message="Add chat demo", ignore_patterns=["__pycache__/*", ".gradio/*"])
print(f"space -> https://huggingface.co/spaces/{SPACE}")
