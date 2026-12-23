# Data

## CPT corpus

### Urdu (Assignment 1)
`src/data/import_assignment.py` reads Assignment-1 `data/train.txt` / `val.txt` (docs separated by `<|endoftext|>`),
keeps a uniform random 200 MB sample of train (76,310 docs) and uses val.txt as the held-out Urdu set.
After `clean_urdu.py`: 66,368 docs, 110M characters ≈ 72M Qwen tokens (1.52 chars/token).

Put raw files in `data/raw/urdu/`. Supported: `.txt` (one doc per file, or one per blank-line-separated block with `--split-paragraphs`), `.jsonl` (field `text`), `.csv` (column `text`).
Raw data is **git-ignored**. For GPU notebooks, upload it as a private Kaggle dataset or private HF dataset.

`src/data/clean_urdu.py` does, in order:
1. Unicode NFKC normalization + fix mojibake via `ftfy`
2. Strip HTML tags/entities, URLs, emails
3. Map Arabic look-alike letters to Urdu forms (ي→ی, ك→ک, ه→ہ where appropriate, Arabic digits→Urdu digits optional)
4. Remove zero-width / control chars, collapse whitespace, remove repeated punctuation
5. Line-level filters: drop lines with < `min_line_chars` or low Urdu-script ratio (boilerplate, menus)
6. Doc-level filters: min chars, min Urdu-script ratio
7. Exact dedup (hash of normalized text) + near-dedup (MinHash, Jaccard ≥ 0.8 on 5-gram shingles)
8. Writes `data/processed/urdu_clean.jsonl` + stats JSON

If the corpus is small, `configs/data.yaml: urdu_topup_wikipedia: true` adds `wikimedia/wikipedia 20231101.ur`. Report this honestly.

### English replay
Streamed from `wikimedia/wikipedia 20231101.en` (default) or `HuggingFaceFW/fineweb-edu` (`sample-10BT`). Only as many docs as needed to hit the target token share.

### Mixing
`src/data/build_cpt_mix.py --urdu-ratio 0.7` holds out a fixed Urdu val set (`urdu_val.jsonl`) and English val set (`english_val.jsonl`) **first**, then samples training docs until `total_tokens × ratio` Urdu tokens and `total_tokens × (1-ratio)` English tokens are reached (counted with the Qwen tokenizer). Same val sets for every ratio, so PPLs are comparable.

## SFT dataset

`src/data/build_sft.py` → `data/processed/sft_mix/` (HF `datasets` on disk, `messages` column in ChatML roles).

| Source | Lang | Use |
|--------|------|-----|
| `large-traversaal/urdu-instruct` (51k, CC-BY-SA-4.0) | Urdu (+ ur↔en translation) | main Urdu instructions |
| `CohereLabs/aya_dataset` filtered `language == "Urdu"` | Urdu | human-written Urdu |
| `yahma/alpaca-cleaned` | English | English instructions |

Defaults: ~50 % Urdu / 50 % English, capped at `sft.max_examples` (default 30k) for T4 time. Filters: drop empty/very long responses, drop exact duplicate instructions, drop any example whose instruction appears in our judge prompts (leakage check).

## Evaluation data
- `data/eval/judge_prompts.jsonl`: 60 hand-written prompts — 20 QA, 20 summarization, 20 translation; 30 Urdu-prompted, 30 English-prompted. Fields: `id, task, lang, prompt, reference (optional), expected_lang`.
- Held-out PPL sets: `data/processed/urdu_val.jsonl`, `data/processed/english_val.jsonl`.

## Statistics to report
Docs/tokens before and after each cleaning step, dedup rate, avg doc length, Urdu/English token split per mix, SFT counts by source and language, avg prompt/response tokens. All printed to `outputs/stats/*.json` by the scripts.
