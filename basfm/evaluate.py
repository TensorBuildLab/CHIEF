"""Forecast / what-if evaluation on held-out climates.

    python -m basfm.evaluate --data data/packed_v0 --ckpt runs/basfm_v0/best.pt --split test

Task: given 3 days of history and the next day's weather, IT load and setpoints, predict the next
day of every plant state. Baselines:
  persistence   last observed value
  yesterday     value 24 h earlier
  gbdt_now      LightGBM per state, features = current weather/IT/setpoints + calendar (no history)
  gbdt_offset   gbdt_now + the model's error at the forecast origin (history-corrected)
Errors are reported in physical units (kW, degC, kg/s, L/s) and as MAE / dataset scale.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np

from .data import CHANNELS, ROLE, WindowSampler

STATE = np.where(ROLE == 2)[0]
DRIVERS = np.where(ROLE < 2)[0]
KEY = ["h1_it_power", "h1_ite_inlet_t", "h1_fan_power", "chw_return_t", "chw_flow", "cw_supply_t", "tower_fan_power",
       "tower_makeup", "ch1_power", "ch2_power", "chw_pump_power", "cw_pump_power"]


def windows(root, split, n, ctx, hor, seed):
    s = WindowSampler(os.path.join(root, split), ctx, hor, os.path.join(root, "train"), seed=seed)
    out = []
    for _ in range(n):
        e = s.eps[s.rng.integers(len(s.eps))]
        t0 = int(s.rng.integers(0, e["steps"] - ctx - hor))
        w, lab, _ = s.window(e, t0)
        out.append((w, lab, t0, e))
    return s, out


def cal_feats(t):
    h = t / 6.0
    return np.stack([np.sin(2 * np.pi * h / 24), np.cos(2 * np.pi * h / 24), np.sin(2 * np.pi * h / 8760),
                     np.cos(2 * np.pi * h / 8760)], -1)


def fit_gbdt(root, n_eps=400, rows=2500, seed=0):
    import lightgbm as lgb
    s = WindowSampler(os.path.join(root, "train"), 1, 0, seed=seed)
    rng = np.random.default_rng(seed)
    X, Y = [], []
    for i in rng.choice(len(s.eps), min(n_eps, len(s.eps)), replace=False):
        x, _ = s.arr(s.eps[i]["name"])
        t = rng.integers(0, x.shape[0], rows)
        w = (np.asarray(x[np.sort(t)], np.float32) - s.center) / s.scale
        X.append(np.concatenate([w[:, DRIVERS], cal_feats(np.sort(t))], 1)); Y.append(w[:, STATE])
    X, Y = np.concatenate(X), np.concatenate(Y)
    models = []
    for j in range(Y.shape[1]):
        ok = np.isfinite(Y[:, j])
        m = lgb.LGBMRegressor(n_estimators=300, num_leaves=63, learning_rate=0.08, subsample=0.8, subsample_freq=1,
                              colsample_bytree=0.9, verbose=-1, n_jobs=16)
        m.fit(X[ok], Y[ok, j])
        models.append(m)
    return models


def gbdt_predict(models, w, t0):
    T = w.shape[0]
    f = np.concatenate([np.nan_to_num(w[:, DRIVERS]), cal_feats(t0 + np.arange(T))], 1)
    return np.stack([m.predict(f) for m in models], 1)


def local_feats(w, t0):
    d = np.nan_to_num(w[:, DRIVERS])
    return np.concatenate([d, d ** 2, cal_feats(t0 + np.arange(w.shape[0])), np.ones((w.shape[0], 1))], 1)


def local_predict(w, t0, ctx, alpha=1.0):
    """Per-window ridge regression of every state on drivers (+ squares, calendar), fitted on this
    building's own context only: what an engineer would do with 3 days of trend data."""
    F = local_feats(w, t0)
    Y = w[:ctx, STATE]
    out = np.zeros((w.shape[0], len(STATE)), np.float32)
    A = F[:ctx]
    for j in range(len(STATE)):
        ok = np.isfinite(Y[:, j])
        if ok.sum() < 10:
            out[:, j] = np.nanmean(Y[:, j]) if ok.any() else 0.0
            continue
        Aj = A[ok]
        beta = np.linalg.solve(Aj.T @ Aj + alpha * np.eye(A.shape[1]), Aj.T @ Y[ok, j])
        out[:, j] = F @ beta
    return out


