# Experiments

All runs use seed 42 and the hyperparameters in `configs/`. Only the variable under test changes.

## Model zoo

| ID | Description | How |
|----|-------------|-----|
| `base` | Qwen/Qwen2.5-0.5B, untouched | HF Hub |
| `instruct` | Qwen/Qwen2.5-0.5B-Instruct, official | HF Hub |
| `cpt-u50` / `cpt-u70` / `cpt-u90` | base + CPT on mix with 50/70/90 % Urdu tokens | `train_cpt.py` |
| `sft-direct` | base + SFT | `train_sft.py --base Qwen/Qwen2.5-0.5B` |
| `cpt70-sft` | **final model**: cpt-u70 (merged) + SFT | `train_sft.py --base outputs/cpt-u70/merged` |
| `cpt50-sft`, `cpt90-sft` | optional, if time allows | same |

## RQ1 — Does more Urdu help Urdu and hurt English?

- **Variable**: Urdu share of CPT tokens ∈ {0.5, 0.7, 0.9} (optionally 1.0).
- **Controlled**: same total token budget (`total_tokens` in `configs/data.yaml`), same LR, steps, LoRA config, seq len, seed.
- **Metrics**:
  - Urdu PPL on `data/processed/urdu_val.jsonl` (↓ better fluency)
  - English PPL on `data/processed/english_val.jsonl` (↑ means forgetting)
  - Optional: judge scores of `cptXX-sft` split by language
- **Expected plot**: x = Urdu share, two y-lines (Urdu PPL, English PPL), base model as horizontal dashed lines.
- **Answer format**: "Going from 50→90 % Urdu lowered Urdu PPL by X % while English PPL rose by Y %. We chose 70 % because …"

## RQ2 — CPT→SFT vs direct SFT

- **Variable**: starting checkpoint for SFT (base vs cpt-u70 merged).
- **Controlled**: identical SFT data, hparams, steps, seed.
- **Metrics** (on the 60 judge prompts):
  - Judge score 1–10 overall + per criterion, split by language and task
  - Language consistency (% answers in the prompt's language; translation prompts excluded or judged by target language)
  - Urdu PPL of the SFT models (sanity check)
- **Answer format**: table + bar chart; paired comparison (win/tie/loss per prompt).

## Baseline comparison (required)

Generate on all 60 prompts with: `base`, `instruct`, `sft-direct`, `cpt70-sft`.
`base` has no chat template → we prompt it with a plain "Question: … Answer:" format (see `generate.py`).

## Run log

Fill in after each run.

| Run | Date | GPU | Tokens/steps | Train loss | Val loss | Urdu PPL | Eng PPL | Notes |
|-----|------|-----|--------------|-----------:|---------:|---------:|--------:|-------|
| base | | | – | – | – | | | |
| cpt-u50 | | | | | | | | |
| cpt-u70 | | | | | | | | |
| cpt-u90 | | | | | | | | |
| sft-direct | | | | | | | | |
| cpt70-sft | | | | | | | | |
