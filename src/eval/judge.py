"""LLM-as-a-Judge scoring + rule-based language consistency.

For every model in configs/eval.yaml -> models, reads outputs/eval/generations/<model>.jsonl,
asks the judge LLM to score each answer (1-10 per criterion, JSON output), and writes
outputs/eval/scores/<model>.jsonl (resumable) and outputs/eval/summary.json.

Judge backends:
    openai     any OpenAI-compatible endpoint (Gemini, Groq, OpenAI, OpenRouter, ...)
    anthropic  Claude models

Usage:
    set JUDGE_API_KEY=...            (PowerShell: $env:JUDGE_API_KEY="...")
    python -m src.eval.judge --config configs/eval.yaml
    python -m src.eval.judge --summary-only     # recompute summary from cached scores
"""
from __future__ import annotations

import argparse
import json
import os
import time
from collections import defaultdict
from pathlib import Path

import regex as re

from src.data.text_utils import detect_lang, load_yaml, read_jsonl, write_json

CRITERIA = ["correctness", "helpfulness", "fluency", "language"]

RUBRIC = """You are a strict, fair evaluator of a small bilingual (Urdu-English) assistant.

Task type: {task}
Language of the user prompt: {lang_name}
Expected language of the answer: {expected_name}

[USER PROMPT]
{prompt}

[REFERENCE ANSWER (may be empty; use as guidance, not as the only valid answer)]
{reference}

[ASSISTANT ANSWER]
{response}

Score the ASSISTANT ANSWER from 1 (very bad) to 10 (excellent) on:
- correctness: factually right; for translation, meaning preserved; for summarization, faithful with no invented facts.
- helpfulness: actually answers/does the task, complete, appropriately concise.
- fluency: grammatical, natural text in the language used; no garbage, repetition or broken script.
- language: written in the expected language ({expected_name}); penalize unwanted code-switching or Roman Urdu.
Then give an overall score 1-10 (not necessarily the mean).
Do not reward length for its own sake. An empty or off-topic answer gets 1 everywhere.

Reply with ONLY a JSON object:
{{"correctness": int, "helpfulness": int, "fluency": int, "language": int, "overall": int, "rationale": "<one sentence>"}}"""

LANG_NAME = {"ur": "Urdu", "en": "English"}


class Judge:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        key = os.environ.get(cfg["api_key_env"])
        if not key:
            raise SystemExit(f"Set the {cfg['api_key_env']} environment variable for the judge API key.")
        if cfg["backend"] == "openai":
            from openai import OpenAI

            self.client = OpenAI(api_key=key, base_url=cfg.get("base_url"))
        elif cfg["backend"] == "anthropic":
            import anthropic

            self.client = anthropic.Anthropic(api_key=key)
        else:
            raise ValueError(cfg["backend"])

    def ask(self, prompt: str) -> str:
        c = self.cfg
        for attempt in range(6):
            try:
                if c["backend"] == "openai":
                    r = self.client.chat.completions.create(
                        model=c["model"],
                        messages=[{"role": "user", "content": prompt}],
                        temperature=c["temperature"],
                    )
                    return r.choices[0].message.content
                r = self.client.messages.create(
                    model=c["model"],
                    max_tokens=400,
                    temperature=c["temperature"],
                    messages=[{"role": "user", "content": prompt}],
                )
                return "".join(b.text for b in r.content if b.type == "text")
            except Exception as e:  # rate limits etc.
                wait = 2**attempt * 5
                print(f"[judge] {type(e).__name__}: {e} -> retry in {wait}s")
                time.sleep(wait)
        raise RuntimeError("judge failed repeatedly")


def parse_scores(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
        return {k: float(d[k]) for k in CRITERIA + ["overall"]} | {"rationale": d.get("rationale", "")}
    except Exception:
        return None


def lang_ok(row: dict) -> bool:
    if not row["response"].strip():
        return False
    return detect_lang(row["response"]) == row["expected_lang"]


def score_model(judge: Judge, gen_path: Path, out_path: Path) -> None:
    done = {r["id"] for r in read_jsonl(out_path)} if out_path.exists() else set()
    rows = [r for r in read_jsonl(gen_path) if r["id"] not in done]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "a", encoding="utf-8") as f:
        for r in rows:
            prompt = RUBRIC.format(
                task=r["task"],
                lang_name=LANG_NAME[r["lang"]],
                expected_name=LANG_NAME[r["expected_lang"]],
                prompt=r["prompt"],
                reference=r.get("reference", ""),
                response=r["response"] or "(empty)",
            )
            raw = judge.ask(prompt)
            scores = parse_scores(raw)
            if scores is None:
                raw = judge.ask(prompt + "\n\nReturn valid JSON only.")
                scores = parse_scores(raw)
            r_out = {**r, "scores": scores, "lang_ok": lang_ok(r)}
            f.write(json.dumps(r_out, ensure_ascii=False) + "\n")
            f.flush()
            print(f"  {r['id']}: {scores and scores['overall']}")


