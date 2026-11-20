"""Determinism check for EmuBAS.

    python determinism.py run  --seed 1 --out DIR      # one recorded run (parquet + per-step digests)
    python determinism.py compare DIR_A DIR_B           # step-by-step comparison of two runs

The default scenario has realistic sensors (realism 1: installation bias/gain/drift, noise, spikes, data loss),
stochastic occupancy, random faults (Poisson) and two scripted faults.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BUILDING, RecordingBAS  # noqa: E402

SCENARIO = {
    "start": "2023-07-10", "end": "2023-07-11", "realism": 1.0,
    "occupancy": {"stochastic": True},
    "random_faults": {"rate_per_week": 7},
    "injections": [
        {"type": "vav_damper_stuck", "target": "VAV-Core_mid", "start": "2023-07-10T09:00:00", "params": {"position": 15}},
        {"type": "sensor_drift", "target": "AHU-1/SA-T", "start": "2023-07-10T06:00:00", "params": {"rate_per_day": 1.0}},
    ],
}


def cmd_run(a):
    sc = dict(SCENARIO, seed=a.seed)
    out = Path(a.out)
    t0 = time.time()
    v = RecordingBAS(str(BUILDING), out_dir=out, scenario=sc, speed="max")
    res = v.run()
    res["wall_total_s"] = time.time() - t0
    (out / "digests.json").write_text(json.dumps({"t": [str(t) for t in v.rec_t], "d": v.rec_digest}))
    (out / "result.json").write_text(json.dumps(res, default=str, indent=1))
    print(json.dumps(res, default=str))


def cmd_compare(a):
    import numpy as np
    import pandas as pd
    A, B = Path(a.a), Path(a.b)
    da, db = json.loads((A / "digests.json").read_text()), json.loads((B / "digests.json").read_text())
    n = min(len(da["d"]), len(db["d"]))
    first = next((i for i in range(n) if da["d"][i] != db["d"][i]), None)
    print(f"steps {len(da['d'])} vs {len(db['d'])}; float64 digest identical for all steps: "
          f"{first is None and len(da['d']) == len(db['d'])}; first differing step: "
          f"{None if first is None else (first, da['t'][first])}")
    for name in ("observed", "truth", "commands", "labels"):
        x, y = pd.read_parquet(A / f"{name}.parquet"), pd.read_parquet(B / f"{name}.parquet")
        xv, yv = x.drop(columns="time").to_numpy(), y.drop(columns="time").to_numpy()
        same = (xv == yv) | (np.isnan(xv.astype(float)) & np.isnan(yv.astype(float)))
        bad_cols = [c for c, ok in zip(x.columns[1:], same.all(axis=0)) if not ok]
        rows = np.where(~same.all(axis=1))[0]
        print(f"  {name:9s} shape {xv.shape}: identical={same.all()}  differing cols={len(bad_cols)} "
              f"first differing row={rows[0] if len(rows) else None}  e.g. {bad_cols[:6]}")
    for name in ("injections_table.json", "alarms.json", "sensors.json"):
        ja, jb = json.loads((A / name).read_text()), json.loads((B / name).read_text())
        print(f"  {name:22s} identical={ja == jb}  (n={len(ja)} vs {len(jb)})")
    ia, ib = pd.read_parquet(A / "injections.parquet"), pd.read_parquet(B / "injections.parquet")
    print(f"  injections.parquet     identical={ia.equals(ib)}")


def cmd_inproc(a):
    """Two consecutive runs with the same seed inside ONE Python process (EnergyPlus state re-created)."""
    sc = dict(SCENARIO, seed=a.seed, end="2023-07-10")
    runs = []
    for k in range(2):
        v = RecordingBAS(str(BUILDING), out_dir=None, scenario=sc, speed="max")
        t0 = time.time()
        res = v.run()
        runs.append((v.rec_digest, sorted(v.inj.injections), time.time() - t0, res["exit_code"]))
        v.engine.close()
    (d1, i1, w1, e1), (d2, i2, w2, e2) = runs
    first = next((i for i, (x, y) in enumerate(zip(d1, d2)) if x != y), None)
    print(f"exit codes {e1},{e2}; wall {w1:.1f}s/{w2:.1f}s; steps {len(d1)}/{len(d2)}; "
          f"digests identical: {d1 == d2}; first diff: {first}")
    print(f"injection ids run1={i1} run2={i2}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("--out", required=True)
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    i = sub.add_parser("inproc")
    i.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    {"run": cmd_run, "compare": cmd_compare, "inproc": cmd_inproc}[a.cmd](a)
