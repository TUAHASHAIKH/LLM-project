# Working Plan: Bilingual (Urdu–English) Qwen2.5-0.5B

> Source: `Semester Project.pdf`. This file is the master plan. Tick boxes as you go.

## 1. What we must deliver

| # | Deliverable | Where it lives |
|---|-------------|----------------|
| 1 | Reproducible code (preprocess → CPT → SFT → eval) | `src/`, `scripts/`, `notebooks/` |
| 2 | LoRA adapters / merged weights on Hugging Face Hub | `src/utils/push_to_hub.py` |
| 3 | Technical report, 4–6 pages | `docs/REPORT_OUTLINE.md` → final PDF |
| 4 | Live demo (Gradio) | `app/demo.py` |

Required experiments (see `docs/EXPERIMENTS.md`):
- **RQ1**: More Urdu in the CPT mix → better Urdu, worse English?
- **RQ2**: CPT → SFT vs. direct SFT on the base model.

Required evaluation:
- Urdu perplexity on held-out set, before and after CPT.
- LLM-as-a-Judge on 50+ bilingual prompts (QA, summarization, translation).
- Compare against `Qwen/Qwen2.5-0.5B` (base) and `Qwen/Qwen2.5-0.5B-Instruct`.

## 2. Compute reality

Our laptops have **no NVIDIA GPU** (16 GB RAM, CPU only). So:
- Data prep, prompt curation, judging, report writing → local machine.
- All training + generation → **Kaggle (2×T4, 30 h/week free)** or **Google Colab (T4)**.
  Use `notebooks/kaggle_colab_runner.ipynb`, which clones this repo and calls the scripts.
- T4 has **no bf16** → we train in fp16 with LoRA (full FT of 0.5B in fp16 is unstable).
- Each team member can use their own Kaggle account in parallel for ablation runs.

## 3. Pipeline overview

```
Assignment-1 Urdu raw text ──► clean_urdu.py ──► urdu_clean.jsonl ─┐
English Wikipedia/FineWeb  ──► (inside build_cpt_mix.py) ──────────┼─► build_cpt_mix.py ──► cpt_mix_u{50,70,90}/  (train/val)
                                                                    └─► held-out: urdu_val.jsonl, english_val.jsonl

urdu-instruct + Aya(Urdu) + Alpaca-cleaned ──► build_sft.py ──► sft_mix/ (ChatML messages)

Qwen2.5-0.5B ──► train_cpt.py (LoRA, next-token) ──► cpt adapter ──► merge ──► cpt_merged
cpt_merged   ──► train_sft.py (LoRA, ChatML, loss on assistant only) ──► final model
Qwen2.5-0.5B ──► train_sft.py (same data/hparams) ──► direct-SFT model (RQ2 control)

eval: perplexity.py · generate.py (60 prompts) · judge.py · lang_consistency (inside judge) · make_plots.py
```

## 4. Phases and timeline (≈ 4 weeks)

### Phase 0 — Setup (Day 1–2)
- [x] Repo skeleton, plan docs, scripts
- [ ] Everyone: Hugging Face account + write token, Kaggle account with phone verification (needed for GPU)
- [ ] Put the Assignment 1 Urdu corpus in `data/raw/urdu/` (`.txt`, `.jsonl` or `.csv`) — **it is NOT committed**, upload to a private HF dataset or Kaggle dataset so the GPU notebooks can read it

### Phase 1 — Data (Day 2–6)
- [ ] Run `clean_urdu.py`; record stats (docs before/after, dedup rate, tokens) → `outputs/stats/`
- [ ] Inspect 50 random cleaned docs manually; tune filters in `configs/data.yaml`
- [ ] Run `build_cpt_mix.py` for Urdu ratios 0.5 / 0.7 / 0.9 at a fixed token budget
- [ ] Run `build_sft.py`; inspect 30 Urdu + 30 English samples
- [ ] Review / extend `data/eval/judge_prompts.jsonl` (60 prompts ready; native speaker should proof-read Urdu)

### Phase 2 — CPT (Day 6–12)
- [ ] Baseline PPL of base model on Urdu + English val sets (before CPT)
- [ ] Main CPT run: 70% Urdu / 30% English (the spec's 20–30% replay)
- [ ] Ablation runs: 50% and 90% Urdu (same token budget, same hparams) — RQ1
- [ ] Save loss curves (train/val) for each run; PPL after CPT on both languages

### Phase 3 — SFT (Day 12–17)
- [ ] SFT on merged CPT-70 checkpoint → **final model**
- [ ] SFT on raw base model, identical config → **direct-SFT control** (RQ2)
- [ ] Quick qualitative check in the demo

### Phase 4 — Evaluation (Day 17–21)
- [ ] `generate.py` for: base, instruct, direct-SFT, CPT+SFT (and optionally SFT on CPT-50/90)
- [ ] `judge.py` scores + language-consistency rate
- [ ] `make_plots.py` → figures for the report
- [ ] Failure-case analysis: collect ~10 bad outputs (hallucination, code-switching, forgetting)

### Phase 5 — Delivery (Day 21–28)
- [ ] Push adapters + merged model to HF Hub (`push_to_hub.py`)
- [ ] Gradio demo (local or HF Space)
- [ ] Report (4–6 pages) using `docs/REPORT_OUTLINE.md`
- [ ] README results table filled in

## 5. Suggested team split

| Member | Owns |
|--------|------|
| A | Data: cleaning, CPT mixes, dataset statistics, report §Data |
| B | Training: CPT runs + ablations, SFT runs, loss curves, HF Hub upload |
| C | Evaluation: PPL, prompt set, generation, judge, plots, demo, report §Results |

Everyone reviews failure cases and the final report.

## 6. Key decisions (and why)

| Decision | Choice | Reason |
|----------|--------|--------|
| Fine-tuning method | LoRA r=64 on all linear layers | T4 memory/time; spec allows LoRA |
| Precision | fp16 + LoRA | T4 has no bf16 |
| Sequence length | 1024 (CPT, packed), 1024 (SFT) | Urdu tokenizes to ~2–3× more tokens than English in Qwen's BPE |
| English replay | Wikipedia EN (20231101.en), FineWeb-Edu as alternative | Clean, easy to stream |
| Main mix | 70% Urdu / 30% English | Inside spec's 20–30% replay band |
| Chat template | Qwen's built-in ChatML (`<|im_start|>`) | Matches the Instruct baseline, standard |
| SFT loss | Only on assistant tokens | Standard; avoids learning to generate prompts |
| Judge | API LLM (configurable: Gemini/OpenAI-compatible or Anthropic) | Spec requires LLM-as-a-Judge |

## 7. Risks

| Risk | Mitigation |
|------|------------|
| Kaggle session time-out (12 h) | `save_steps`, `--resume`; token budget sized to ~2–3 h per run |
| Urdu corpus too small | Top up from `wikimedia/wikipedia 20231101.ur` (flag in `configs/data.yaml`) and state it in the report |
| fp16 loss spikes / NaN | lower LR, grad-clip 1.0, keep LoRA |
| Judge bias toward long answers | rubric with explicit criteria, temperature 0, same prompt for all models |
| Test leakage | eval prompts are hand-written; held-out val split done before mixing |
