# How to run the project on Kaggle (step by step)

## 0. What is already done (on the laptop)
- **Corpus** — random 14.5 % sample of your Assignment-1 `train.txt` (76,310 docs, 199 MB) → after cleaning
  **66,368 docs, 110M characters ≈ 72M Qwen tokens**. Dropped: 9,703 too short, 107 low Urdu ratio, 3 exact + 129 near duplicates.
  Qwen's tokenizer needs **1.52 characters per Urdu token** (English ≈ 4), worth a sentence in the report.
- **Held-out Urdu set** — Assignment-1 `val.txt` (5,330 docs; the first 1,000 are used for perplexity).
- **Upload bundle** — `urdu-corpus.zip` (49 MB) in the project folder. Stats: `outputs/stats/*.json`.
- **Code** — tested end to end on CPU (`scripts/smoke_test.sh`); library versions pinned in `requirements.txt`.

## 1. Accounts (once, ~10 min)
1. **Kaggle** → profile → *Settings* → **Phone verification**. Without it: no GPU and no internet.
2. **Hugging Face** → *Settings → Access Tokens* → **Create new token**, type **Write**. Copy it.
   Note your HF username (needed in the notebook).

## 2. Upload the Urdu data (once)
kaggle.com → **Create → New Dataset** → drag `urdu-corpus.zip` → title `urdu-corpus` → visibility **Private** → **Create**.
Kaggle unzips it automatically.

## 3. Create the notebook
1. kaggle.com → **Create → New Notebook**.
2. **File → Import Notebook** → *GitHub* tab → `TUAHASHAIKH/LLM-project` → `notebooks/kaggle_runner.ipynb` → Import.
   (Or *Upload* tab with the `.ipynb` file from this folder.)
3. Right-hand panel (**Session options**):
   - **Accelerator → GPU T4 x2**
   - **Internet → On**
   - **Add Input** → click the **Your Work** chip → `urdu-corpus` → **⊕** (or paste the dataset URL in the search box)
4. **Add-ons → Secrets → Add Secret**: label `HF_TOKEN`, value = your HF write token → tick the box to attach it to this notebook.
5. In the 1st code cell set `HF_USER = "<your HF username>"`. The notebook finds the corpus files anywhere under
   `/kaggle/input`, so no path needs changing.

## 4. Quick test (~15–20 min, interactive)
Leave `QUICK_TEST = True` → **Run All**. Each phase trains only 20 steps on tiny mixes. Check:
- the setup cell prints `GPUs 2` and transformers `5.27.1`;
- phases A–D end with `done` (a failure prints the last log lines; full logs are in `outputs/logs/`);
- the perplexity table and the sample answers print (answers will be poor — 20 steps is nothing).

**Read the speed**: in the `cpt-u70` log, `train_runtime` for 20 steps × 32,768 tokens tells you tokens/second.
Full CPT = 15M tokens ≈ 458 steps, so full time ≈ `train_runtime × 458 / 20`. Expected on a T4: **~1.5–2.5 h per CPT run**.
If it would exceed ~3 h, lower `cpt_mix.total_tokens` in `configs/data.yaml` (e.g. 10M) — keep it the same for all ratios.

If a run dies with **CUDA out of memory**: in `configs/cpt.yaml` / `configs/sft.yaml` set `per_device_batch_size: 2` and `grad_accum: 16`.

## 5. Full run (~7–9 h, in the background)
1. Set `QUICK_TEST = False`.
2. Top right **Save Version** → **Save & Run All (Commit)** → **Save**.
   Kaggle runs the whole notebook on its own (max 12 h) — you can close the browser.
3. Watch progress under *View Active Events* / the version's **Logs**. Each phase prints a status line every 5 min.
4. When finished: open the version → **Output** tab → download **`results.zip`** (eval files, plots, logs, stats).
   The final models are also pushed to your HF account:
   - `HF_USER/qwen2.5-0.5b-urdu-en-chat` (final model, merged) and `...-chat-lora` (adapter)
   - `HF_USER/qwen2.5-0.5b-urdu-cpt` (CPT-70 checkpoint)
   - `HF_USER/qwen2.5-0.5b-urdu-en-sft-direct` (RQ2 control)

GPU quota is 30 h/week per account; the full run uses ~8 h of session time. A teammate's account can run it
again if something breaks.

## 5b. Alternative / backup: Google Colab (`notebooks/colab_runner.ipynb`)

Same pipeline on one Colab GPU (A100/H100 recommended: real bf16, roughly 3-5x faster than Kaggle's T4s).
1. Upload `urdu-corpus.zip` to your Google Drive (`MyDrive/`).
2. colab.research.google.com → **File → Open notebook → GitHub** → `TUAHASHAIKH/LLM-project` → `notebooks/colab_runner.ipynb`.
3. **Runtime → Change runtime type → A100 / H100.** 🔑 **Secrets** → add `HF_TOKEN`, switch on *Notebook access*.
4. Check `HF_USER`, then **Runtime → Run all** and allow Drive access. Keep the tab open.
5. Everything is written to `MyDrive/LLM-project-run/`. If Colab disconnects, just **Run all** again:
   finished jobs are skipped and training resumes from its last checkpoint.
6. At the end `MyDrive/LLM-project-run/results.zip` is the same file as Kaggle's. Models are pushed with a `-colab`
   suffix (set `HF_SUFFIX = ""` to use the main names).

## 6. Judge + plots (on the laptop)
1. Unzip `results.zip` into this project folder (it fills `outputs/`).
2. Free Gemini key: aistudio.google.com → **Get API key**.
3. Run (60 prompts × 4 models = 240 judge calls, a few minutes):
```powershell
$env:JUDGE_API_KEY="paste-key-here"; .venv\Scripts\python -m src.eval.judge
```
```powershell
.venv\Scripts\python -m src.eval.make_plots
```
Outputs: `outputs/eval/summary.json` (scores, language consistency, win/tie/loss), `outputs/eval/failures.md`
(bad answers for the failure analysis), `outputs/figures/*.png` (loss curves, RQ1 plot, judge bars).

## 7. Report and demo
- Fill `README.md` results table and `docs/EXPERIMENTS.md` run log from `outputs/eval/ppl.json` + `summary.json`.
- Write the 4–6 page report with `docs/REPORT_OUTLINE.md`. Data section: Assignment-1 `DATA_CARD.md` + `outputs/stats/`.
- Demo (in any Kaggle notebook with a GPU, or locally — slow on CPU):
```bash
pip install gradio transformers torch
git clone https://github.com/TUAHASHAIKH/LLM-project && cd LLM-project
python app/demo.py --model <HF_USER>/qwen2.5-0.5b-urdu-en-chat --share
```
`--share` prints a public link for the presentation.

## Before the final run
Have a native speaker proof-read the Urdu prompts in `data/eval/make_prompts.py`, rerun it, and push.
