# What the project does, in plain words

## The goal
Qwen2.5-0.5B is a small (0.5 billion parameter) model that knows English well but Urdu poorly, and the *base*
version cannot chat at all — it only continues text. We make it a bilingual Urdu–English assistant in two steps:

```
Qwen2.5-0.5B (base) ──CPT──► knows more Urdu ──SFT──► follows instructions in Urdu & English
```

## Stage 1 — Data
**CPT data** (raw text to read):
- Your Assignment-1 Urdu corpus, sampled to 200 MB and cleaned again (`src/data/import_assignment.py`, `clean_urdu.py`):
  Unicode repair (`ftfy`), NFKC, HTML/URL removal, Arabic→Urdu letter forms (ي→ی, ك→ک, ه→ہ), invisible characters,
  repeated punctuation, lines/docs with too little Urdu script, exact + near-duplicate removal (MinHash).
- English **replay**: English Wikipedia articles mixed in so the model keeps practising English
  (otherwise it "forgets" — *catastrophic forgetting*).
- `build_cpt_mix.py` builds mixes with a fixed token budget (15M tokens) and a chosen Urdu share: **70 %** (main,
  = 30 % English replay as the spec asks), **50 %** and **90 %** (for RQ1). Token counts use Qwen's own tokenizer.

**SFT data** (question → answer pairs), `build_sft.py`, 30k examples, half Urdu half English:
`large-traversaal/urdu-instruct` (Urdu + Urdu↔English translation), Aya Urdu (human-written), Alpaca-cleaned (English).
Each example becomes a chat: *system* ("reply in the user's language") → *user* → *assistant*.

## Stage 2 — Continual pre-training (CPT), `src/train/train_cpt.py`
The model reads the mixed corpus and learns to predict the next token — the same objective it was pre-trained with,
now on lots of Urdu. Documents are packed into 1,024-token blocks.
We use **LoRA**: instead of changing all 494M weights, small add-on matrices (rank 64, on every attention/MLP layer,
~35M trainable parameters) are trained. That fits a free T4 GPU. Afterwards `merge_lora.py` folds them into the model.
Train and validation loss are logged (`log_history.json`) → loss-curve plots.

## Stage 3 — Supervised fine-tuning (SFT), `src/train/train_sft.py`
TRL's `SFTTrainer` teaches the CPT model to *answer*. Examples use the **ChatML** template
(`<|im_start|>user … <|im_end|><|im_start|>assistant …<|im_end|>`), the same as the official Qwen Instruct model.
The loss is computed **only on the assistant's reply**, so the model learns to answer, not to write questions,
and to stop with `<|im_end|>`. The system prompt + 50/50 language mix teach *language consistency*.

## Stage 4 — Evaluation
| What | How | File |
|---|---|---|
| Urdu fluency | perplexity (how "surprised" the model is; lower = better) on Assignment-1 val set | `src/eval/perplexity.py` |
| English forgetting | perplexity on held-out English Wikipedia | same |
| Answer quality | 60 hand-written prompts (QA, summarization, translation; 30 Urdu, 30 English) → each model answers → a strong LLM (Gemini/Claude) grades 1–10 on correctness, helpfulness, fluency, language | `generate.py`, `judge.py` |
| Language consistency | does the answer use the expected script? (rule-based) | `judge.py` |

Compared models: base Qwen2.5-0.5B, official Qwen2.5-0.5B-Instruct, direct SFT, CPT→SFT (ours).

## The two research questions
- **RQ1** — Train CPT with 50 / 70 / 90 % Urdu, everything else equal. Plot Urdu and English perplexity vs. Urdu share.
  Expectation: more Urdu → lower Urdu PPL, higher English PPL. The plot shows how big the trade-off is.
- **RQ2** — Run the *same* SFT on (a) the raw base model and (b) the CPT model. Compare judge scores, win/tie/loss and
  language consistency. Expectation: CPT→SFT is better in Urdu; English should stay similar.

## Requirement checklist (from `Semester Project.pdf`)
| Requirement | Where | Status |
|---|---|---|
| Clean / dedup / normalize Urdu corpus (HTML, noisy chars, malformed Unicode) | `clean_urdu.py`, `text_utils.py` | done, run on your corpus |
| 20–30 % English replay | `build_cpt_mix.py`, main mix = 30 % English | done |
| Bilingual SFT dataset (open Urdu + English instructions) | `build_sft.py` | done |
| CPT of Qwen/Qwen2.5-0.5B, next-token prediction, LoRA | `train_cpt.py` | done, runs on Kaggle |
| Monitor train/val loss curves | `log_history.json` → `make_plots.py` | done |
| SFT with ChatML, language consistency | `train_sft.py` (TRL), system prompt, 50/50 mix | done |
| Compare with base + Instruct | notebook phases C–D | done |
| PPL on held-out Urdu set before/after CPT | `perplexity.py` (base vs CPT models) | done |
| LLM-as-a-Judge, 50+ bilingual prompts (QA, summ., translation) | `data/eval/judge_prompts.jsonl` (60), `judge.py` | done; needs API key |
| RQ1: Urdu share vs Urdu/English performance | CPT-50/70/90 + RQ1 plot | done |
| RQ2: CPT→SFT vs direct SFT | `cpt70-sft` vs `sft-direct` | done |
| Code with transformers, peft, trl | all scripts | done |
| Weights on HF Hub | `push_to_hub.py`, notebook pushes automatically | after Kaggle run |
| Report 4–6 pages incl. failure analysis | `REPORT_OUTLINE.md`, `outputs/eval/failures.md` | after results |
| Gradio/Streamlit demo | `app/demo.py` | done; run after training |

Note: the PDF says "three dimensions" but lists two (perplexity, LLM judge). We add **language consistency** as the third.
