# Technical Report Outline (4–6 pages)

1. **Introduction** (½ page) — Urdu as a medium-resource language, why a 0.5B model, contributions (CPT + SFT pipeline, two ablations, released weights + demo).
2. **Related work** (¼ page) — continual pre-training / catastrophic forgetting & replay, Urdu LLMs (e.g., Alif, Aya), LoRA, LLM-as-a-Judge.
3. **Data** (1 page)
   - CPT: Assignment-1 corpus sources, cleaning steps, table of stats per step, English replay source, mix table (u50/u70/u90 token counts).
   - SFT: sources, language split, filtering, ChatML format example.
   - Eval: 60-prompt set design, held-out PPL sets.
4. **Method** (¾ page) — model, LoRA config, hyperparameter table for CPT and SFT, hardware, training time.
5. **Results** (1½ pages)
   - Loss curves (train/val) for CPT runs and SFT runs.
   - Table: Urdu/English PPL for base, cpt-u50/70/90, sft models.
   - RQ1 plot + answer.
   - Table: judge scores (overall, by language, by task) for base, instruct, sft-direct, cpt70-sft; language-consistency rate.
   - RQ2 bar chart + win/tie/loss + answer.
6. **Failure analysis** (½ page) — hallucinations, code-switching, Roman-Urdu, English forgetting, translation errors; 3–4 short examples.
7. **Limitations & future work** (¼ page) — small corpus, judge bias, single seed, no tokenizer extension.
8. **Conclusion** + links (GitHub, HF Hub, demo).
