"""Shared helpers for driving EmuBAS (package ``virtualbas``) from CHIEF scripts.

Nothing here modifies external/Virtual-BAS; we only subclass / wrap its public classes.
"""
from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VBAS_ROOT = REPO / "external" / "Virtual-BAS"
BUILDING = VBAS_ROOT / "buildings" / "large_office"
SCENARIOS = VBAS_ROOT / "scenarios"
os.environ.setdefault("ENERGYPLUS_DIR", "/srv/data1/liangzhang/opt/EnergyPlus-23.2.0")

import numpy as np  # noqa: E402

from virtualbas.core import VirtualBAS  # noqa: E402


def load_scenario(name_or_path) -> dict:
    import yaml
    p = Path(name_or_path)
    if not p.exists():
        p = SCENARIOS / f"{name_or_path}.yaml"
    return yaml.safe_load(p.read_text()) or {}


class RecordingBAS(VirtualBAS):
    """VirtualBAS that keeps, per non-warm-up step, a float64 digest of (observed, truth, commands, labels)
    plus a compact in-memory record of the quantities CHIEF metrics need.

    ``keep`` = list of point ids whose truth / observed / command values are stored per step.
    """

    def __init__(self, *a, keep: list[str] | None = None, **kw):
        super().__init__(*a, **kw)
        self._keep = list(keep or [])
        self.rec_t: list = []
        self.rec_digest: list[str] = []
        self.rec_truth: dict[str, list[float]] = {}
        self.rec_obs: dict[str, list[float]] = {}
        self.rec_cmd: dict[str, list[float]] = {}
        self.rec_alarms: list[list[str]] = []
        self._obs_keys = sorted(self.sensor_ids)
        self._truth_keys = sorted(self.truth_ids)
        self._cmd_keys = sorted(self.soft_ids)

    def _step_locked(self, s):
        out, pace = super()._step_locked(s)
        if not s.warmup:
            h = hashlib.sha1()
            for keys, d in ((self._obs_keys, self.obs), (self._truth_keys, self.truth), (self._cmd_keys, self.cmd)):
                h.update(np.array([d.get(k, math.nan) for k in keys], dtype=np.float64).tobytes())
            h.update(np.array([self.labels.get(k, 0) for k in self._obs_keys], dtype=np.int64).tobytes())
            # actuator values sent to EnergyPlus (None -> nan)
            h.update(np.array([math.nan if out[k] is None else float(out[k]) for k in sorted(out)], dtype=np.float64).tobytes())
            self.rec_t.append(s.time)
            self.rec_digest.append(h.hexdigest())
            for k in self._keep:
                self.rec_truth.setdefault(k, []).append(float(self.truth.get(k, math.nan)))
                self.rec_obs.setdefault(k, []).append(float(self.obs.get(k, math.nan)))
                self.rec_cmd.setdefault(k, []).append(float(self.cmd.get(k, math.nan)))
            self.rec_alarms.append(sorted(a["id"] for a in self.alarms.active()))
        return out, pace
