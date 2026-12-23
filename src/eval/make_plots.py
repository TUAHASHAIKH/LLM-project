"""Make report figures from saved logs and eval results.

Reads:
    outputs/<run>/log_history.json      (loss curves)
    outputs/eval/ppl.json               (RQ1)
    outputs/eval/summary.json           (judge results / RQ2)
Writes PNGs to outputs/figures/.

Usage:
    python -m src.eval.make_plots
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RQ1_RUNS = {0.5: "outputs/cpt-u50/merged", 0.7: "outputs/cpt-u70/merged", 0.9: "outputs/cpt-u90/merged"}
BASE = "Qwen/Qwen2.5-0.5B"


def loss_curves(outputs: Path, figs: Path):
    for lh in sorted(outputs.glob("*/log_history.json")):
        hist = json.loads(lh.read_text(encoding="utf-8"))
        tr = [(h["step"], h["loss"]) for h in hist if "loss" in h]
        ev = [(h["step"], h["eval_loss"]) for h in hist if "eval_loss" in h]
        if not tr:
            continue
        plt.figure(figsize=(5, 3.2))
        plt.plot(*zip(*tr), label="train", lw=1)
        if ev:
            plt.plot(*zip(*ev), "o-", label="validation", ms=3)
        plt.xlabel("step")
        plt.ylabel("loss")
        plt.title(lh.parent.name)
        plt.legend()
        plt.grid(alpha=0.3)
        plt.tight_layout()
        plt.savefig(figs / f"loss_{lh.parent.name}.png", dpi=200)
        plt.close()
        print(f"loss_{lh.parent.name}.png")


def rq1(ppl_path: Path, figs: Path):
    if not ppl_path.exists():
        return
    ppl = json.loads(ppl_path.read_text(encoding="utf-8"))
    pts = [(r, ppl[m]) for r, m in RQ1_RUNS.items() if m in ppl]
    if not pts:
        return
    xs = [p[0] * 100 for p in pts]
    fig, axes = plt.subplots(1, 2, figsize=(7, 3.2))
    for ax, lang, name, c, mk in [(axes[0], "urdu", "Urdu", "tab:green", "o-"), (axes[1], "english", "English", "tab:blue", "s-")]:
        ys = [p[1][lang]["ppl"] for p in pts]
        ax.plot(xs, ys, mk, c=c, label="after CPT")
        for x, y in zip(xs, ys):
            ax.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=8)
        if BASE in ppl:
            ax.axhline(ppl[BASE][lang]["ppl"], c="gray", ls="--", lw=1, label=f"base ({ppl[BASE][lang]['ppl']:.2f})")
        ax.set_xticks(xs)
        ax.set_xlabel("Urdu share of CPT tokens (%)")
        ax.set_ylabel(f"{name} PPL")
        ax.set_title(f"{name} perplexity")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    fig.suptitle("RQ1: effect of the Urdu share in CPT (lower is better)")
    fig.tight_layout()
    fig.savefig(figs / "rq1_ppl_vs_ratio.png", dpi=200)
    plt.close(fig)
    print("rq1_ppl_vs_ratio.png")


def judge_bars(summary_path: Path, figs: Path):
    if not summary_path.exists():
        return
    s = json.loads(summary_path.read_text(encoding="utf-8"))["models"]
    models = list(s)
    groups = ["lang=ur/overall", "lang=en/overall", "task=qa/overall", "task=summarization/overall", "task=translation/overall"]
    labels = ["Urdu", "English", "QA", "Summ.", "Transl."]
    w = 0.8 / max(1, len(models))
    plt.figure(figsize=(7, 3.6))
    for i, m in enumerate(models):
        vals = [s[m].get(g, 0) for g in groups]
        plt.bar([x + i * w for x in range(len(groups))], vals, w, label=m)
    plt.xticks([x + w * (len(models) - 1) / 2 for x in range(len(groups))], labels)
    plt.ylabel("judge score (1-10)")
    plt.ylim(0, 10)
    plt.legend(fontsize=8)
    plt.title("LLM-as-a-Judge scores")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(figs / "judge_scores.png", dpi=200)
    plt.close()
    print("judge_scores.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outputs", default="outputs")
    args = ap.parse_args()
    outputs = Path(args.outputs)
    figs = outputs / "figures"
    figs.mkdir(parents=True, exist_ok=True)
    loss_curves(outputs, figs)
    rq1(outputs / "eval" / "ppl.json", figs)
    judge_bars(outputs / "eval" / "summary.json", figs)


if __name__ == "__main__":
    main()
