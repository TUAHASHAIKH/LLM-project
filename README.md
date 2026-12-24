# Bilingual (Urdu–English) Qwen2.5-0.5B

Semester project (LLMs, NUST, 7th semester): adapt **Qwen/Qwen2.5-0.5B** into a bilingual Urdu–English instruction-following assistant with
**Continual Pre-Training (CPT)** on an Urdu corpus + English replay, followed by **Supervised Fine-Tuning (SFT)** with ChatML.

- **Start here → how to run on Kaggle: [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md)**
- What the project does + requirement checklist: [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)
- Plan & timeline: [docs/PLAN.md](docs/PLAN.md)
- Experiments (RQ1, RQ2): [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md)
- Data pipeline: [docs/DATA.md](docs/DATA.md)
- Report outline: [docs/REPORT_OUTLINE.md](docs/REPORT_OUTLINE.md)

## Repo layout

```
configs/          data.yaml, cpt.yaml, sft.yaml, eval.yaml
data/raw/urdu/    Assignment-1 corpus goes here (git-ignored)
data/eval/        judge_prompts.jsonl (60 bilingual prompts)
src/data/         import_assignment.py, clean_urdu.py, build_cpt_mix.py, build_sft.py, text_utils.py
src/train/        train_cpt.py, train_sft.py, merge_lora.py
src/eval/         perplexity.py, generate.py, judge.py, make_plots.py
src/utils/        push_to_hub.py, parallel.py (one job per GPU)
app/demo.py       Gradio bilingual chat
hub/              Hub model cards, the in-browser demo Space, export_onnx.py, publish.py
scripts/          run_all.sh (end-to-end on a GPU box), smoke_test.sh
notebooks/        kaggle_runner.ipynb (2x T4, two jobs in parallel), colab_runner.ipynb (1 GPU, Drive-backed, resumable)
```

## Models and demo

- **Try it in the browser:** https://huggingface.co/spaces/tuahashaikh/urdu-english-chat
  (runs on your device with Transformers.js; 4-bit weights, so some answers differ from the full model)
- [tuahashaikh/qwen2.5-0.5b-urdu-en-chat](https://huggingface.co/tuahashaikh/qwen2.5-0.5b-urdu-en-chat): final assistant (CPT then SFT, merged)
- [tuahashaikh/qwen2.5-0.5b-urdu-cpt](https://huggingface.co/tuahashaikh/qwen2.5-0.5b-urdu-cpt): CPT model, 70% Urdu
- [tuahashaikh/qwen2.5-0.5b-urdu-en-sft-direct](https://huggingface.co/tuahashaikh/qwen2.5-0.5b-urdu-en-sft-direct): direct-SFT control

## Quick start

```bash
pip install -r requirements.txt

# 1. Data (Assignment-1 corpus -> 200 MB sample + its val split)
python -m src.data.import_assignment --assignment-dir ../ASSIGNMENT --train-mb 200
python -m src.data.clean_urdu        --config configs/data.yaml
python -m src.data.build_cpt_mix     --config configs/data.yaml --urdu-ratio 0.7
python -m src.data.build_sft         --config configs/data.yaml

# 2. CPT (GPU)
python -m src.train.train_cpt --config configs/cpt.yaml --data data/processed/cpt_mix_u70 --out outputs/cpt-u70
python -m src.train.merge_lora --adapter outputs/cpt-u70/adapter --out outputs/cpt-u70/merged

# 3. SFT (GPU)
python -m src.train.train_sft --config configs/sft.yaml --base outputs/cpt-u70/merged --out outputs/cpt70-sft
python -m src.train.train_sft --config configs/sft.yaml --base Qwen/Qwen2.5-0.5B      --out outputs/sft-direct

# 4. Eval
python -m src.eval.perplexity --models Qwen/Qwen2.5-0.5B outputs/cpt-u70/merged --out outputs/eval/ppl.json
python -m src.eval.generate   --model outputs/cpt70-sft/merged --name cpt70-sft
python -m src.eval.judge      --config configs/eval.yaml
python -m src.eval.make_plots

# 5. Demo
python app/demo.py --model outputs/cpt70-sft/merged
```

No local GPU? Use `notebooks/kaggle_runner.ipynb` on Kaggle (2× T4) or `notebooks/colab_runner.ipynb` on Colab (A100/H100).

### Smoke test (CPU, no GPU)
Runs every stage on a tiny sample to check the code works:
```bash
bash scripts/smoke_test.sh
# slow internet? use a 5 MB random Qwen2 instead of the 1 GB model:
SMOKE_BASE=path/to/tiny-Qwen2ForCausalLM-2.5 QWEN_TOKENIZER=path/to/tiny-Qwen2ForCausalLM-2.5 bash scripts/smoke_test.sh
```
Verified passing with transformers 5.27 / torch 2.16 (CPU).

## Results

Full run on Kaggle (2× T4, ~8 h). Perplexity on 1,000 held-out Urdu docs (Assignment-1 val, 569k tokens) and 1,000 held-out English Wikipedia docs. Judge: `gemini-3.5-flash-lite`, 60 prompts (QA / summarization / translation × Urdu / English), scores 1–10.

| Model | Urdu PPL ↓ | English PPL ↓ | Judge overall ↑ | Judge (ur prompts) ↑ | Judge (en prompts) ↑ | Answer in right language ↑ |
|-------|-----------:|--------------:|----------------:|---------------------:|---------------------:|---------------------------:|
| Qwen2.5-0.5B (base) | 13.39 | 13.04 | 3.48 | 1.93 | 5.03 | 70% |
| Qwen2.5-0.5B-Instruct | 14.37 | 13.60 | 3.35 | 1.13 | **5.57** | 82% |
| Direct SFT | 9.65 | 13.92 | 4.23 | **4.33** | 4.13 | 97% |
| **CPT (70% ur) + SFT** | **6.45** | **12.71** | **4.30** | 3.83 | 4.77 | **98%** |

RQ1, Urdu share in CPT (same 15M-token budget):

| CPT mix | Urdu PPL ↓ | English PPL ↓ | Final val loss |
|---------|-----------:|--------------:|---------------:|
| base (no CPT) | 13.39 | 13.04 | – |
| 50% Urdu | 6.12 | 11.56 | 2.135 |
| 70% Urdu | 5.79 | 11.84 | 2.115 |
| 90% Urdu | 5.53 | 12.33 | 2.107 |

- **RQ1:** more Urdu → lower Urdu PPL, higher English PPL: a clear trade-off. With the English replay buffer, English PPL stays below the base model even at 90% Urdu (part of this may be the Wikipedia domain of both replay and eval data).
- **RQ2:** CPT→SFT beats direct SFT clearly on perplexity (Urdu 6.45 vs 9.65). On judge quality the two are close (4.30 vs 4.23; pairwise 17 wins / 28 ties / 15 losses): CPT→SFT is better on English prompts, direct SFT on Urdu prompts.
- Both SFT models beat base and Instruct overall; Instruct is still best on English QA / summarization. Urdu factual QA stays weak for every model (≤ 2.3 / 10), and English→Urdu translation fails for all (≤ 1.8 / 10): 0.5B parameters hold little Urdu world knowledge.
- Known issue: base Qwen's `<|im_end|>` embedding is untrained and LoRA leaves it frozen, so SFT models emit a junk token (`핮`, `FilterWhere`, …) instead of stopping. Generation is cut there (`src/utils/clean_output.py`). A proper fix is training the embeddings in SFT.

Details: `outputs/eval/summary.json`, figures in `outputs/figures/`, failure cases in `outputs/eval/failures.md`.
