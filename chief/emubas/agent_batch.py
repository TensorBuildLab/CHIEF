"""Run many EmuBAS agent episodes in parallel (one llm_demo.py process per episode) and summarise rewards.

    # benchmark: fixed 150-episode test subset, 1 rollout per episode
    python chief/emubas/agent_batch.py run --name deepseek-v4-flash --split test --n 150 --rollouts 1 --workers 24 \
        -- --base-url http://127.0.0.1:8011/v1 --model deepseek-v4-flash
    # training trajectories: train episodes, 2 rollouts (best one kept later if it beats no-action)
    python chief/emubas/agent_batch.py run --name teacher-train --split train --n 1000 --rollouts 2 --workers 24 -- ...
    python chief/emubas/agent_batch.py summary --name deepseek-v4-flash

Everything after `--` is passed to llm_demo.py. Per-episode JSON goes to results/l5/<name>/<episode id>.json.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
POOL = HERE / "results" / "pool_v2.jsonl"
OUT = ROOT / "results" / "l5"
PY = sys.executable
COMP = ("diag_equipment", "diag_class", "evidence", "outcome", "energy", "safety", "economy", "work_order",
        "dangling", "protocol")


def select(split, n, seed=11):
    rs = [json.loads(l) for l in open(POOL)]
    rs = [r for r in rs if r["split"] == split]
    random.Random(seed).shuffle(rs)
    return rs[:n]


def run(a, extra):
    out = OUT / a.name; out.mkdir(parents=True, exist_ok=True)
    eps = select(a.split, a.n, a.seed)
    todo = [e for e in eps if not (out / f"{e['id']}.json").exists()]
    print(f"{len(todo)} episodes to run ({len(eps) - len(todo)} done)", flush=True)
    env = dict(os.environ, ENERGYPLUS_DIR=os.environ.get("ENERGYPLUS_DIR", "/srv/data1/liangzhang/opt/EnergyPlus-23.2.0"))
    stats = collections.Counter()

    def one(e):
        log = out / f"{e['id']}.log"
        cmd = [PY, "-u", str(HERE / "llm_demo.py"), "--episodes", str(POOL), "--id", e["id"], "--rollouts", str(a.rollouts),
               "--allow-wait", "--out", str(out / f"{e['id']}.json")] + extra
        with open(log, "w") as f:
            try:
                p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=env, timeout=4 * 3600)
                stats["ok" if p.returncode == 0 else "failed"] += 1
            except subprocess.TimeoutExpired:
                stats["timeout"] += 1
        if sum(stats.values()) % 10 == 0:
            print(dict(stats), flush=True)

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one, todo))
    print("final", dict(stats), flush=True)


def load(name):
    res = []
    for p in sorted((OUT / name).glob("*.json")):
        if p.name == "summary.json":
            continue
        d = json.loads(p.read_text())
        res.append(d)
    return res


def summary(a):
    res = load(a.name)
    tot, comp = [], collections.defaultdict(list)
    by_cls = collections.defaultdict(list)
    usage = collections.Counter()
    for d in res:
        r0 = d["rollouts"][0]                     # first rollout = the benchmark sample
        w = r0["reward"]
        tot.append(w["total"])
        for c in COMP:
            comp[c].append(w.get(c, 0.0))
        by_cls["fault" if d["spec"]["label"]["class"] != "no_fault" else "no_fault"].append(w["total"])
        for m in r0["messages"]:
            if m.get("role") == "usage":
                usage.update(m["content"])
    n = len(tot)
    if not n:
        print("no episodes"); return
    s = dict(n=n, mean_total=round(sum(tot) / n, 3),
             components={c: round(sum(v) / n, 3) for c, v in comp.items()},
             by_class={k: dict(n=len(v), mean=round(sum(v) / len(v), 3)) for k, v in by_cls.items()},
             diag_class_acc=round(sum(v >= 0.99 for v in comp["diag_class"]) / n, 3),
             usage=dict(usage))
    (OUT / a.name / "summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


def main():
    argv = sys.argv[1:]
    extra = []
    if "--" in argv:
        i = argv.index("--"); argv, extra = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "summary"]); ap.add_argument("--name", required=True)
    ap.add_argument("--split", default="test"); ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--seed", type=int, default=11); ap.add_argument("--rollouts", type=int, default=1)
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args(argv)
    run(a, extra) if a.cmd == "run" else summary(a)


if __name__ == "__main__":
    main()
