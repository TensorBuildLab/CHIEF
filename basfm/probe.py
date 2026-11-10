"""Shared helpers to run a trained BAS-FM on prepared windows."""
from __future__ import annotations

import json
import os

import numpy as np
import torch

from .evaluate import cal_feats
from .model import BASFM
from .train import vocab


class Runner:
    def __init__(self, ckpt, dev="cuda"):
        ck = torch.load(ckpt, map_location="cpu", weights_only=False)
        self.cfg, voc = ck["cfg"], ck["vocab"]
        L = self.cfg["ctx"] + self.cfg["hor"]
        self.model = BASFM(len(voc["bricks"]), len(voc["equips"]), len(voc["units"]), n_patches=L // 12,
                           d=self.cfg["d"], layers=self.cfg["layers"], heads=self.cfg["heads"]).to(dev)
        self.model.load_state_dict(ck["model"]); self.model.eval()
        meta = json.load(open(os.path.join(self.cfg["data"], "train", "index.json")))["meta"]
        self.ids0, _ = vocab(meta)
        self.dev, self.L = dev, L

    @torch.no_grad()
    def run(self, X, O, t0s, pad=None, batch=32, want="pred", last_patches=6):
        """X, O: [B, C, L] (normalised values, observed mask). Returns predictions [B, C, L]
        or pooled embeddings [B, d] (want='emb', mean over present channels and the last patches)."""
        out = []
        for i in range(0, len(X), batch):
            x, o = X[i:i + batch], O[i:i + batch]
            n = len(x)
            ids = np.repeat(self.ids0[None], n, 0)
            p = np.zeros(x.shape[:2], bool) if pad is None else pad[i:i + batch]
            tt = np.stack([t + np.arange(self.L // 12) * 12 for t in t0s[i:i + batch]])
            cal = cal_feats(tt).astype(np.float32)
            args = [torch.from_numpy(np.ascontiguousarray(a)).to(self.dev) for a in (x, o, ids, p, cal)]
            with torch.autocast("cuda", torch.bfloat16):
                pr, h = self.model(*args)
            if want == "pred":
                out.append(pr.float().cpu().numpy())
            else:
                w = (~args[3]).float()[:, :, None, None]
                z = (h[:, :, -last_patches:].float() * w).sum((1, 2)) / (w.sum((1, 2)) * last_patches).clamp(min=1)
                out.append(z.cpu().numpy())
        return np.concatenate(out)
