"""CHIEF L5 episode generator (spec only, deterministic from the generator seed).

    python tasks.py --n 2000 --seed 0 --out /path/episodes.jsonl

An episode spec = building + scenario base (realism, point tiers, control profile) + simulation seed + at most one
injected fault/event (type, target, params, profile, onset) + decision time t_d + trigger type + evaluation horizon
+ ground-truth label + train/test split. Splits: test if the episode seed falls in the test hash bucket (20 %) OR
the (fault type, building) pair is in HELDOUT_COMBOS.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
from taxonomy import CLASS_FAMILY, SLOW_TYPES, TYPE_TO_CLASS, WO_POLICY  # noqa: E402

BUILDINGS = {   # name -> (dir, sampling weight). secondary_school excluded: its no-fault baseline is uncomfortable.
    "large_office": (str(common.BUILDING), 0.5),
    "large_office_tampa": (str(HERE / "buildings" / "large_office_tampa"), 0.3),
    "medium_office": (str(HERE / "buildings" / "medium_office"), 0.2),
}
HELDOUT_COMBOS = {("oa_damper_stuck", "large_office_tampa"), ("reheat_valve_stuck_open", "large_office"),
                  ("pid_mistuning", "medium_office"), ("chiller_fouling", "large_office_tampa"),
                  ("sensor_stuck", "large_office_tampa"), ("window_open", "medium_office")}
YEAR = 2023
SAMPLER_VERSION = 2
SEASON_RANGES = {"summer": [(6, 12, 8, 31)], "winter": [(1, 9, 2, 28), (12, 4, 12, 20)],
                 "peak_summer": [(7, 1, 8, 31)], "deep_winter": [(1, 9, 2, 17)],
                 "shoulder": [(4, 3, 5, 31), (9, 18, 10, 31)]}
LEVELS = ["subtle", "moderate", "severe"]
LEVEL_P = [0.2, 0.35, 0.45]      # v2: fewer subtle faults (v1: 0.3/0.4/0.3)

ALL = ["summer", "winter", "shoulder"]
# per type: seasons, decision hours, trigger preferences, onset lead (h before t_d), horizon (h)
D = dict(seasons=ALL, hours=(9, 16), triggers=["alarm", "complaint", "morning_review"], lead=(1, 6), horizon=4)
DAY8 = dict(hours=(8, 12), horizon=8)     # v2: daytime faults decided in the morning, 8 h horizon
COLD = dict(seasons=["deep_winter"], hours=(6, 9), horizon=8, buildings=["large_office", "medium_office"])
TYPES: dict[str, dict] = {
    "sensor_bias": DAY8, "sensor_gain": DAY8, "sensor_stuck": DAY8, "sensor_dropout": DAY8, "sensor_noise": DAY8,
    "sensor_spikes": DAY8, "sensor_override": DAY8,
    "sensor_drift": dict(lead=(48, 144), horizon=24),
    "vav_damper_stuck": dict(DAY8, seasons=["peak_summer", "summer", "deep_winter"]),
    "oa_damper_stuck": dict(DAY8, seasons=["peak_summer", "deep_winter", "shoulder"]),
    "reheat_valve_stuck_closed": COLD,
    "reheat_valve_stuck_open": dict(DAY8, seasons=["summer", "shoulder"]),
    "cooling_coil_valve_stuck_closed": dict(DAY8, seasons=["summer"]),
    "heating_coil_valve_stuck_closed": COLD,
    "supply_fan_failure": dict(DAY8, lead=(0.5, 3)),
    "chiller_fouling": dict(seasons=["peak_summer"], hours=(9, 13), lead=(48, 144), horizon=24,
                            triggers=["energy", "alarm", "morning_review"]),
    "tower_fouling": dict(seasons=["peak_summer"], hours=(9, 13), lead=(48, 144), horizon=24,
                          triggers=["energy", "alarm", "morning_review"]),
    "boiler_fouling": dict(COLD, lead=(48, 144), horizon=24, triggers=["energy", "alarm", "morning_review"]),
    "filter_fouling": dict(lead=(48, 144), horizon=24, triggers=["alarm", "energy", "morning_review"]),
    "filter_bypass": dict(lead=(24, 72), triggers=["morning_review", "alarm"]),
    "fan_degradation": dict(lead=(48, 144), horizon=24, triggers=["alarm", "energy", "morning_review"]),
    "equipment_trip": dict(DAY8, lead=(0.25, 2), triggers=["alarm", "complaint"]),
    "schedule_error_always_on": dict(hours=(1, 4), triggers=["energy"], lead=(1, 4), horizon=4),
    "schedule_error_off": dict(hours=(7, 10), triggers=["complaint", "alarm", "morning_review"]),
    "pid_mistuning": DAY8,
    "controller_frozen": dict(DAY8, lead=(1, 4)),
    "economizer_disabled": dict(seasons=["shoulder"], hours=(9, 12), horizon=8, triggers=["energy", "morning_review"]),
    "economizer_always_on": dict(seasons=["peak_summer"], hours=(10, 13), horizon=8,
                                 triggers=["energy", "complaint", "alarm"]),
    "sat_reset_disabled": dict(seasons=["winter", "shoulder"], triggers=["energy", "morning_review"], g36=True),
    "setpoint_override": dict(lead=(1, 24), horizon=12, triggers=["complaint", "energy", "morning_review"]),
    "comm_loss": dict(DAY8, lead=(0.5, 3), triggers=["morning_review", "complaint", "alarm"]),
    "historian_outage": dict(lead=(6, 24), triggers=["morning_review"]),
    # events
    "occupancy_surge": dict(lead=(0.5, 2), triggers=["complaint", "alarm"]),
    "meeting": dict(lead=(0.5, 2), triggers=["complaint", "alarm"]),
    "holiday": dict(hours=(9, 11), lead=(8, 10), triggers=["energy", "morning_review"]),
    "weather_change": dict(seasons=["summer", "winter"], lead=(6, 24), triggers=["complaint", "energy", "morning_review"]),
    "window_open": dict(seasons=["winter"], lead=(0.5, 3), triggers=["complaint", "alarm"]),
    "plug_load_change": dict(lead=(1, 6), triggers=["complaint", "energy"]),
    "lighting_change": dict(hours=(1, 4), lead=(1, 3), triggers=["energy"]),
    "outdoor_co2_change": dict(lead=(1, 4), triggers=["alarm", "morning_review"]),
    "wildfire_smoke": dict(seasons=["summer"], lead=(1, 4), triggers=["alarm"]),
    "indoor_pollutant_source": dict(lead=(0.5, 2), triggers=["alarm", "complaint"]),
    "demand_response": dict(hours=(13, 15), lead=(0.0833, 0.0834), triggers=["dr_notice"], duration_h=3),
    "price_spike": dict(hours=(13, 16), lead=(0.0833, 0.0834), triggers=["price_notice"], duration_h=4),
}
EVENT_TYPES = [t for t in TYPES if CLASS_FAMILY[TYPE_TO_CLASS[t]] == "event"]
FAULT_TYPES = [t for t in TYPES if t not in EVENT_TYPES]
MIX = {"fault": 0.7, "event": 0.2, "none": 0.1}


def _cfg(t):
    c = dict(D)
    c.update(TYPES.get(t, {}))
    return c


@lru_cache(maxsize=None)
def _catalog(bname):
    from virtualbas.core import Building
    b = Building(BUILDINGS[bname][0])
    return b


def _sensor_targets(b) -> dict[str, list[str]]:
    """Control-relevant standard-tier sensors by physical kind."""
    cat = b.catalog
    out = {"temp": [], "flow": [], "ppm": [], "pa": []}
    for p in cat.points.values():
        if p.kind != "sensor" or p.tier != "standard":
            continue
        name = p.id.split("/", 1)[1]
        if name in ("ZN-T", "SA-T", "MA-T", "RA-T", "CHW-ST", "HW-ST", "OA-T"):
            out["temp"].append(p.id)
        elif name in ("DA-F", "SA-F"):
            out["flow"].append(p.id)
        elif name in ("ZN-CO2",):
            out["ppm"].append(p.id)
        elif name in ("DSP",):
            out["pa"].append(p.id)
    return {k: sorted(v) for k, v in out.items()}


SENSOR_KINDS = {"sensor_bias": ["temp", "ppm", "pa"], "sensor_drift": ["temp"], "sensor_gain": ["flow", "temp"],
                "sensor_stuck": ["temp", "flow", "ppm"], "sensor_dropout": ["temp", "flow", "ppm"],
                "sensor_noise": ["temp", "ppm"], "sensor_spikes": ["temp", "ppm"], "sensor_override": ["temp"]}


def _targets(t: str, b) -> list[str]:
    cat = b.catalog
    eq = cat.equipment
    ahus = [e.id for e in cat.equipment_of_type("AHU")]
    vavs = [e.id for e in cat.equipment_of_type("VAV")]
    zones = sorted(b.manifest.topo.zones[z].name for z in cat.zone_of_equip.values()) if cat.zone_of_equip else []
    if t.startswith("sensor_"):
        st = _sensor_targets(b)
        return sorted({p for k in SENSOR_KINDS[t] for p in st[k]})
    if t in ("vav_damper_stuck", "comm_loss", "controller_frozen"):
        return vavs + (ahus if t != "vav_damper_stuck" else [])
    if t in ("reheat_valve_stuck_closed", "reheat_valve_stuck_open"):
        return [v for v in vavs if eq[v].meta.get("reheat_max_water_m3s")]
    if t == "cooling_coil_valve_stuck_closed":
        return [a for a in ahus if eq[a].meta.get("cc_design_water_m3s")]
    if t == "heating_coil_valve_stuck_closed":
        return [a for a in ahus if eq[a].meta.get("hc_design_water_m3s")]
    if t == "pid_mistuning":
        return vavs + ahus
    if t in ("chiller_fouling", "boiler_fouling", "tower_fouling"):
        typ = {"chiller_fouling": "Chiller", "boiler_fouling": "Boiler", "tower_fouling": "CoolingTower"}[t]
        return [e.id for e in cat.equipment_of_type(typ)
                if e.meta.get("fouling_fault") and e.meta["fouling_fault"] in b.manifest.faults]
    if t == "equipment_trip":
        return [e.id for e in eq.values() if e.type in ("Chiller", "Boiler", "CoolingTower", "Pump")]
    if t in ("oa_damper_stuck", "supply_fan_failure", "filter_fouling", "filter_bypass", "fan_degradation",
             "schedule_error_always_on", "schedule_error_off", "economizer_disabled", "economizer_always_on",
             "sat_reset_disabled"):
        return [a for a in ahus if eq[a].meta.get("design_flow_m3s", 0) > 0]
    if t == "setpoint_override":
        return sorted(cat.zone_of_equip)
    if t in ("occupancy_surge", "meeting", "window_open", "plug_load_change", "indoor_pollutant_source"):
        return [z for z in zones if not z.lower().startswith(("plenum", "basement"))]
    return ["building"]


def _season_for(t, b_name):
    return _cfg(t)["seasons"]


def _equip_label(b, t, target):
    cat = b.catalog
    if target in cat.points:
        return cat.points[target].equip
    if target in cat.equipment:
        return target
    if target == "building":
        return "building"
    for eid, z in cat.zone_of_equip.items():
        if z == target:
            return eid
    return target


BAD_SIGN = {  # sign of a sensor error that hurts comfort/capacity: (cooling season, heating season)
    "ZN-T": (-1, 1), "SA-T": (-1, 1), "CHW-ST": (-1, -1), "HW-ST": (1, 1), "DA-F": (1, -1)}


def _params(t, level, target, rng, b, season="summer"):
    k = LEVELS.index(level)
    sgn = float(rng.choice([-1.0, 1.0]))
    nm = target.split("/", 1)[1] if "/" in target else ""
    if nm in BAD_SIGN and rng.random() < 0.75:       # v2: mostly the comfort-relevant direction
        sgn = float(BAD_SIGN[nm][1 if "winter" in season else 0])
    pick = lambda xs: xs[k]  # noqa: E731
    unit = b.catalog.points[target].unit if target in b.catalog.points else ""
    if t == "sensor_bias":
        scale = {"degC": [0.7, 1.5, 3.0], "ppm": [100, 250, 500], "Pa": [30, 60, 120]}.get(unit, [0.7, 1.5, 3.0])
        return {"bias": sgn * pick(scale)}
    if t == "sensor_drift":
        return {"rate_per_day": sgn * pick([0.2, 0.5, 1.0]), "max_abs": 4.0}
    if t == "sensor_gain":
        return {"gain": sgn * pick([0.1, 0.2, 0.35] if unit != "degC" else [0.04, 0.08, 0.15])}
    if t == "sensor_noise":
        return {"std": pick([0.5, 1.0, 2.0] if unit == "degC" else [40, 80, 150])}
    if t == "sensor_spikes":
        return {"prob": pick([0.02, 0.05, 0.1]), "std": pick([2, 4, 8] if unit == "degC" else [200, 400, 800])}
    if t == "sensor_dropout":
        return {"prob": pick([0.7, 1.0, 1.0])}
    if t == "sensor_stuck":
        return {}
    if t == "sensor_override":
        nm = target.split("/", 1)[1]
        base = {"ZN-T": 22.5, "SA-T": 13.0, "MA-T": 16.0, "RA-T": 23.0, "CHW-ST": 6.7, "HW-ST": 80.0, "OA-T": 15.0}.get(nm, 20.0)
        return {"value": base + sgn * pick([1.0, 2.5, 5.0])}
    if t == "vav_damper_stuck":
        return {"position": float(rng.choice([[40, 60], [15, 85], [0, 100]][k]))}
    if t == "oa_damper_stuck":
        return {"position": float(rng.choice([[30, 50], [0, 80], [0, 100]][k]))}
    if t == "chiller_fouling":
        return {"ratio": pick([0.7, 0.5, 0.35])}
    if t == "boiler_fouling":
        return {"ratio": pick([0.7, 0.5, 0.35])}
    if t == "tower_fouling":
        return {"ratio": pick([0.6, 0.4, 0.25])}
    if t == "filter_fouling":
        return {"dp_add": pick([100, 200, 350])}
    if t == "filter_bypass":
        return {"bypass": pick([0.3, 0.6, 0.9])}
    if t == "fan_degradation":
        return {"loss": pick([0.1, 0.2, 0.35])}
    if t == "pid_mistuning":
        return {"multiplier": pick([3.0, 6.0, 12.0])}
    if t == "sat_reset_disabled":
        return {"setpoint": 12.8}
    if t == "setpoint_override":
        return {"delta": sgn * pick([1.0, 2.0, 3.0])}
    if t == "occupancy_surge":
        return {"multiplier": pick([1.5, 2.0, 2.5])}
    if t == "meeting":
        return {"people": pick([15, 30, 60])}
    if t == "weather_change":
        return {"delta_t": pick([3.0, 5.0, 8.0]) * (1 if rng.random() < 0.5 else 1), "delta_rh": 0.0, "solar_mult": 1.0}
    if t == "window_open":
        return {"ach": pick([1.0, 2.0, 4.0])}
    if t == "plug_load_change":
        return {"multiplier": pick([1.5, 2.5, 4.0])}
    if t == "lighting_change":
        return {"multiplier": pick([1.3, 1.6, 2.0])}
    if t == "outdoor_co2_change":
        return {"delta_ppm": pick([150, 300, 500])}
    if t == "wildfire_smoke":
        return {"pm25_add": pick([60, 120, 250])}
    if t == "indoor_pollutant_source":
        return {"tvoc_mg_h": pick([200, 500, 1200]), "pm25_mg_h": pick([2, 5, 15]), "pm10_mg_h": pick([3, 8, 20])}
    if t == "demand_response":
        return {"shed_kw": pick([100, 250, 500])}
    if t == "price_spike":
        return {"multiplier": pick([3.0, 5.0, 10.0]), "carbon_add": 0.2}
    return {}


def _day(rng, season):
    rngs = SEASON_RANGES[season]
    m1, d1, m2, d2 = rngs[int(rng.integers(len(rngs)))]
    a, b = dt.date(YEAR, m1, d1), dt.date(YEAR, m2, d2)
    for _ in range(100):
        day = a + dt.timedelta(days=int(rng.integers((b - a).days + 1)))
        if day.weekday() in (1, 2, 3, 4):     # Tue-Fri: "same time yesterday" is a working day
            return day
    return day


def _split(ep_seed: int, ftype, bname) -> str:
    if (ftype, bname) in HELDOUT_COMBOS:
        return "test"
    h = int(hashlib.sha1(f"chief-l5-{ep_seed}".encode()).hexdigest(), 16)
    return "test" if h % 5 == 0 else "train"


def make_episode(gen_seed: int, i: int) -> dict:
    rng = np.random.default_rng([gen_seed, i])
    kind = rng.choice(list(MIX), p=list(MIX.values()))
    for _ in range(50):
        if kind == "fault":
            ftype = str(rng.choice(FAULT_TYPES))
        elif kind == "event":
            ftype = str(rng.choice(EVENT_TYPES))
        else:
            ftype = None
        bnames = list((_cfg(ftype).get("buildings") if ftype else None) or BUILDINGS)
        bw = np.array([BUILDINGS[b][1] for b in bnames])
        bname = str(rng.choice(bnames, p=bw / bw.sum()))
        b = _catalog(bname)
        targets = _targets(ftype, b) if ftype else ["building"]
        if targets:
            break
    cfg = _cfg(ftype) if ftype else dict(D, triggers=["complaint", "morning_review", "alarm"])
    season = str(rng.choice(cfg["seasons"]))
    day = _day(rng, season)
    trig = str(rng.choice(cfg["triggers"]))
    if trig == "morning_review":
        hour, minute = 8, 0
    else:
        lo, hi = cfg["hours"]
        hour, minute = int(rng.integers(lo, hi + 1)), int(rng.choice([0, 15, 30, 45]))
    t_d = dt.datetime(YEAR, day.month, day.day, hour, minute)
    level = str(rng.choice(LEVELS, p=LEVEL_P))
    ep_seed = int(rng.integers(1, 2**31 - 1))
    fault = None
    label_equip = None
    if ftype:
        if ftype.startswith("sensor_"):        # v2: favour sensors that close control loops
            wts = np.array([3.0 if t.split("/", 1)[1] in ("ZN-T", "SA-T", "CHW-ST", "HW-ST", "DA-F") else 1.0
                            for t in targets])
            target = str(rng.choice(targets, p=wts / wts.sum()))
        else:
            target = str(rng.choice(targets))
        lo, hi = cfg["lead"]
        lead_h = float(rng.uniform(lo, hi))
        if ftype in ("schedule_error_off", "holiday"):
            onset = dt.datetime.combine(day, dt.time(0, 0))
        else:
            onset = t_d - dt.timedelta(minutes=5 * max(1, round(lead_h * 12)))
        fault = {"type": ftype, "target": target, "params": _params(ftype, level, target, rng, b, season),
                 "start": onset.isoformat(), "profile": "step"}
        if ftype in SLOW_TYPES - {"sensor_drift"}:
            fault.update(profile="ramp", ramp_s=(t_d - onset).total_seconds())
        if cfg.get("duration_h"):
            fault["end"] = (onset + dt.timedelta(hours=cfg["duration_h"])).isoformat()
        label_equip = _equip_label(b, ftype, target)
    onset_dt = dt.datetime.fromisoformat(fault["start"]) if fault else t_d
    start = (min(onset_dt, t_d) - dt.timedelta(days=1)).date()
    scenario = {"start": start.isoformat(), "realism": float(rng.choice([1.0, 1.0, 1.0, 0.5])),
                "occupancy": {"stochastic": True},
                "point_tiers": ["standard"] if rng.random() < 0.5 else ["standard", "advanced"],
                "control": {"profile": "g36" if (cfg.get("g36") or rng.random() < 0.15) else "baseline"}}
    cls = TYPE_TO_CLASS[ftype]
    complaint = None
    if trig == "complaint" and ftype is None:      # fabricated mild preference complaint (nuisance)
        zone = str(rng.choice(sorted(b.catalog.zone_of_equip)))
        complaint = {"zone": zone, "direction": str(rng.choice(["hot", "cold"])), "nuisance": True}
    return {
        "id": f"l5v{SAMPLER_VERSION}-{gen_seed}-{i:06d}", "sampler": SAMPLER_VERSION, "split": _split(ep_seed, ftype, bname), "building": bname,
        "seed": ep_seed, "season": season, "severity": level if ftype else None, "scenario": scenario,
        "fault": fault, "t_decision": t_d.isoformat(),
        "trigger": {"type": trig, **({"complaint": complaint} if complaint else {})},
        "horizon_h": cfg["horizon"] if ftype else 4, "tech_delay_h": 2.0,
        "label": {"type": ftype, "class": cls, "family": CLASS_FAMILY[cls], "equipment": label_equip,
                  "target": fault["target"] if fault else None, "wo_policy": WO_POLICY[ftype]},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pool", action="store_true", help="probe + filter until --n-train/--n-test usable specs")
    ap.add_argument("--n-train", type=int, default=3000)
    ap.add_argument("--n-test", type=int, default=600)
    ap.add_argument("--cache", default=None, help="probe cache JSONL (resumable)")
    ap.add_argument("--parallel", type=int, default=14)
    a = ap.parse_args()
    if a.pool:
        build_pool(a.seed, a.cache or a.out + ".probe_cache.jsonl", a.out, a.n_train, a.n_test, a.parallel,
                   log=lambda m: print(m, flush=True))
        return
    from collections import Counter
    eps = [make_episode(a.seed, i) for i in range(a.n)]
    Path(a.out).write_text("\n".join(json.dumps(e) for e in eps) + "\n")
    print(Counter(e["split"] for e in eps), Counter(e["building"] for e in eps))
    print(Counter(e["label"]["family"] for e in eps))
    print("types covered:", len({e["label"]["type"] for e in eps}))



# ============================================================================= observability / outcome probe
INFORMATIVE_DH = 1.0          # no-action vs repair discomfort gap (K*h + 0.5*CO2/PM zone-h) that counts as informative
INFORMATIVE_E = 0.03          # or a >= 3 % whole-building energy gap
INFORMATIVE_HVAC = 0.05       # or a >= 5 % HVAC energy gap
KEEP_UNINFORMATIVE = 0.6      # pool: keep this share of fault episodes whose outcome gap is not informative


def _disc(m):
    return m["comfort_dh"] + 0.5 * m["co2_zone_h"] + 0.5 * m["pm25_zone_h"]


def _gaps(m0, mo):
    e0, eo = m0["elec_kwh"] + m0["gas_kwh"], mo["elec_kwh"] + mo["gas_kwh"]
    g = {"disc_gap": _disc(m0) - _disc(mo), "energy_gap_frac": (e0 - eo) / max(e0, 1e-6),
         "peak_gap_frac": (m0["peak_kw"] - mo["peak_kw"]) / max(m0["peak_kw"], 1e-6)}
    if "hvac_kwh" in m0:
        g["hvac_gap_frac"] = (m0["hvac_kwh"] - mo["hvac_kwh"]) / max(m0["hvac_kwh"], 1e-6)
    g["informative"] = bool(g["disc_gap"] >= INFORMATIVE_DH or abs(g["energy_gap_frac"]) >= INFORMATIVE_E
                            or abs(g.get("hvac_gap_frac", 0.0)) >= INFORMATIVE_HVAC)
    return g


def probe(spec: dict, extra_h=None, fork: int = 2) -> dict:
    """Simulate the prefix once (+ no-fault reference) and the no-action / oracle-repair branches."""
    import time as _t
    from env import Episode
    t0 = _t.time()
    ep = Episode(spec, fork_concurrency=fork)
    try:
        info = ep.wait_ready()
        lab = ep.labels()
        out = {"id": spec["id"], "affected": lab["affected"], "n_affected": len(lab["affected"]),
               "trigger_type": info["trigger"]["type"], "prefix_s": _t.time() - t0}
        if spec.get("fault"):
            br = [{"key": "none", "ops": [], "repair_delay_s": None}, {"key": "oracle", "ops": [], "repair_delay_s": 0.0}]
            res = ep.evaluate(br, spec["horizon_h"], extra_h)["branches"]
            m0, mo = res["none"], res["oracle"]
            if "error" in m0 or "error" in mo:
                out["error"] = m0.get("error") or mo.get("error")
            else:
                out["gap"] = _gaps(m0, mo)
                if extra_h:
                    out["gap_by_h"] = {h: _gaps(m0["by_horizon"][h], mo["by_horizon"][h]) for h in m0["by_horizon"]}
    except Exception as e:  # noqa: BLE001
        out = {"id": spec["id"], "error": repr(e)}
    finally:
        ep.close()
    out["total_s"] = _t.time() - t0
    return out


FIELD_REPORT = {   # trigger text for faults not observable from the BAS points of the scenario
    "sensor": "Operator note: the readings of {eq} look slightly off compared with a handheld meter.",
    "actuator": "Maintenance walk-through: {eq} sounds/behaves unusual (actuator does not seem to follow commands).",
    "equipment": "Maintenance walk-through: {eq} looks dirty/worn and is making more noise than usual.",
    "control": "Controls contractor note: the program of {eq} was edited last week, please check it is running right.",
    "network": "IT note: the BAS server logged network errors related to {eq}.",
    "event": "Facilities note: something unusual reported around {eq}.",
}


def run_probes(specs, cache_path, parallel=14, fork=1, extra_h=None, log=print):
    """Probe specs not yet in the cache (resumable JSONL)."""
    from concurrent.futures import ThreadPoolExecutor
    import time as _t
    cache_path = Path(cache_path)
    done = set()
    if cache_path.exists():
        for x in cache_path.read_text().splitlines():
            if x.strip():
                done.add(json.loads(x)["id"])
    todo = [s for s in specs if s["id"] not in done]
    t0 = _t.time()
    n = 0
    with open(cache_path, "a") as f, ThreadPoolExecutor(parallel) as ex:
        for r in ex.map(lambda s: probe(s, extra_h, fork), todo):
            f.write(json.dumps(r) + "\n")
            f.flush()
            n += 1
            if n % 20 == 0:
                log(f"probed {n}/{len(todo)} in {_t.time() - t0:.0f} s ({3600 * n / (_t.time() - t0):.0f}/h)")
    return n


def load_cache(path):
    out = {}
    if Path(path).exists():
        for x in Path(path).read_text().splitlines():
            if x.strip():
                r = json.loads(x)
                out[r["id"]] = r
    return out


def finalize(spec, pr, rng):
    """Attach probe results; return (spec, status) with status in usable | inspection | drop."""
    s = json.loads(json.dumps(spec))
    fam = s["label"]["family"]
    s["affected"] = pr.get("affected", {}) if pr else {}
    if pr and "gap" in pr:
        s["outcome_gap"] = pr["gap"]
    if pr and "error" in pr:
        return s, "drop"
    if fam not in ("none", "event") and pr and "gap" in pr and not pr["gap"]["informative"] \
            and rng.random() > KEEP_UNINFORMATIVE:
        return s, "drop"
    fam = s["label"]["family"]
    if fam == "none" or s["affected"]:
        s["label"]["observable"] = True
        return s, "usable"
    s["label"]["observable"] = False
    if fam == "event" or rng.random() > 0.08:      # keep ~8 % of unobservable faults as inspection episodes
        return s, "drop"
    eq = s["label"]["equipment"] or "building"
    s["trigger"] = {"type": "field_report", "text": FIELD_REPORT[fam].format(eq=s["label"]["target"] or eq)}
    s["label"]["wo_policy"] = "required"
    return s, "inspection"


def build_pool(gen_seed, cache, out, n_train, n_test, parallel=14, fork=1, chunk=600, start=0, log=print):
    rng = np.random.default_rng([gen_seed, 99])
    pool = {"train": [], "test": []}
    i = start
    stats = {"usable": 0, "inspection": 0, "drop": 0, "probed": 0}
    while len(pool["train"]) < n_train or len(pool["test"]) < n_test:
        rem = max(0, n_train - len(pool["train"])) + max(0, n_test - len(pool["test"]))
        c_n = int(min(chunk, max(15, 1.6 * rem)))
        specs = [make_episode(gen_seed, k) for k in range(i, i + c_n)]
        i += c_n
        specs = [s for s in specs if len(pool[s["split"]]) < (n_train if s["split"] == "train" else n_test)]
        need = [s for s in specs if s["label"]["family"] != "none"]
        stats["probed"] += run_probes(need, cache, parallel, fork, log=log)
        c = load_cache(cache)
        for s in specs:
            lim = n_train if s["split"] == "train" else n_test
            if len(pool[s["split"]]) >= lim:
                continue
            s2, st = finalize(s, c.get(s["id"]), rng)
            stats[st] += 1
            if st != "drop":
                pool[s["split"]].append(s2)
        log(f"pool: train {len(pool['train'])}/{n_train} test {len(pool['test'])}/{n_test} stats {stats}")
        with open(out, "w") as f:
            for sp in ("train", "test"):
                for s in pool[sp]:
                    f.write(json.dumps(s) + "\n")
    return pool, stats


if __name__ == "__main__":
    main()