def basfm_predict(ckpt, wins, ctx, hor, dev="cuda", batch=32):
    import torch
    from .model import BASFM
    from .train import vocab
    ck = torch.load(ckpt, map_location="cpu", weights_only=False)
    cfg, voc = ck["cfg"], ck["vocab"]
    model = BASFM(len(voc["bricks"]), len(voc["equips"]), len(voc["units"]), n_patches=(ctx + hor) // 12,
                  d=cfg["d"], layers=cfg["layers"], heads=cfg["heads"]).to(dev)
    model.load_state_dict(ck["model"]); model.eval()
    meta = json.load(open(os.path.join(cfg["data"], "train", "index.json")))["meta"]
    ids0, _ = vocab(meta)
    preds = []
    for i in range(0, len(wins), batch):
        chunk = wins[i:i + batch]
        X = np.stack([w.T for w, *_ in chunk]); O = np.isfinite(X)
        O[:, STATE, ctx:] = False
        IDS = np.repeat(ids0[None], len(chunk), 0); PAD = np.zeros(X.shape[:2], bool)
        tt = np.stack([(t0 + np.arange((ctx + hor) // 12) * 12) for _, _, t0, _ in chunk])
        CAL = cal_feats(tt).astype(np.float32)
        with torch.no_grad(), torch.autocast("cuda", torch.bfloat16):
            p, _ = model(*(torch.from_numpy(a).to(dev) for a in (X, O, IDS, PAD, CAL)))
        preds.append(p.float().cpu().numpy().transpose(0, 2, 1))
    return np.concatenate(preds)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/packed_v0"); ap.add_argument("--split", default="test")
    ap.add_argument("--ckpt"); ap.add_argument("--n", type=int, default=1000); ap.add_argument("--out")
    ap.add_argument("--ctx", type=int, default=432); ap.add_argument("--hor", type=int, default=144)
    a = ap.parse_args()
    s, wins = windows(a.data, a.split, a.n, a.ctx, a.hor, seed=123)
    ctx, hor = a.ctx, a.hor
    print("fitting gbdt ...", flush=True)
    models = fit_gbdt(a.data)
    P = {k: [] for k in ("persistence", "yesterday", "gbdt_now", "gbdt_offset", "local_ridge")}
    Y = []
    for w, lab, t0, e in wins:
        y = w[ctx:, STATE]; Y.append(y)
        P["persistence"].append(np.repeat(w[ctx - 1:ctx, STATE], hor, 0))
        P["yesterday"].append(w[ctx - 144:ctx - 144 + hor, STATE])
        g = gbdt_predict(models, w, t0)
        P["gbdt_now"].append(g[ctx:])
        P["gbdt_offset"].append(g[ctx:] + np.nanmean(w[ctx - 6:ctx, STATE] - g[ctx - 6:ctx], 0))
        P["local_ridge"].append(local_predict(w, t0, ctx)[ctx:])
    P = {k: np.stack(v) for k, v in P.items()}
    if a.ckpt:
        P["basfm"] = basfm_predict(a.ckpt, wins, ctx, hor)[:, ctx:, :][:, :, STATE]
    Y = np.stack(Y)
    scale = s.scale[STATE]
    res = {}
    for k, p in P.items():
        err = np.abs(p - Y)                                  # normalised units
        res[k] = dict(nmae=float(np.nanmean(err)),
                      key_mae_phys={CHANNELS[STATE[j]]: float(np.nanmean(err[:, :, j]) * scale[j])
                                    for j in range(len(STATE)) if CHANNELS[STATE[j]] in KEY})
    print(json.dumps(res, indent=1))
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
