"""Summarise baselines.py output: reward distribution per policy, components, per family, throughput.

    python analyze_baselines.py results.jsonl
"""
import json
import statistics as st
import sys
from collections import defaultdict

COMP = ["diag_equipment", "diag_class", "evidence", "outcome", "energy", "safety", "economy", "no_action_bonus",
        "work_order", "dangling", "dr", "protocol", "energy_outcome"]
rows = [json.loads(x) for x in open(sys.argv[1])]
by = defaultdict(list)
fam = defaultdict(lambda: defaultdict(list))
for r in rows:
    by[r["policy"]].append(r)
    fam[r["label"]["family"]][r["policy"]].append(r["reward"]["total"])
pols = list(by)
print(f"{len(rows) // len(pols)} episodes x {len(pols)} policies")
print(f"{'policy':20s} {'mean':>6s} {'median':>6s} {'p10':>6s} {'p90':>6s}  " + " ".join(f"{c[:7]:>7s}" for c in COMP))
for p in pols:
    t = sorted(x["reward"]["total"] for x in by[p])
    q = lambda f: t[min(len(t) - 1, int(f * len(t)))]  # noqa: E731
    comp = [st.mean((x["reward"].get(c) or 0.0) for x in by[p]) for c in COMP]
    print(f"{p:20s} {st.mean(t):6.2f} {st.median(t):6.2f} {q(0.1):6.2f} {q(0.9):6.2f}  " + " ".join(f"{c:7.2f}" for c in comp))
print("\nmean total by label family:")
print(f"{'family':10s} {'n':>3s} " + " ".join(f"{p[:10]:>10s}" for p in pols))
for f, d in sorted(fam.items()):
    print(f"{f:10s} {len(d[pols[0]]):3d} " + " ".join(f"{st.mean(d[p]):10.2f}" for p in pols))
# pairwise: how often does oracle beat each policy within an episode
ep = defaultdict(dict)
for r in rows:
    ep[r["episode"]][r["policy"]] = r["reward"]["total"]
print("\nwithin-episode: fraction of episodes where oracle > policy / rule_based > policy")
for p in pols:
    a = st.mean(1.0 if e["oracle"] > e[p] else 0.0 for e in ep.values())
    b = st.mean(1.0 if e["rule_based"] > e[p] else 0.0 for e in ep.values())
    print(f"  {p:20s} oracle>: {a:.2f}   rule_based>: {b:.2f}")
tim = [r["timing"] for r in by[pols[0]]]
print("\ntiming per episode: prefix median %.0f s (max %.0f), eval median %.1f s (max %.1f), branches median %d" % (
    st.median(t["prefix_s"] for t in tim), max(t["prefix_s"] for t in tim), st.median(t["eval_s"] for t in tim),
    max(t["eval_s"] for t in tim), st.median(t["n_branches"] for t in tim)))
lat = [r for r in by["oracle"] if r["n_affected"] == 0 and r["label"]["family"] not in ("none",)]
print(f"episodes with a fault/event but no observable affected points by t_d: {len(lat)} "
      f"({sorted(set(r['label']['type'] for r in lat))})")
gap0 = [r for r in by["oracle"] if r["reward"]["oracle_gap"] < 1.0 and r["label"]["family"] not in ("none", "event")]
print(f"fault episodes with oracle comfort/IAQ gap < 1 (no outcome signal in horizon): {len(gap0)} "
      f"({sorted(set(r['label']['type'] for r in gap0))})")
