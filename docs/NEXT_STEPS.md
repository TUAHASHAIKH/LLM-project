# Next Steps (step by step)

Your Assignment-1 corpus is already prepared on the laptop:
- Random 14.5 % sample of Assignment-1 `train.txt`: 76,310 docs (199 MB) → after cleaning **66,368 docs, 110M characters (~40M Qwen tokens)**.
  Dropped: 9,703 too short, 107 low Urdu ratio, 3 exact + 129 near duplicates.
- Held-out Urdu set: Assignment-1 `val.txt`, 5,330 docs.
- Upload bundle: **`urdu-corpus.zip` (49 MB)** in the project folder.
- Stats: `outputs/stats/assignment1_import.json`, `outputs/stats/urdu_cleaning.json`.

## Step 1 — Upload the Urdu data to Kaggle (once, ~10 min of clicking)
Files to upload (both are git-ignored, never pushed to GitHub):
- `data/processed/urdu_clean.jsonl` — cleaned 200 MB random sample of Assignment-1 `train.txt`
- `data/raw/urdu_val/assignment1_val.jsonl` — Assignment-1 `val.txt` (held-out Urdu PPL set)

They are already zipped as `urdu-corpus.zip` (Kaggle unzips automatically). To rebuild the zip:
```powershell
Compress-Archive -Path data/processed/urdu_clean.jsonl, data/raw/urdu_val/assignment1_val.jsonl -DestinationPath urdu-corpus.zip -Force
```
Then on kaggle.com → **Datasets → New Dataset** → upload `urdu-corpus.zip` → title **urdu-corpus** → **Private** → Create.

## Step 2 — Kaggle account setup
1. Verify your phone number (Settings → Phone verification). Without it there is no GPU or internet.
2. Hugging Face: huggingface.co → Settings → Access Tokens → **New token (Write)**.
3. Kaggle → open any notebook → **Add-ons → Secrets** → add `HF_TOKEN` = that token.

## Step 3 — Open the runner notebook on Kaggle
1. Kaggle → **Code → New Notebook → File → Import Notebook** → GitHub → `TUAHASHAIKH/LLM-project` → `notebooks/kaggle_colab_runner.ipynb`
   (or upload the `.ipynb` file from this folder).
2. Right panel: **Accelerator = GPU T4 x2**, **Internet = On**, **Add Input** → your `urdu-corpus` dataset.
3. If the dataset path differs, fix `CORPUS = "/kaggle/input/urdu-corpus"` in the 2nd code cell.

## Step 4 — Run, in this order (one session ≈ 12 h max, 30 GPU-h/week per account)
| Session | Cells | Approx. time on T4 |
|--------:|-------|--------------------|
| 1 | setup → data → RQ1 mixes → baseline PPL → CPT main (70 %) | 3–4 h |
| 2 | CPT ablations 50 % and 90 % (can run on a teammate's account in parallel) | 5–6 h |
| 3 | SFT final (CPT→SFT) + SFT direct | 3–5 h |
| 4 | PPL of all models + generations + plots + push to HF Hub | 1 h |

Between sessions, **save outputs**: Kaggle → *Save Version → Save & Run All* keeps `/kaggle/working`; or push each merged model to HF Hub right after it finishes (`src/utils/push_to_hub.py`) and load it from the Hub in the next session.

Tip: run once with `--max-steps 20` first to measure speed, then adjust `total_tokens` in `configs/data.yaml`.

## Step 5 — Judge (on the laptop, cheap)
1. Download `outputs/eval/generations/*.jsonl` from Kaggle into the same folder here.
2. Get a free Gemini key at aistudio.google.com → **Get API key**.
3. Run:
```powershell
$env:JUDGE_API_KEY="your-key"; .venv\Scripts\python -m src.eval.judge --config configs/eval.yaml
```
4. `.venv\Scripts\python -m src.eval.make_plots` → figures in `outputs/figures/`.

## Step 6 — Report + demo
- Fill the tables in `docs/EXPERIMENTS.md` and `README.md` from `outputs/eval/ppl.json` and `outputs/eval/summary.json`.
- Write the report following `docs/REPORT_OUTLINE.md`. Dataset stats come from `outputs/stats/*.json` + Assignment-1 `DATA_CARD.md`.
- Demo: `python app/demo.py --model <hf-user>/qwen2.5-0.5b-urdu-en-chat --share` (run it on Kaggle/Colab for speed; `--share` gives a public link).

## Before final eval
- Have a native speaker proof-read the Urdu prompts in `data/eval/make_prompts.py`, then rerun `python data/eval/make_prompts.py`.