def summarize(models: list[str], scores_dir: Path) -> dict:
    summary = {}
    per_prompt = {}
    for m in models:
        p = scores_dir / f"{m}.jsonl"
        if not p.exists():
            continue
        rows = [r for r in read_jsonl(p) if r.get("scores")]
        agg = defaultdict(list)
        for r in rows:
            for k in CRITERIA + ["overall"]:
                agg[f"all/{k}"].append(r["scores"][k])
            agg[f"lang={r['lang']}/overall"].append(r["scores"]["overall"])
            agg[f"task={r['task']}/overall"].append(r["scores"]["overall"])
            agg[f"lang={r['lang']},task={r['task']}/overall"].append(r["scores"]["overall"])
            if r["task"] != "translation":
                agg["lang_consistency"].append(1.0 if r["lang_ok"] else 0.0)
            agg["target_lang_ok"].append(1.0 if r["lang_ok"] else 0.0)
        summary[m] = {k: round(sum(v) / len(v), 3) for k, v in sorted(agg.items())} | {"n": len(rows)}
        per_prompt[m] = {r["id"]: r["scores"]["overall"] for r in rows}

    # pairwise win/tie/loss (RQ2 and vs. instruct)
    pairs = [("cpt70-sft", "sft-direct"), ("cpt70-sft", "instruct"), ("sft-direct", "instruct")]
    pw = {}
    for a, b in pairs:
        if a in per_prompt and b in per_prompt:
            common = per_prompt[a].keys() & per_prompt[b].keys()
            w = sum(per_prompt[a][i] > per_prompt[b][i] for i in common)
            l = sum(per_prompt[a][i] < per_prompt[b][i] for i in common)
            pw[f"{a} vs {b}"] = {"win": w, "tie": len(common) - w - l, "loss": l}
    return {"models": summary, "pairwise": pw}


def export_failures(models: list[str], scores_dir: Path, max_overall: float = 4) -> None:
    """Low-scoring or wrong-language answers -> outputs/eval/failures.md (for the report's failure analysis)."""
    lines = ["# Failure cases (overall <= %g or wrong language)\n" % max_overall]
    for m in models:
        p = scores_dir / f"{m}.jsonl"
        if not p.exists():
            continue
        bad = [r for r in read_jsonl(p) if r.get("scores") and (r["scores"]["overall"] <= max_overall or not r["lang_ok"])]
        lines.append(f"\n## {m} ({len(bad)} cases)\n")
        for r in bad:
            lines.append(
                f"### {r['id']} — overall {r['scores']['overall']:g}, lang_ok={r['lang_ok']}\n"
                f"**Prompt:** {r['prompt']}\n\n**Answer:** {r['response'][:800]}\n\n"
                f"**Judge:** {r['scores'].get('rationale', '')}\n"
            )
    out = scores_dir.parent / "failures.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"saved {out}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/eval.yaml")
    ap.add_argument("--models", nargs="*", default=None)
    ap.add_argument("--summary-only", action="store_true")
    args = ap.parse_args()

    cfg = load_yaml(args.config)
    models = args.models or cfg["models"]
    gen_dir, scores_dir = Path(cfg["generations_dir"]), Path(cfg["scores_dir"])

    if not args.summary_only:
        judge = Judge(cfg["judge"])
        for m in models:
            gp = gen_dir / f"{m}.jsonl"
            if not gp.exists():
                print(f"[skip] no generations for {m} ({gp})")
                continue
            print(f"== judging {m}")
            score_model(judge, gp, scores_dir / f"{m}.jsonl")

    summary = summarize(models, scores_dir)
    write_json(scores_dir.parent / "summary.json", summary)
    export_failures(models, scores_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
