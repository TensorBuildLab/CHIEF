"""Pretrain BAS-FM on packed DC-Gym data.

    python -m basfm.train --data data/packed_v0 --out runs/basfm_v0 --steps 20000
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import time

import numpy as np
import torch
import torch.nn.functional as F

from .data import CHANNELS, ROLE, WindowSampler
from .model import BASFM

STATE_IDX = np.where(ROLE == 2)[0]


def vocab(meta):
    """Integer ids per channel: brick class, equipment class, unit, role, instance number."""
    bricks = sorted({m[0] for m in meta}); units = sorted({m[3] for m in meta})
    eq_cls = [re.sub(r"\d", "", m[2]) for m in meta]
    equips = sorted(set(eq_cls))
    inst = [int(re.findall(r"\d", m[2])[0]) if re.findall(r"\d", m[2]) else 0 for m in meta]
    ids = np.array([[bricks.index(m[0]), equips.index(e), units.index(m[3]), r, i]
                    for m, e, r, i in zip(meta, eq_cls, ROLE, inst)], np.int64)
    return ids, dict(bricks=bricks, equips=equips, units=units)


class Batches(torch.utils.data.IterableDataset):
    def __init__(self, root, split, ctx, hor, batch, stats_dir, seed, mode_p=(0.5, 0.25, 0.25), drop=(0.0, 0.4)):
        self.args = (root, split, ctx, hor, batch, stats_dir, seed, mode_p, drop)

    def __iter__(self):
        root, split, ctx, hor, batch, stats_dir, seed, mode_p, drop = self.args
        wi = torch.utils.data.get_worker_info()
        s = WindowSampler(os.path.join(root, split), ctx, hor, stats_dir, seed=seed + (wi.id if wi else 0) * 1000)
        ids0, _ = vocab(s.idx["meta"])
        rng = s.rng
        L, C = ctx + hor, len(CHANNELS)
        P = 12
        while True:
            X = np.zeros((batch, C, L), np.float32); O = np.zeros((batch, C, L), bool); Tm = np.zeros((batch, C, L), bool)
            IDS = np.zeros((batch, C, 5), np.int64); PAD = np.zeros((batch, C), bool); CAL = np.zeros((batch, L // P, 4), np.float32)
            MODE = np.zeros(batch, np.int64); LAB = np.zeros(batch, np.int64)
            for b in range(batch):
                e = s.eps[rng.integers(len(s.eps))]
                t0 = int(rng.integers(0, e["steps"] - L))
                w, lab, _ = s.window(e, t0)
                x = w.T                                              # [C, L]
                fin = np.isfinite(x)
                obs = fin.copy()
                pad = np.zeros(C, bool)
                nd = int(rng.uniform(*drop) * len(STATE_IDX))         # drop whole points (heterogeneous BAS)
                pad[rng.choice(STATE_IDX, nd, replace=False)] = True
                mode = rng.choice(3, p=mode_p)
                tgt = np.zeros_like(obs)
                st = np.zeros(C, bool); st[STATE_IDX] = True; st &= ~pad
                if mode == 0:                                        # forecast / what-if
                    tgt[st, ctx:] = True
                elif mode == 1:                                      # virtual sensing
                    k = rng.integers(1, 9)
                    vs = rng.choice(np.where(st)[0], min(k, st.sum()), replace=False)
                    tgt[vs, :] = True
                else:                                                # random patch imputation
                    m = rng.random((C, L // P)) < 0.4
                    tgt[st] = np.repeat(m, P, axis=1)[st]
                obs &= ~tgt
                obs[pad] = False
                tgt &= fin
                inst = ids0[:, 4].copy()                             # permute instance ids (no fixed point list)
                perm = rng.permutation(8)
                X[b], O[b], Tm[b] = x, obs, tgt
                IDS[b] = ids0; IDS[b, :, 4] = perm[inst]
                PAD[b] = pad
                tt = (t0 + np.arange(L // P) * P) / 6.0              # hours since Jan 1
                CAL[b] = np.stack([np.sin(2 * np.pi * tt / 24), np.cos(2 * np.pi * tt / 24),
                                   np.sin(2 * np.pi * tt / 8760), np.cos(2 * np.pi * tt / 8760)], 1)
                MODE[b] = mode
                LAB[b] = int(lab[-P * 6:].max())
            yield tuple(torch.from_numpy(a) for a in (X, O, Tm, IDS, PAD, CAL, MODE, LAB))


def loss_fn(pred, x, tgt):
    t = torch.nan_to_num(x)
    l = F.smooth_l1_loss(pred, t, reduction="none", beta=0.5)
    return (l * tgt).sum() / tgt.sum().clamp(min=1)


@torch.no_grad()
def evaluate(model, it, dev, n=20):
    model.eval()
    tot = {0: [], 1: [], 2: []}
    for _ in range(n):
        X, O, Tm, IDS, PAD, CAL, MODE, LAB = [a.to(dev, non_blocking=True) for a in next(it)]
        with torch.autocast("cuda", torch.bfloat16):
            pred, _ = model(X, O, IDS, PAD, CAL)
        err = (pred.float() - torch.nan_to_num(X)).abs() * Tm
        for m in (0, 1, 2):
            s = MODE == m
            if s.any():
                tot[m].append((err[s].sum() / Tm[s].sum().clamp(min=1)).item())
    model.train()
    return {k: float(np.mean(v)) if v else None for k, v in zip(("forecast", "virtual", "impute"), tot.values())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/packed_v0"); ap.add_argument("--out", default="runs/basfm_v0")
    ap.add_argument("--steps", type=int, default=20000); ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=3e-4); ap.add_argument("--d", type=int, default=384)
    ap.add_argument("--layers", type=int, default=8); ap.add_argument("--heads", type=int, default=6)
    ap.add_argument("--ctx", type=int, default=432); ap.add_argument("--hor", type=int, default=144)
    ap.add_argument("--workers", type=int, default=8); ap.add_argument("--eval_every", type=int, default=500)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    dev = "cuda"
    stats_dir = os.path.join(a.data, "train")
    idx = json.load(open(os.path.join(stats_dir, "index.json")))
    _, voc = vocab(idx["meta"])
    model = BASFM(len(voc["bricks"]), len(voc["equips"]), len(voc["units"]), n_patches=(a.ctx + a.hor) // 12,
                  d=a.d, layers=a.layers, heads=a.heads).to(dev)
    print(f"params {sum(p.numel() for p in model.parameters()) / 1e6:.1f}M", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.05, betas=(0.9, 0.95))
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, s / 1000) * 0.5 * (1 + math.cos(math.pi * min(s, a.steps) / a.steps)))
    tr = iter(torch.utils.data.DataLoader(Batches(a.data, "train", a.ctx, a.hor, a.batch, stats_dir, 0),
                                          batch_size=None, num_workers=a.workers, pin_memory=True, prefetch_factor=4))
    va = iter(torch.utils.data.DataLoader(Batches(a.data, "val", a.ctx, a.hor, a.batch, stats_dir, 99),
                                          batch_size=None, num_workers=2, pin_memory=True))
    json.dump(dict(vars(a), vocab=voc), open(os.path.join(a.out, "config.json"), "w"), indent=1)
    log = open(os.path.join(a.out, "log.jsonl"), "a")
    t0 = time.time(); best = 1e9
    for step in range(1, a.steps + 1):
        X, O, Tm, IDS, PAD, CAL, MODE, LAB = [t.to(dev, non_blocking=True) for t in next(tr)]
        with torch.autocast("cuda", torch.bfloat16):
            pred, _ = model(X, O, IDS, PAD, CAL)
        loss = loss_fn(pred.float(), X, Tm)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step()
        if step % 50 == 0:
            print(f"step {step} loss {loss.item():.4f} lr {sched.get_last_lr()[0]:.2e} {(time.time() - t0) / step:.3f}s/step", flush=True)
        if step % a.eval_every == 0 or step == a.steps:
            v = evaluate(model, va, dev)
            rec = dict(step=step, train_loss=loss.item(), val_mae=v, time=time.time() - t0)
            log.write(json.dumps(rec) + "\n"); log.flush()
            print("VAL", rec, flush=True)
            score = v["forecast"] or 1e9
            torch.save(dict(model=model.state_dict(), cfg=vars(a), vocab=voc, step=step), os.path.join(a.out, "last.pt"))
            if score < best:
                best = score
                torch.save(dict(model=model.state_dict(), cfg=vars(a), vocab=voc, step=step), os.path.join(a.out, "best.pt"))


if __name__ == "__main__":
    main()
