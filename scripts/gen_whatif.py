"""Counterfactual test set: for each held-out-climate data center, the same year under K constant control settings.
   python scripts/gen_whatif.py --n_designs 60 --out data/dcgym_v0/whatif"""
import argparse, copy, json, os, sys, itertools
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ACTIONS = [  # (CHW supply, CRAH supply air, CW approach to wet-bulb; None = design WB reset)
    ("design", None), ("warm_chw", (2.0, 0.0, None)), ("warm_air", (0.0, 3.0, None)), ("warm_both", (2.5, 3.5, None)),
    ("cold", (-1.5, -2.0, None)), ("tight_approach", (0.0, 0.0, 2.5)), ("loose_approach", (0.0, 0.0, 7.0)),
    ("warm_loose", (2.5, 3.5, 6.0))]

def job(args):
    i, name, delta, out, version = args
    from dcgym import sim, design as D, climates
    d = D.sample_design(30_000_000 + i, climates.load("test"), fault_rate=0.0, version=version)
    act = None if delta is None else (d.t_chw + delta[0], d.t_supply + delta[1], delta[2])
    if act is None:
        act = (d.t_chw, d.t_supply, None)
    m = sim.run_episode(30_000_000 + i, out, design=d, const_action=act, tag=f"d{i:04d}_{name}")
    return i, name, m["steps"], m["kpi"]

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--n_designs", type=int, default=60)
    ap.add_argument("--out", default="data/dcgym_v0/whatif"); ap.add_argument("--workers", type=int, default=90)
    ap.add_argument("--version", type=int, default=0); ap.add_argument("--designs", type=str, default=None)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    ids = [int(v) for v in a.designs.split(',')] if a.designs else range(a.n_designs)
    jobs = [(i, n, dlt, a.out, a.version) for i in ids for n, dlt in ACTIONS]
    with ProcessPoolExecutor(a.workers) as ex:
        res = list(ex.map(job, jobs))
    json.dump(res, open(os.path.join(a.out, "summary.json"), "w"), indent=0)
    print(len(res), "episodes;", sum(r[2] == 52560 for r in res), "complete")
