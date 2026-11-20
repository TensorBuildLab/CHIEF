"""How informative is the outcome (no-action vs oracle-repair gap) per fault type and horizon?

    python gap_analysis.py probe  --episodes eps.jsonl --per-type 5 --cache gap.jsonl [--seed 0]
    python gap_analysis.py report --episodes eps.jsonl --cache gap.jsonl
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tasks  # noqa: E402

HS = ["2", "4", "8", "12", "24"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["probe", "report"])
    ap.add_argument("--episodes", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--per-type", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--parallel", type=int, default=14)
    a = ap.parse_args()
    specs = [json.loads(x) for x in Path(a.episodes).read_text().splitlines() if x.strip()]
    if a.cmd == "probe":
        by = defaultdict(list)
        for s in specs:
            if s["label"]["family"] not in ("event", "none"):
                by[s["label"]["type"]].append(s)
        rnd = random.Random(a.seed)
        chosen = [s for t in sorted(by) for s in rnd.sample(by[t], min(a.per_type, len(by[t])))]
        print(f"probing {len(chosen)} fault specs", flush=True)
        tasks.run_probes(chosen, a.cache, a.parallel, 1, extra_h=[float(h) for h in HS], log=lambda m: print(m, flush=True))
        return
    c = tasks.load_cache(a.cache)
    sp = {s["id"]: s for s in specs}
    rows = [(sp[i], r) for i, r in c.items() if i in sp and "gap" in r]
    by = defaultdict(list)
    for s, r in rows:
        by[s["label"]["type"]].append((s, r))
    tot = defaultdict(int)
    print(f"{'type':32s} n  obs  " + " ".join(f"inf@{h:>2s}h" for h in HS) + "  spec_h  inf@spec  mean_dgap@spec")
    for t in sorted(by):
        L = by[t]
        inf = {h: sum(r["gap_by_h"][h + ".0" if h + ".0" in r["gap_by_h"] else h]["informative"] for _, r in L) for h in HS}
        ins = sum(r["gap"]["informative"] for _, r in L)
        obs = sum(1 for _, r in L if r["n_affected"] > 0)
        for h in HS:
            tot[h] += inf[h]
        tot["spec"] += ins
        tot["n"] += len(L)
        print(f"{t:32s} {len(L):2d} {obs:3d}  " + " ".join(f"{inf[h]:7d}" for h in HS) +
              f"  {L[0][0]['horizon_h']:6.0f}  {ins:8d}  {sum(r['gap']['disc_gap'] for _, r in L) / len(L):10.2f}")
    print(f"TOTAL n={tot['n']}: informative share at spec horizon {tot['spec'] / tot['n']:.2f}; by horizon " +
          ", ".join(f"{h}h {tot[h] / tot['n']:.2f}" for h in HS))


if __name__ == "__main__":
    main()
