#!/usr/bin/env bash
# End-to-end pipeline on a GPU machine (Kaggle / Colab / lab server).
# Assumes the Urdu corpus is already in data/raw/urdu/.
# Each stage can also be run on its own; see README.md.
set -euo pipefail
cd "$(dirname "$0")/.."

RATIOS=${RATIOS:-"0.5 0.7 0.9"}   # RQ1 ablation; set RATIOS=0.7 for the main run only

# ---------- Stage 1: data
python data/eval/make_prompts.py
python -m src.data.clean_urdu --config configs/data.yaml
for r in $RATIOS; do
  python -m src.data.build_cpt_mix --config configs/data.yaml --urdu-ratio "$r"
done
python -m src.data.build_sft --config configs/data.yaml

# ---------- Stage 2: CPT (+ merge)
for r in $RATIOS; do
  tag="u$(python -c "print(round($r*100))")"
  python -m src.train.train_cpt --config configs/cpt.yaml --data "data/processed/cpt_mix_$tag" --out "outputs/cpt-$tag"
  python -m src.train.merge_lora --adapter "outputs/cpt-$tag/adapter" --out "outputs/cpt-$tag/merged"
done

# ---------- Stage 3: SFT (final model + RQ2 control)
python -m src.train.train_sft --config configs/sft.yaml --base outputs/cpt-u70/merged --out outputs/cpt70-sft
python -m src.train.merge_lora --adapter outputs/cpt70-sft/adapter --out outputs/cpt70-sft/merged
python -m src.train.train_sft --config configs/sft.yaml --base Qwen/Qwen2.5-0.5B --out outputs/sft-direct
python -m src.train.merge_lora --adapter outputs/sft-direct/adapter --out outputs/sft-direct/merged

# ---------- Stage 4: evaluation
PPL_MODELS="Qwen/Qwen2.5-0.5B Qwen/Qwen2.5-0.5B-Instruct outputs/sft-direct/merged outputs/cpt70-sft/merged"
for r in $RATIOS; do PPL_MODELS="$PPL_MODELS outputs/cpt-u$(python -c "print(round($r*100))")/merged"; done
python -m src.eval.perplexity --models $PPL_MODELS --out outputs/eval/ppl.json

python -m src.eval.generate --model Qwen/Qwen2.5-0.5B          --name base --plain
python -m src.eval.generate --model Qwen/Qwen2.5-0.5B-Instruct --name instruct
python -m src.eval.generate --model outputs/sft-direct/merged  --name sft-direct
python -m src.eval.generate --model outputs/cpt70-sft/merged   --name cpt70-sft

# The judge needs JUDGE_API_KEY; it can also be run later on a laptop from outputs/eval/generations
if [[ -n "${JUDGE_API_KEY:-}" || -n "${ANTHROPIC_API_KEY:-}" ]]; then
  python -m src.eval.judge --config configs/eval.yaml
fi
python -m src.eval.make_plots
echo "done"
