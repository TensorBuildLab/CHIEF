"""DC-Gym episodes -> memory-mapped float32 arrays (kW, L/s) + window sampler for BAS-FM.

pack:   python -m basfm.data pack data/dcgym_v0/train data/packed_v0/train
stats:  python -m basfm.data stats data/packed_v0/train
"""
from __future__ import annotations

import glob
import json
import os
import sys

import numpy as np

# ---- channel roles (v0 schema; one fixed plant topology, so the channel list is fixed)
EXO = ["oa_tdb", "oa_twb", "oa_rh", "h1_it_util", "h2_it_util"]          # known in advance (forecast / IT plan)
ACT = ["chw_sp", "cw_sp", "h1_sat_sp", "h2_sat_sp"]                      # supervisory setpoints actually applied
STATE = ["h1_it_power", "h1_itfan_power", "h1_ups_loss", "h1_ite_inlet_t", "h1_return_t", "h1_sat", "h1_fan_power",
         "h1_airflow", "h1_coil_load", "h1_coil_chw_flow",
         "h2_it_power", "h2_itfan_power", "h2_ups_loss", "h2_ite_inlet_t", "h2_return_t", "h2_sat", "h2_fan_power",
         "h2_airflow", "h2_coil_load", "h2_coil_chw_flow",
         "chw_supply_t", "chw_return_t", "chw_flow", "chw_pump_power", "cw_supply_t", "cw_return_t", "cw_flow",
         "cw_pump_power", "tower_fan_power", "tower_fan_speed", "tower_cells_on", "tower_heat", "tower_makeup",
         "tower_evap", "tower_blowdown"] + [f"ch{k}_{v}" for k in (1, 2, 3) for v in
                                             ("power", "plr", "evap_q", "chw_out_t", "cw_in_t", "cw_out_t")]
CHANNELS = EXO + ACT + STATE
ROLE = np.array([0] * len(EXO) + [1] * len(ACT) + [2] * len(STATE), dtype=np.int64)
FAULT_TYPES = ["none", "chiller_fouling", "tower_fouling", "chw_sensor_offset", "cw_sensor_offset", "sat_sensor_offset",
               "chiller_trip", "crah_fan_degrade", "chw_pump_stuck", "it_recirc_increase"]


UNIT_SCALE = np.array([1e-3 if (c.endswith(("_power", "_loss", "_load", "_heat", "_evap_q"))) else
                       1e3 if c in ("tower_makeup", "tower_evap", "tower_blowdown") else 1.0 for c in CHANNELS], np.float32)


def channel_meta(points):
    """Per-channel categorical ids: brick class, equipment class, equipment instance, unit."""
    out = []
    for c in CHANNELS:
        if c in ("h1_it_util", "h2_it_util"):
            out.append(("Load_Command", "Equipment", f"DataHall{c[1]}_ITE", "-"))
        else:
            p = points[c]
            out.append((p["brick"], None, p["equip"], p["unit"]))
    return out


def _pack_one(args):
    f, dst = args
    import pandas as pd
    m = json.load(open(f))
    name = os.path.basename(f)[:-5]
    if m["steps"] != m["expected_steps"]:
        return None
    out = os.path.join(dst, name + ".npy")
    if not os.path.exists(os.path.join(dst, name + ".fault.npy")):
        df = pd.read_parquet(f[:-5] + ".parquet")
        x = df[CHANNELS].to_numpy(np.float32, copy=True)
        x *= UNIT_SCALE[None, :]                          # W -> kW, m3/s -> L/s
        np.save(out, x)
        lab = np.zeros(len(df), np.int8)
        for i, fl in enumerate(m["design"]["faults"]):
            on = df[f"fault{i}"].to_numpy() != 0
            lab[on & (lab == 0)] = FAULT_TYPES.index(fl["name"])
        np.save(os.path.join(dst, name + ".fault.npy"), lab)
    d = m["design"]
    return dict(name=name, seed=m["seed"], site=d["site"], plant=d["plant"], steps=m["steps"],
                trace=m["trace_family"], faults=[dict(name=fl["name"], sev=fl["severity"], start=fl["start_day"],
                                                      end=fl["end_day"], target=fl["target"]) for fl in d["faults"]],
                kpi=m["kpi"], design={k: d[k] for k in ("it_w_per_m2", "t_supply", "t_chw", "approach", "tower_cells", "coc")})


