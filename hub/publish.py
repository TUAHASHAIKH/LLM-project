"""Upload the model cards and the in-browser demo Space to the Hugging Face Hub.

Needs a write token: run `hf auth login` once first. The ONNX weights the Space loads
are made by hub/export_onnx.py.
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
# Gradio Spaces on free CPU need a PRO account; a static Space that runs the model in the
# visitor's browser (Transformers.js) is free.
SPACE = f"{USER}/urdu-english-chat"

api = HfApi()
print("logged in as", api.whoami()["name"])
for repo, card in CARDS.items():
    api.upload_file(path_or_fileobj=str(HERE / "cards" / card), path_in_repo="README.md",
                    repo_id=f"{USER}/{repo}", commit_message="Update model card")
    print(f"card -> https://huggingface.co/{USER}/{repo}")

api.create_repo(SPACE, repo_type="space", space_sdk="static", exist_ok=True)
api.upload_folder(folder_path=str(HERE / "static-space"), repo_id=SPACE, repo_type="space",
                  commit_message="Update chat demo")
print(f"space -> https://huggingface.co/spaces/{SPACE}")
