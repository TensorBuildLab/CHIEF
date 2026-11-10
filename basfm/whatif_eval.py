"""What-if ranking on held-out climates: can a model pick the better control setting?

    python -m basfm.whatif_eval --data data/packed_v0 --whatif data/packed_v0/whatif --ckpt runs/basfm_v0/best.pt

For each test data center the same year was simulated under 8 constant setpoint choices
(scripts/gen_whatif.py). A query = 3 days of history under the design setting + the next day's
weather, IT load and one candidate setting. Models predict the next-day plant energy (chillers,
pumps, tower fans, CRAH fans) and tower make-up water; we compare with the true simulated outcome.
Metrics per query group (8 candidates): Spearman rank correlation, top-1 hit, regret of the chosen
setting (kWh), and MAE of the predicted change vs the design setting.
The truth's history was itself run under the candidate setting; plant states are quasi-steady at
10-min resolution, so the switch transient at the origin is small (noted as a limitation).
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re

import numpy as np

from .data import CHANNELS, WindowSampler
from .evaluate import STATE, basfm_predict, fit_gbdt, cal_feats, DRIVERS, local_predict

ENERGY = ["ch1_power", "ch2_power", "ch3_power", "chw_pump_power", "cw_pump_power", "tower_fan_power",
          "h1_fan_power", "h2_fan_power"]
WATER = ["tower_makeup"]
CI = {c: i for i, c in enumerate(CHANNELS)}


def spearman(a, b):
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    if ra.std() == 0 or rb.std() == 0:
        return np.nan
    return float(np.corrcoef(ra, rb)[0, 1])


def totals(states_norm, s):
    """states_norm: [..., T, len(STATE)] normalised -> (kWh, m3) over the horizon."""
    x = states_norm * s.scale[STATE] + s.center[STATE]
    col = {CHANNELS[j]: k for k, j in enumerate(STATE)}
    e = sum(np.nan_to_num(x[..., col[c]]) for c in ENERGY).sum(-1) / 6.0          # kW * (1/6 h)
    w = x[..., col["tower_makeup"]].sum(-1) * 600 / 1000.0                          # L/s * 600 s -> m3
    return e, w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/packed_v0"); ap.add_argument("--whatif", default="data/packed_v0/whatif")
    ap.add_argument("--ckpt", nargs="*", default=[]); ap.add_argument("--per_design", type=int, default=20)
    ap.add_argument("--ctx", type=int, default=432); ap.add_argument("--hor", type=int, default=144)
    ap.add_argument("--out"); ap.add_argument("--no_gbdt", action="store_true")
    a = ap.parse_args()
    ctx, hor = a.ctx, a.hor
    s = WindowSampler(a.whatif, ctx, hor, os.path.join(a.data, "train"))
    groups = collections.defaultdict(dict)
    for e in s.eps:
        m = re.search(r"d(\d{4})_(\w+)$", e["name"])
        if m:
            groups[int(m.group(1))][m.group(2)] = e
    acts = ["design", "warm_chw", "warm_air", "warm_both", "cold", "tight_approach", "loose_approach", "warm_loose"]
    rng = np.random.default_rng(7)
    queries, wins = [], []                        # wins: spliced windows (history=design, horizon=candidate)
    for d, g in sorted(groups.items()):
        if not all(k in g for k in acts):
            continue
        base, _, _ = None, None, None
        T = g["design"]["steps"]
        for t0 in rng.integers(0, T - ctx - hor, a.per_design):
            wb, _, _ = s.window(g["design"], int(t0))
            for k in acts:
                wa, _, _ = s.window(g[k], int(t0))
                w = wb.copy()
                w[ctx:] = wa[ctx:]                # candidate drivers + true candidate states in horizon
                assert np.allclose(np.nan_to_num(wb[ctx:, :5]), np.nan_to_num(wa[ctx:, :5]), atol=1e-4), "exo differs"
                queries.append((d, int(t0), k)); wins.append((w, None, int(t0), g[k]))
    print(f"{len(groups)} designs, {len(wins)} queries", flush=True)
    Y = np.stack([w[ctx:, STATE] for w, *_ in wins])
    P = {}
    if not a.no_gbdt:
        print("fitting gbdt ...", flush=True)
        models = fit_gbdt(a.data)
        F = np.concatenate([np.concatenate([np.nan_to_num(w[:, DRIVERS]), cal_feats(t0 + np.arange(w.shape[0]))], 1)
                            for w, _, t0, _ in wins])
        G = np.stack([m.predict(F) for m in models], 1).reshape(len(wins), ctx + hor, len(STATE))
        P["gbdt_now"] = G[:, ctx:]
        H = np.stack([w[ctx - 6:ctx, STATE] for w, *_ in wins])
        P["gbdt_offset"] = G[:, ctx:] + np.nanmean(H - G[:, ctx - 6:ctx], 1, keepdims=True)
    P["local_ridge"] = np.stack([local_predict(w, t0, ctx)[ctx:] for w, _, t0, _ in wins])
    for ck in a.ckpt:
        P[os.path.basename(os.path.dirname(ck)) or ck] = basfm_predict(ck, wins, ctx, hor)[:, ctx:, :][:, :, STATE]
    E_true, W_true = totals(Y, s)
    res = {}
    for name, p in P.items():
        E, W = totals(p, s)
        r = collections.defaultdict(list)
        for i in range(0, len(queries), len(acts)):
            sl = slice(i, i + len(acts))
            for tag, pr, tr in (("energy", E[sl], E_true[sl]), ("water", W[sl], W_true[sl])):
                r[f"{tag}_spearman"].append(spearman(pr, tr))
                r[f"{tag}_top1"].append(float(np.argmin(pr) == np.argmin(tr)))
                r[f"{tag}_regret"].append(float(tr[np.argmin(pr)] - tr.min()))
                r[f"{tag}_delta_mae"].append(float(np.mean(np.abs((pr - pr[0]) - (tr - tr[0])))))
                r[f"{tag}_abs_mae"].append(float(np.mean(np.abs(pr - tr))))
        res[name] = {k: float(np.nanmean(v)) for k, v in r.items()}
    E_g = E_true.reshape(-1, len(acts)); W_g = W_true.reshape(-1, len(acts))
    res["_truth"] = dict(energy_kwh_mean=float(E_g.mean()), energy_spread_kwh=float((E_g.max(1) - E_g.min(1)).mean()),
                         water_m3_mean=float(W_g.mean()), water_spread_m3=float((W_g.max(1) - W_g.min(1)).mean()),
                         best_energy_action=collections.Counter(acts[i] for i in E_g.argmin(1)).most_common(),
                         best_water_action=collections.Counter(acts[i] for i in W_g.argmin(1)).most_common())
    print(json.dumps(res, indent=1))
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
