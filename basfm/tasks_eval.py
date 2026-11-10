"""Virtual sensing and fault diagnosis on held-out climates.

    python -m basfm.tasks_eval vs  --data data/packed_v0 --ckpt runs/basfm_v0/best.pt
    python -m basfm.tasks_eval fdd --data data/packed_v0 --ckpt runs/basfm_v0/best.pt

vs   A site lacks a family of meters (never observed, zero-shot). Estimate the targets over 4 days from the
     points it has (scenarios in GROUPS, incl. a minimal 20-point BAS).
     Baselines: train median; LightGBM per target on all other points at the same step (+ calendar).
fdd  Which fault (of 9, or none) is active in the last 12 h of a 4-day window? BAS-FM: frozen encoder,
     pooled embedding -> logistic regression. Baseline: LightGBM on per-point window statistics.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np

from .data import CHANNELS, FAULT_TYPES, WindowSampler
from .evaluate import cal_feats

_CH = [f"ch{k}_{v}" for k in (1, 2, 3) for v in ("power", "plr", "evap_q")]
_MIN = ["oa_tdb", "oa_twb", "oa_rh", "h1_it_util", "h2_it_util", "chw_sp", "cw_sp", "h1_sat_sp", "h2_sat_sp",
        "h1_it_power", "h2_it_power", "h1_sat", "h2_sat", "chw_supply_t", "chw_return_t", "cw_supply_t", "cw_return_t",
        "tower_fan_speed", "chw_pump_power", "cw_pump_power"]
# scenario: (targets, hidden). A real site misses whole families of meters together, so the points that
# would give a target away by a physical identity are hidden too.
GROUPS = {
    "no_chiller_meters": (["ch1_power", "ch2_power", "ch3_power"], _CH),
    "no_water_meters": (["tower_makeup"], ["tower_makeup", "tower_evap", "tower_blowdown", "tower_heat"]),
    "no_flow_or_btu_meters": (["chw_flow", "h1_coil_load", "h2_coil_load"],
                              ["chw_flow", "cw_flow", "h1_coil_chw_flow", "h2_coil_chw_flow", "h1_coil_load",
                               "h2_coil_load", "tower_heat"] + [f"ch{k}_evap_q" for k in (1, 2, 3)]),
    "no_rack_sensors": (["h1_ite_inlet_t", "h2_ite_inlet_t"], ["h1_ite_inlet_t", "h2_ite_inlet_t", "h1_return_t", "h2_return_t"]),
    "minimal_bas": (["ch1_power", "ch2_power", "ch3_power", "tower_makeup", "tower_fan_power", "h1_fan_power",
                     "h1_coil_load", "chw_flow"], None),        # None = only the _MIN points are observed
}
L = 576
CI = {c: i for i, c in enumerate(CHANNELS)}


def sample_windows(root, split, n, seed, stats):
    s = WindowSampler(os.path.join(root, split), L, 0, stats, seed=seed)
    out = []
    for _ in range(n):
        e = s.eps[s.rng.integers(len(s.eps))]
        t0 = int(s.rng.integers(0, e["steps"] - L))
        w, lab, _ = s.window(e, t0)
        out.append((w, lab, t0))
    return s, out


def train_rows(root, stats, n_eps=300, rows=2000, seed=0):
    s = WindowSampler(os.path.join(root, "train"), 1, 0, stats, seed=seed)
    rng = np.random.default_rng(seed)
    X, T = [], []
    for i in rng.choice(len(s.eps), min(n_eps, len(s.eps)), replace=False):
        x, _ = s.arr(s.eps[i]["name"])
        t = np.sort(rng.integers(0, x.shape[0], rows))
        X.append((np.asarray(x[t], np.float32) - s.center) / s.scale); T.append(t)
    return np.concatenate(X), np.concatenate(T)


def run_vs(a):
    import lightgbm as lgb
    stats = os.path.join(a.data, "train")
    s, wins = sample_windows(a.data, a.split, a.n, 11, stats)
    W = np.stack([w for w, _, _ in wins])                     # [N, L, C]
    t0s = [t for _, _, t in wins]
    Xtr, Ttr = train_rows(a.data, stats)
    runners = []
    if a.ckpt:
        from .probe import Runner
        runners = [(os.path.basename(os.path.dirname(c)), Runner(c)) for c in a.ckpt]
    res = {}
    for g, (cols, hidden) in GROUPS.items():
        tj = [CI[c] for c in cols]
        hj = [CI[c] for c in hidden] if hidden else [j for j in range(len(CHANNELS)) if CHANNELS[j] not in _MIN]
        keep = [j for j in range(len(CHANNELS)) if j not in hj]
        Y = W[:, :, tj]
        r = {}
        r["median"] = np.zeros_like(Y)
        F = np.concatenate([Xtr[:, keep], cal_feats(Ttr)], 1)
        G = np.zeros_like(Y)
        Fte = np.concatenate([W[:, :, keep].reshape(-1, len(keep)),
                              cal_feats((np.array(t0s)[:, None] + np.arange(L)).reshape(-1))], 1)
        for k, j in enumerate(tj):
            ok = np.isfinite(Xtr[:, j])
            m = lgb.LGBMRegressor(n_estimators=400, num_leaves=63, learning_rate=0.06, subsample=0.8, subsample_freq=1,
                                  colsample_bytree=0.8, verbose=-1, n_jobs=16).fit(F[ok], Xtr[ok, j])
            G[:, :, k] = m.predict(Fte).reshape(len(W), L)
        r["gbdt_same_step"] = G
        for name, R in runners:
            X = W.transpose(0, 2, 1).copy(); O = np.isfinite(X); O[:, hj, :] = False
            pad = np.zeros(X.shape[:2], bool)
            r[name] = R.run(X, O, t0s).transpose(0, 2, 1)[:, :, tj]
        res[g] = {}
        for k, p in r.items():
            err = np.abs(p - Y)
            res[g][k] = dict(nmae=float(np.nanmean(err)),
                             mae_phys={c: float(np.nanmean(err[:, :, i]) * s.scale[CI[c]]) for i, c in enumerate(cols)})
        print(g, {k: round(v["nmae"], 4) for k, v in res[g].items()}, flush=True)
    return res


def fdd_windows(root, split, n, seed, stats, pos_frac=0.6):
    """Windows whose last 12 h overlap an active fault for pos_frac of samples, otherwise random."""
    s = WindowSampler(os.path.join(root, split), L, 0, stats, seed=seed)
    rng = s.rng
    faulty = [e for e in s.eps if e["faults"]]
    out = []
    while len(out) < n:
        if rng.random() < pos_frac:
            e = faulty[rng.integers(len(faulty))]
            f = e["faults"][rng.integers(len(e["faults"]))]
            lo, hi = int(f["start"] * 144) + 72, int(f["end"] * 144)
            if hi <= lo:
                continue
            t_end = int(rng.integers(lo, hi))
            t0 = min(max(t_end - L + 1, 0), e["steps"] - L)
        else:
            e = s.eps[rng.integers(len(s.eps))]
            t0 = int(rng.integers(0, e["steps"] - L))
        w, lab, _ = s.window(e, t0)
        vals, cnt = np.unique(lab[-72:], return_counts=True)
        y = int(vals[np.argmax(cnt)])                          # majority label of the last 12 h
        out.append((w, y, t0))
    return out


def stat_feats(W):
    last, full = W[:, -72:], W
    with np.errstate(all="ignore"):
        return np.concatenate([np.nanmean(last, 1), np.nanstd(last, 1), np.nanmean(full, 1),
                               np.nanmean(last, 1) - np.nanmean(full[:, :-72], 1)], 1)


def run_fdd(a):
    import lightgbm as lgb
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import f1_score, roc_auc_score, balanced_accuracy_score
    from sklearn.preprocessing import StandardScaler
    stats = os.path.join(a.data, "train")
    tr = fdd_windows(a.data, "train", a.n_train, 21, stats)
    te = fdd_windows(a.data, a.split, a.n, 22, stats)
    Wtr = np.stack([w for w, _, _ in tr]); ytr = np.array([y for _, y, _ in tr])
    Wte = np.stack([w for w, _, _ in te]); yte = np.array([y for _, y, _ in te])
    print("train label counts", np.bincount(ytr, minlength=10), "test", np.bincount(yte, minlength=10), flush=True)
    res = {}

    def score(name, prob):
        pred = prob.argmax(1)
        det = 1 - prob[:, 0]
        res[name] = dict(macro_f1=float(f1_score(yte, pred, average="macro", labels=range(10))),
                         balanced_acc=float(balanced_accuracy_score(yte, pred)),
                         detect_auroc=float(roc_auc_score(yte > 0, det)),
                         recall={FAULT_TYPES[c]: float((pred[yte == c] == c).mean()) for c in range(10) if (yte == c).any()})
        print(name, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in res[name].items() if k != "recall"}, flush=True)

    m = lgb.LGBMClassifier(n_estimators=400, num_leaves=31, learning_rate=0.05, subsample=0.8, subsample_freq=1,
                           colsample_bytree=0.5, class_weight="balanced", verbose=-1, n_jobs=16)
    m.fit(stat_feats(Wtr), ytr)
    prob = np.zeros((len(yte), 10)); prob[:, m.classes_] = m.predict_proba(stat_feats(Wte))
    score("gbdt_window_stats", prob)
    if a.ckpt:
        from .probe import Runner
        for c in a.ckpt:
            R = Runner(c)
            emb = []
            for Wx, ws in ((Wtr, tr), (Wte, te)):
                X = Wx.transpose(0, 2, 1).copy(); O = np.isfinite(X)
                emb.append(R.run(X, O, [t for _, _, t in ws], want="emb", last_patches=a.last_patches))
            sc = StandardScaler().fit(emb[0])
            lr = LogisticRegression(max_iter=3000, C=1.0, class_weight="balanced").fit(sc.transform(emb[0]), ytr)
            prob = np.zeros((len(yte), 10)); prob[:, lr.classes_] = lr.predict_proba(sc.transform(emb[1]))
            score(os.path.basename(os.path.dirname(c)) + "_probe", prob)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=["vs", "fdd"])
    ap.add_argument("--data", default="data/packed_v0"); ap.add_argument("--split", default="test")
    ap.add_argument("--ckpt", nargs="*", default=[]); ap.add_argument("--n", type=int, default=600)
    ap.add_argument("--n_train", type=int, default=6000); ap.add_argument("--last_patches", type=int, default=6)
    ap.add_argument("--out")
    a = ap.parse_args()
    res = run_vs(a) if a.task == "vs" else run_fdd(a)
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
