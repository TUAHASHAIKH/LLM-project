"""Run shell jobs side by side, one per GPU (Kaggle gives 2x T4).

Each job is pinned to one GPU with CUDA_VISIBLE_DEVICES (one model per GPU is faster and
uses far less memory than splitting a run across both). Output goes to outputs/logs/<name>.log.

    from src.utils.parallel import run_parallel
    run_parallel({
        "cpt-u70": (0, "python -m src.train.train_cpt ... && python -m src.train.merge_lora ..."),
        "cpt-u50": (1, "python -m src.train.train_cpt ... && python -m src.train.merge_lora ..."),
    })
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path


def _tail(path: Path, n: int = 3) -> str:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").replace("\r", "\n").splitlines()
    except FileNotFoundError:
        return ""
    lines = [l for l in lines if l.strip()]
    return "\n      ".join(lines[-n:])


def run_parallel(jobs: dict[str, tuple[int, str]], log_dir: str = "outputs/logs", poll: int = 120) -> None:
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    procs = {}
    for name, (gpu, cmd) in jobs.items():
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), PYTHONUNBUFFERED="1")
        log = Path(log_dir) / f"{name}.log"
        f = open(log, "w", encoding="utf-8")
        procs[name] = (subprocess.Popen(cmd, shell=True, env=env, stdout=f, stderr=subprocess.STDOUT), log, f, time.time())
        print(f"[start] {name} on GPU {gpu}  (log: {log})")

    failed = []
    while procs:
        time.sleep(poll)
        for name in list(procs):
            p, log, f, t0 = procs[name]
            mins = (time.time() - t0) / 60
            if p.poll() is None:
                print(f"[{mins:5.0f} min] {name}: {_tail(log, 1)[-160:]}")
                continue
            f.close()
            status = "done" if p.returncode == 0 else f"FAILED (exit {p.returncode})"
            print(f"[{mins:5.0f} min] {name}: {status}")
            if p.returncode != 0:
                print("      " + _tail(log, 25))
                failed.append(name)
            del procs[name]
    if failed:
        raise RuntimeError(f"jobs failed: {failed} - see outputs/logs/")
