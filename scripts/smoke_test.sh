#!/usr/bin/env bash
# Tiny CPU-friendly run of every stage to check the code works (a few minutes, no GPU needed).
# Uses Urdu Wikipedia as a stand-in corpus if data/raw/urdu is empty.
set -euo pipefail
cd "$(dirname "$0")/.."
export SMOKE=outputs/smoke
# Base model for the training stages. On a slow connection point this at a tiny local
# Qwen2 (e.g. trl-internal-testing/tiny-Qwen2ForCausalLM-2.5) and set QWEN_TOKENIZER too.
SMOKE_BASE=${SMOKE_BASE:-Qwen/Qwen2.5-0.5B}
mkdir -p "$SMOKE"

python data/eval/make_prompts.py

cat > "$SMOKE/data.yaml" <<YAML
$(python - <<'PY'
import yaml
c = yaml.safe_load(open("configs/data.yaml", encoding="utf-8"))
c["paths"] = {"raw_urdu_dir": "outputs/smoke/raw", "processed_dir": "outputs/smoke/processed", "stats_dir": "outputs/smoke/stats"}
c["cpt_mix"].update(total_tokens=60000, urdu_val_docs=10, english_val_docs=10)
c["sft"].update(max_examples=200, val_size=20)
for s in c["sft"]["sources"].values(): s["max"] = 200
print(yaml.safe_dump(c, allow_unicode=True))
PY
)
YAML

mkdir -p "$SMOKE/raw"
if [ -f "$SMOKE/raw/sample.jsonl" ]; then
  echo "reusing $SMOKE/raw/sample.jsonl"
elif [ -z "$(ls -A data/raw/urdu | grep -v .gitkeep || true)" ]; then
  python - <<'PY'
from datasets import load_dataset
import json
ds = load_dataset("wikimedia/wikipedia", "20231101.ur", split="train", streaming=True)
with open("outputs/smoke/raw/sample.jsonl", "w", encoding="utf-8") as f:
    for i, r in enumerate(ds):
        if i >= 300: break
        f.write(json.dumps({"text": "<p>" + r["text"] + "</p>"}, ensure_ascii=False) + "\n")
PY
else
  cp -r data/raw/urdu/. "$SMOKE/raw/"
fi

python -m src.data.clean_urdu    --config "$SMOKE/data.yaml"
python -m src.data.build_cpt_mix --config "$SMOKE/data.yaml" --urdu-ratio 0.7
python -m src.data.build_sft     --config "$SMOKE/data.yaml"

python -m src.train.train_cpt --config configs/cpt.yaml --data "$SMOKE/processed/cpt_mix_u70" --out "$SMOKE/cpt" --base "$SMOKE_BASE" \
  --max-steps 2 --max-train-docs 40 --seq-len 128 --batch-size 2 --grad-accum 1
python -m src.train.merge_lora --adapter "$SMOKE/cpt/adapter" --out "$SMOKE/cpt/merged"
python -m src.train.train_sft --config configs/sft.yaml --data "$SMOKE/processed/sft_mix" --base "$SMOKE/cpt/merged" \
  --out "$SMOKE/sft" --max-steps 2 --max-train-examples 16 --batch-size 2 --grad-accum 1
python -m src.train.merge_lora --adapter "$SMOKE/sft/adapter" --out "$SMOKE/sft/merged"

python -m src.eval.perplexity --models "$SMOKE/cpt/merged" --urdu-val "$SMOKE/processed/urdu_val.jsonl" \
  --english-val "$SMOKE/processed/english_val.jsonl" --max-docs 5 --seq-len 256 --batch-size 2 --out "$SMOKE/ppl.json"
python -m src.eval.generate --model "$SMOKE/sft/merged" --name smoke --limit 2
python -m src.eval.make_plots --outputs "$SMOKE"
echo "SMOKE TEST PASSED"
