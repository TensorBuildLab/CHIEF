"""BAS-FM: a point-agnostic, action-conditioned foundation model of HVAC plant dynamics.

A window of C channels x T steps is cut into patches (P steps). Each (channel, patch) is a token.
Channel identity comes from semantic embeddings (Brick class, equipment class, unit, role), plus an
instance embedding whose ids are randomly permuted per sample, so the model cannot rely on a fixed
point list. Layers alternate attention over time (within a channel) and attention over channels
(within a patch), so any number/subset of points can be fed. Masked tokens are reconstructed:
future plant states (forecast / what-if given weather, IT load and setpoints), missing points
(virtual sensing), and random gaps (imputation).
"""
from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F


class Block(nn.Module):
    def __init__(self, d, heads, mlp=4, drop=0.0):
        super().__init__()
        self.n1, self.n2, self.n3 = nn.LayerNorm(d), nn.LayerNorm(d), nn.LayerNorm(d)
        self.ta = nn.MultiheadAttention(d, heads, dropout=drop, batch_first=True)
        self.ca = nn.MultiheadAttention(d, heads, dropout=drop, batch_first=True)
        self.ff = nn.Sequential(nn.Linear(d, mlp * d), nn.GELU(), nn.Linear(mlp * d, d))

    def forward(self, x, ch_pad):
        # x: [B, C, N, d]; ch_pad: [B, C] True = absent channel
        B, C, N, d = x.shape
        h = self.n1(x).reshape(B * C, N, d)
        x = x + self.ta(h, h, h, need_weights=False)[0].reshape(B, C, N, d)
        h = self.n2(x).transpose(1, 2).reshape(B * N, C, d)
        kpm = ch_pad[:, None, :].expand(B, N, C).reshape(B * N, C)
        a = self.ca(h, h, h, key_padding_mask=kpm, need_weights=False)[0]
        x = x + a.reshape(B, N, C, d).transpose(1, 2)
        return x + self.ff(self.n3(x))


class BASFM(nn.Module):
    def __init__(self, n_brick, n_equip, n_unit, patch=12, n_patches=48, d=384, layers=8, heads=6,
                 n_inst=8, n_fault=10):
        super().__init__()
        self.patch, self.d = patch, d
        self.inp = nn.Linear(2 * patch, d)                 # values + observed mask
        self.e_brick = nn.Embedding(n_brick, d)
        self.e_equip = nn.Embedding(n_equip, d)
        self.e_unit = nn.Embedding(n_unit, d)
        self.e_role = nn.Embedding(3, d)                   # exogenous / action / state
        self.e_inst = nn.Embedding(n_inst, d)
        self.e_time = nn.Parameter(torch.randn(n_patches, d) * 0.02)
        self.cal = nn.Linear(4, d)                         # time-of-day and day-of-year (sin/cos) per patch
        self.blocks = nn.ModuleList([Block(d, heads) for _ in range(layers)])
        self.norm = nn.LayerNorm(d)
        self.out = nn.Linear(d, patch)
        self.fault_head = nn.Linear(d, n_fault)            # used for fine-tuning / probes

    def encode(self, x, obs, ids, ch_pad, cal):
        """x, obs: [B, C, T]; ids: [B, C, 5] (brick, equip, unit, role, inst); cal: [B, N, 4]."""
        B, C, T = x.shape
        N = T // self.patch
        v = torch.nan_to_num(x * obs).reshape(B, C, N, self.patch)
        m = obs.reshape(B, C, N, self.patch).float()
        h = self.inp(torch.cat([v, m], -1))
        ch = self.e_brick(ids[..., 0]) + self.e_equip(ids[..., 1]) + self.e_unit(ids[..., 2]) + \
            self.e_role(ids[..., 3]) + self.e_inst(ids[..., 4])
        h = h + ch[:, :, None, :] + (self.e_time[:N] + self.cal(cal))[:, None, :, :]
        for blk in self.blocks:
            h = blk(h, ch_pad)
        return self.norm(h)                                # [B, C, N, d]

    def forward(self, x, obs, ids, ch_pad, cal):
        h = self.encode(x, obs, ids, ch_pad, cal)
        B, C, N, _ = h.shape
        return self.out(h).reshape(B, C, N * self.patch), h

    def fault_logits(self, h, ch_pad, last_patches=6):
        """Pooled over present channels and the last patches of the window."""
        w = (~ch_pad).float()[:, :, None, None]
        z = (h[:, :, -last_patches:] * w).sum((1, 2)) / (w.sum((1, 2)) * last_patches).clamp(min=1)
        return self.fault_head(z)
