"""IT utilization traces (fraction 0..1) at the simulation timestep.

Families mimic enterprise/colo, AI training clusters (high plateau, job boundaries,
checkpoint dips), AI inference (strong diurnal + bursts), and fill-up ramps.
CPU power in the model is P/P_design = 0.30 + 0.70 u.
"""
from __future__ import annotations

import numpy as np

FAMILIES = ["enterprise", "ai_training", "ai_inference", "rampup", "mixed"]


def _diurnal(n, spd, rng, amp, peak_hour):
    t = np.arange(n) / spd                       # hours
    return amp * np.cos(2 * np.pi * (t % 24 - peak_hour) / 24)


def _weekly(n, spd, rng, drop):
    day = (np.arange(n) // (24 * spd)) % 7
    return np.where(day >= 5, -drop, 0.0)


def _ar1(n, rng, sigma, phi=0.98):
    e = rng.normal(0, sigma * np.sqrt(1 - phi ** 2), n)
    x = np.zeros(n)
    for i in range(1, n):
        x[i] = phi * x[i - 1] + e[i]
    return x


def make_trace(family, n, steps_per_hour, rng: np.random.Generator):
    spd = steps_per_hour
    if family == "mixed":
        a, b = rng.choice(["enterprise", "ai_training", "ai_inference"], 2, replace=False)
        w = rng.uniform(0.3, 0.7)
        return np.clip(w * make_trace(a, n, spd, rng) + (1 - w) * make_trace(b, n, spd, rng), 0.05, 1.0)
    if family == "enterprise":
        base = rng.uniform(0.55, 0.8)
        u = base + _diurnal(n, spd, rng, rng.uniform(0.03, 0.12), rng.uniform(12, 16)) \
            + _weekly(n, spd, rng, rng.uniform(0.0, 0.08)) + _ar1(n, rng, 0.03)
    elif family == "ai_training":
        u = np.empty(n)
        i = 0
        while i < n:                               # jobs of hours..weeks, gaps of minutes..hours
            job = int(rng.uniform(6, 24 * 21) * spd)
            level = rng.uniform(0.85, 1.0)
            seg = np.full(min(job, n - i), level)
            period = int(rng.uniform(1, 4) * spd)  # checkpoint dips
            seg[::max(period, 1)] *= rng.uniform(0.35, 0.7)
            u[i:i + len(seg)] = seg
            i += len(seg)
            gap = int(rng.uniform(0.2, 12) * spd)
            u[i:i + gap] = rng.uniform(0.15, 0.45)
            i += gap
        u = u[:n] + _ar1(n, rng, 0.01)
    elif family == "ai_inference":
        base = rng.uniform(0.45, 0.7)
        u = base + _diurnal(n, spd, rng, rng.uniform(0.12, 0.3), rng.uniform(13, 20)) + _ar1(n, rng, 0.05, 0.9)
        bursts = rng.random(n) < 0.004
        u = u + np.convolve(bursts.astype(float), np.ones(int(spd)), "same") * rng.uniform(0.1, 0.3)
    elif family == "rampup":
        start, end = rng.uniform(0.1, 0.35), rng.uniform(0.75, 0.95)
        k = rng.uniform(0.3, 0.9)
        s = 1 / (1 + np.exp(-12 * (np.arange(n) / n - k * 0.8)))
        steps = np.floor(s * rng.integers(4, 12)) / 1.0
        steps = steps / max(steps.max(), 1)
        u = start + (end - start) * steps + _diurnal(n, spd, rng, 0.04, 14) + _ar1(n, rng, 0.02)
    else:
        raise ValueError(family)
    return np.clip(u, 0.05, 1.0)