def pack(src, dst, workers=32):
    from multiprocessing import Pool
    os.makedirs(dst, exist_ok=True)
    files = sorted(f for f in glob.glob(os.path.join(src, "*.json")) if os.path.basename(f) != "summary.json")
    with Pool(workers) as p:
        index = [r for r in p.imap(_pack_one, [(f, dst) for f in files], chunksize=8) if r]
    json.dump(dict(channels=CHANNELS, role=ROLE.tolist(), fault_types=FAULT_TYPES, episodes=index,
                   meta=channel_meta(json.load(open(files[0]))["points"])), open(os.path.join(dst, "index.json"), "w"))
    print(f"packed {len(index)} episodes -> {dst}")


def type_key(c):
    """Point type shared across instances: h1_/h2_ -> h_, ch1_/ch2_/ch3_ -> ch_."""
    import re
    return re.sub(r"^ch\d_", "ch_", re.sub(r"^h\d_", "h_", c))


def stats(dst, n=300):
    idx = json.load(open(os.path.join(dst, "index.json")))
    rng = np.random.default_rng(0)
    eps = rng.choice(len(idx["episodes"]), min(n, len(idx["episodes"])), replace=False)
    xs = [np.load(os.path.join(dst, idx["episodes"][i]["name"] + ".npy"), mmap_mode="r")[::7].astype(np.float32) for i in eps]
    x = np.concatenate(xs)
    keys = [type_key(c) for c in CHANNELS]
    med = np.zeros(len(CHANNELS), np.float32); scale = np.ones(len(CHANNELS), np.float32)
    for k in set(keys):
        cols = [i for i, kk in enumerate(keys) if kk == k]
        v = x[:, cols]
        if k.startswith("ch_") and k not in ("ch_chw_out_t", "ch_cw_in_t", "ch_cw_out_t"):
            v = v[v > 1e-6]                       # running chillers only
        v = v[np.isfinite(v)]
        q5, q50, q95 = np.percentile(v, [5, 50, 95])
        med[cols], scale[cols] = q50, max((q95 - q5) / 2, 1e-2)
    json.dump(dict(center=med.tolist(), scale=scale.tolist()), open(os.path.join(dst, "stats.json"), "w"))
    for c, m_, s_ in zip(CHANNELS, med, scale):
        print(f"{c:18s} center {m_:12.3f} scale {s_:12.3f}")


class WindowSampler:
    """Random windows (context + horizon) from packed episodes, with random channel subsets.

    Returns float32 arrays already normalised with the dataset stats (NaN = missing)."""

    def __init__(self, dst, ctx=432, hor=144, stats_dir=None, episodes=None, seed=0):
        self.dst = dst
        self.idx = json.load(open(os.path.join(dst, "index.json")))
        st = json.load(open(os.path.join(stats_dir or dst, "stats.json")))
        self.center = np.array(st["center"], np.float32)
        self.scale = np.array(st["scale"], np.float32)
        self.eps = episodes if episodes is not None else self.idx["episodes"]
        self.ctx, self.hor = ctx, hor
        self.rng = np.random.default_rng(seed)
        self._mm = {}

    def arr(self, name):
        if name not in self._mm:
            self._mm[name] = (np.load(os.path.join(self.dst, name + ".npy"), mmap_mode="r"),
                              np.load(os.path.join(self.dst, name + ".fault.npy"), mmap_mode="r"))
        return self._mm[name]

    def window(self, e=None, t0=None):
        e = self.eps[self.rng.integers(len(self.eps))] if e is None else e
        x, lab = self.arr(e["name"])
        L = self.ctx + self.hor
        t0 = self.rng.integers(0, x.shape[0] - L) if t0 is None else t0
        w = (np.asarray(x[t0:t0 + L], np.float32) - self.center) / self.scale
        return w, np.asarray(lab[t0:t0 + L]), e


if __name__ == "__main__":
    if sys.argv[1] == "pack":
        pack(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "stats":
        stats(sys.argv[2])
