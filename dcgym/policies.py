"""Supervisory control policies (behaviour policies for data generation).

Action vector (all degC): chw_sp (CHW supply), sat_sp (CRAH supply air), cw_sp (condenser
water supply; None = keep EnergyPlus wet-bulb reset). Policies see a small observation dict
and are called every timestep; each keeps its own hold timers.
"""
from __future__ import annotations

import numpy as np

POLICIES = ["fixed", "random_hold", "trim_respond", "wb_approach", "noisy_expert"]


class Bounds:
    def __init__(self, plant, t_chw, t_supply):
        self.chw = (6.0, 11.0) if plant == "base" else (7.0, 16.0)
        self.sat = (16.0, 27.0)
        self.cw = (18.0, 32.0) if plant == "base" else (15.5, 32.0)
        self.design = (t_chw, t_supply)

    def clip(self, chw, sat, cw):
        chw = float(np.clip(chw, *self.chw))
        sat = float(np.clip(sat, max(self.sat[0], chw + 3.0), self.sat[1]))
        if cw is not None:
            cw = float(np.clip(cw, *self.cw))
        return chw, sat, cw


class Policy:
    name = "base"

    def __init__(self, b: Bounds, rng: np.random.Generator, spd: int):
        self.b, self.rng, self.spd = b, rng, spd

    def act(self, obs):
        raise NotImplementedError


class Fixed(Policy):
    name = "fixed"

    def act(self, obs):
        return self.b.clip(self.b.design[0], self.b.design[1], None)


class RandomHold(Policy):
    """Piecewise-constant random setpoints; excites the dynamics (system identification)."""
    name = "random_hold"

    def __init__(self, *a):
        super().__init__(*a)
        self.t = [0, 0, 0]
        self.v = [None, None, None]

    def act(self, obs):
        r = self.rng
        lo_hi = [self.b.chw, self.b.sat, None]
        for i in range(3):
            self.t[i] -= 1
            if self.t[i] <= 0:
                self.t[i] = int(r.uniform(1, 48) * self.spd)
                if i == 2:
                    self.v[i] = None if r.random() < 0.3 else obs["oa_twb"] + r.uniform(2.0, 9.0)
                else:
                    self.v[i] = r.uniform(*lo_hi[i])
        if self.v[2] is not None and self.t[2] % self.spd == 0:     # track wet-bulb hourly
            pass
        return self.b.clip(self.v[0], max(self.v[1], self.v[0] + 3.0), self.v[2])


class TrimRespond(Policy):
    """ASHRAE G36-style trim & respond on the hottest ITE inlet temperature."""
    name = "trim_respond"

    def __init__(self, *a):
        super().__init__(*a)
        self.target = self.rng.uniform(22.0, 27.0)       # ITE inlet target (TC 9.9 recommended 18-27)
        self.trim, self.resp = self.rng.uniform(0.05, 0.2), self.rng.uniform(0.1, 0.5)
        self.chw, self.sat = self.b.design
        self.approach = self.rng.uniform(2.5, 6.0)
        self.k = 0

    def act(self, obs):
        self.k += 1
        if self.k % max(self.spd // 2, 1) == 0:          # every 30 min at 6 steps/h... (every spd/2 steps)
            hot = obs["ite_inlet_max"]
            if hot < self.target - 0.5:
                self.sat += self.trim
                self.chw += self.trim * 0.6
            elif hot > self.target:
                self.sat -= self.resp
                self.chw -= self.resp * 0.6
        self.chw, self.sat, _ = self.b.clip(self.chw, self.sat, None)
        return self.b.clip(self.chw, self.sat, obs["oa_twb"] + self.approach)


class WBApproach(Policy):
    """Design air/CHW setpoints, condenser water = wet-bulb + approach (a common optimisation)."""
    name = "wb_approach"

    def __init__(self, *a):
        super().__init__(*a)
        self.approach = self.rng.uniform(2.0, 8.0)
        self.chw = self.rng.uniform(*self.b.chw)
        self.sat = self.rng.uniform(max(self.b.sat[0], self.chw + 3), self.b.sat[1] - 2)

    def act(self, obs):
        return self.b.clip(self.chw, self.sat, obs["oa_twb"] + self.approach)


class NoisyExpert(TrimRespond):
    name = "noisy_expert"

    def act(self, obs):
        chw, sat, cw = super().act(obs)
        n = self.rng.normal(0, [0.3, 0.4, 0.5])
        return self.b.clip(chw + n[0], sat + n[1], cw + n[2])


REGISTRY = {c.name: c for c in [Fixed, RandomHold, TrimRespond, WBApproach, NoisyExpert]}


class Schedule:
    """Switch between policies every 1-8 weeks so one episode covers several behaviours."""

    def __init__(self, b, rng, spd, n_steps, weights=None):
        self.segments = []
        i = 0
        names = list(REGISTRY)
        p = np.array(weights or [0.15, 0.3, 0.2, 0.2, 0.15])
        while i < n_steps:
            L = int(rng.uniform(7, 56) * 24 * spd)
            name = names[rng.choice(len(names), p=p / p.sum())]
            self.segments.append((i, min(i + L, n_steps), name))
            i += L
        self.b, self.rng, self.spd = b, rng, spd
        self.cur, self.cur_end, self.cur_name = None, -1, None

    def act(self, k, obs):
        if k >= self.cur_end:
            for s, e, name in self.segments:
                if s <= k < e:
                    self.cur = REGISTRY[name](self.b, self.rng, self.spd)
                    self.cur_end, self.cur_name = e, name
                    break
        return self.cur.act(obs), self.cur_name


class ConstSchedule:
    """Hold one action for the whole episode (what-if / counterfactual test sets).
    action = (chw_sp, sat_sp, cw_approach or None)."""

    def __init__(self, b, action):
        self.b, self.a = b, action
        self.segments = [(0, 10 ** 9, "const")]

    def act(self, k, obs):
        chw, sat, appr = self.a
        return self.b.clip(chw, sat, None if appr is None else obs["oa_twb"] + appr), "fixed"
