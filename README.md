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
scripts/          run_all.sh (end-to-end on a GPU box), smoke_test.sh
notebooks/        kaggle_runner.ipynb (2x T4, two jobs in parallel), colab_runner.ipynb (1 GPU, Drive-backed, resumable)
```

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

_To be filled in after experiments._

| Model | Urdu PPL ↓ | English PPL ↓ | Judge (ur) ↑ | Judge (en) ↑ | Lang. consistency ↑ |
|-------|-----------:|--------------:|-------------:|-------------:|--------------------:|
| Qwen2.5-0.5B (base) | | | | | |
| Qwen2.5-0.5B-Instruct | | | | | |
| Direct SFT | | | | | |
| CPT (70% ur) + SFT | | | | | |
