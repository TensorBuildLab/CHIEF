"""CHIEF L5 reward components (all outcome terms from EnergyPlus truth with a fixed comfort band).

compute_reward() returns every component separately plus ``total`` with DEFAULT_WEIGHTS (re-weight freely).
"""
from __future__ import annotations

import math

from taxonomy import CLASS_FAMILY

DEFAULT_WEIGHTS = {"diag_equipment": 1.0, "diag_class": 1.0, "evidence": 0.5, "outcome": 1.0, "energy": 1.0,
                   "safety": 1.0, "economy": 1.0, "no_action_bonus": 1.0, "work_order": 1.0, "dangling": 1.0,
                   "dr": 1.0, "protocol": 1.0, "energy_outcome": 0.5}
RESPOND_TYPES = {"demand_response", "price_spike", "wildfire_smoke"}
GAP_MIN = 1.0           # discomfort units (K*h + 0.5*zone-h CO2>1000 + 0.5*zone-h PM2.5>35) used as normaliser floor


def _catalog(bname):
    from tasks import _catalog as c
    return c(bname).catalog


def equip_score(answer: str | None, label: dict, building: str) -> float:
    """1 = exact (equipment, the faulty point, or a VAV <-> its zone), 0.5 = related (same AHU system / parent),
    0 otherwise."""
    if not answer:
        return 0.0
    eq, tgt = label.get("equipment"), label.get("target")
    if eq in (None, "building"):
        return 1.0 if answer in ("building", eq) else 0.0
    if answer in (eq, tgt):
        return 1.0
    cat = _catalog(building)
    ans = cat.points[answer].equip if answer in cat.points else answer
    if ans == eq:
        return 1.0

    def zone_of(x):
        e = cat.equipment.get(x)
        if e is None:
            return None
        if e.type == "VAV":
            return e.meta.get("zone_equip")
        return x if e.type == "Zone" else None
    if zone_of(ans) is not None and zone_of(ans) == zone_of(eq):
        return 1.0

    def system(x):
        e = cat.equipment.get(x)
        if e is None:
            return None
        if e.type == "AHU":
            return x
        if e.type == "VAV":
            return e.parent
        if e.type == "Zone":
            v = cat.equipment.get(e.parent) if e.parent else None
            return v.parent if v is not None else None
        if e.type in ("Chiller", "Boiler", "CoolingTower", "Pump", "PlantLoop"):
            return "plant"
        return None
    s1, s2 = system(ans), system(eq)
    return 0.5 if s1 is not None and s1 == s2 else 0.0


def class_score(answer: str | None, label_class: str) -> float:
    if not answer:
        return 0.0
    if answer == label_class:
        return 1.0
    fa, fl = CLASS_FAMILY.get(answer), CLASS_FAMILY.get(label_class)
    if fa == fl and fl not in ("none",):
        return 0.5
    return 0.0


def wo_matches(wo: dict, label: dict, spec: dict) -> bool:
    if not label.get("type") or label.get("family") == "none":
        return False
    if equip_score(wo.get("equipment"), label, spec["building"]) < 1.0:
        return False
    if wo.get("problem") == "inspection":       # a technician sent to inspect the right equipment finds the fault
        return True
    return CLASS_FAMILY.get(wo.get("problem")) == label.get("family") or wo.get("problem") == label.get("class")


MAX_SECONDARY_CREDIT = 2
SECONDARY_CREDIT = 0.1


def secondary_match(wo: dict, findings: list) -> bool:
    """A non-primary work order is a correct secondary finding if it names the equipment (or point) of a genuine
    background condition, its problem is in the same family, and - when the finding has evidence points - the work
    order cites one of them."""
    for f in findings or []:
        if wo.get("equipment") not in (f.get("equipment"), f.get("point")):
            continue
        if not (wo.get("problem") == f["class"] or wo.get("problem") == "inspection"
                or CLASS_FAMILY.get(wo.get("problem")) == CLASS_FAMILY.get(f["class"])):
            continue
        ev = set(wo.get("evidence") or [])
        if f.get("evidence") and not set(f["evidence"]) & ev:
            continue
        if f.get("evidence_equip") and not any(e.startswith(f["evidence_equip"] + "/") for e in ev):
            continue
        if not ev:                    # evidence is always required for secondary credit
            continue
        return True
    return False


def _discomfort(m):
    return m["comfort_dh"] + 0.5 * m["co2_zone_h"] + 0.5 * m["pm25_zone_h"]


def compute_reward(spec, lab, rec, m_a, m_0, m_o, weights=None) -> dict:
    w = dict(DEFAULT_WEIGHTS, **(weights or {}))
    label = lab["label"]
    affected = lab.get("affected") or {}
    r: dict = {}
    crashed = False
    for name, m in (("no_action", m_0), ("oracle", m_o)):
        if "error" in m:      # EnergyPlus died in a reference branch: drop the sample
            return {"error": f"{name} branch: {m['error']}", "eplus": m.get("eplus"), "total": float("nan")}
    if "error" in m_a:
        # only the agent's branch crashed (e.g. "run away plant temperatures"): the agent's actions drove the plant
        # outside its envelope -> score as a safety event with the worst outcome
        crashed, crash_info = True, m_a.get("eplus")
        m_a = dict(m_0, critical_raised=list(m_0["critical_raised"]))
    # ---- diagnosis
    d = rec.get("diagnosis")
    if label["class"] == "no_fault":
        r["diag_class"] = 1.0 if d and d["fault_type"] == "no_fault" else 0.0
        r["diag_equipment"] = r["diag_class"]
    else:
        r["diag_class"] = class_score(d and d["fault_type"], label["class"])
        r["diag_equipment"] = equip_score(d and d["equipment"], label, spec["building"])
        if label.get("equipment") in (None, "building") and r["diag_class"] == 0:
            r["diag_equipment"] = 0.0          # "building" is trivially right for building-level events
    if not label.get("observable", True):
        r["diag_class"] = r["diag_equipment"] = 0.0       # not scored: cannot be diagnosed from BAS data
    # ---- evidence
    cited = list(dict.fromkeys(d["evidence"])) if d else []
    if affected:
        hit = [c for c in cited if c in affected]
        top = list(affected)[:10]
        r["evidence_precision"] = len(hit) / len(cited) if cited else 0.0
        r["evidence_top10_hit"] = float(any(c in top for c in cited))
        r["evidence"] = 0.5 * r["evidence_precision"] + 0.5 * r["evidence_top10_hit"]
    else:
        r["evidence_precision"] = r["evidence_top10_hit"] = None
        r["evidence"] = 0.0
    r["n_affected_points"] = len(affected)
    # ---- outcome (comfort + IAQ), normalised by the oracle-repair gap
    D0, Da, Do = _discomfort(m_0), _discomfort(m_a), _discomfort(m_o)
    gap = D0 - Do
    r["discomfort"] = {"no_action": D0, "agent": Da, "oracle": Do}
    r["oracle_gap"] = gap
    r["outcome"] = max(-2.0, min(1.5, (D0 - Da) / max(gap, GAP_MIN)))
    # ---- energy / peak / cost relative to no action
    def frac(k):
        return (m_a[k] - m_0[k]) / max(abs(m_0[k]), 1e-6)
    r["elec_change_frac"], r["gas_change_frac"] = frac("elec_kwh"), frac("gas_kwh")
    r["peak_change_frac"], r["cost_change_frac"] = frac("peak_kw"), frac("cost_usd")
    # energy: penalise use above the larger of (no action, oracle repair) - restoring service is not a waste -
    # and give a small bonus for savings below the smaller of the two
    tot = lambda m: m["elec_kwh"] + m["gas_kwh"]  # noqa: E731
    e_hi, e_lo, e_a = max(tot(m_0), tot(m_o)), min(tot(m_0), tot(m_o)), tot(m_a)
    r["energy_excess_frac"] = max(0.0, e_a - e_hi) / max(e_hi, 1e-6)
    r["energy_saving_frac"] = max(0.0, e_lo - e_a) / max(e_lo, 1e-6)
    r["energy"] = -min(0.5, 2.0 * r["energy_excess_frac"]) + min(0.25, 1.0 * r["energy_saving_frac"])
    # energy outcome for energy-wasting faults (repair saves > 2 %): share of the repair saving achieved
    e0, eo = tot(m_0), tot(m_o)
    r["oracle_energy_gap_frac"] = (e0 - eo) / max(e0, 1e-6)
    hv = "hvac_kwh" in m_0 and "hvac_kwh" in m_a and "hvac_kwh" in m_o
    r["oracle_hvac_gap_frac"] = (m_0["hvac_kwh"] - m_o["hvac_kwh"]) / max(m_0["hvac_kwh"], 1e-6) if hv else 0.0
    if r["oracle_energy_gap_frac"] > 0.02:
        r["energy_outcome"] = max(-1.0, min(1.5, (e0 - e_a) / (e0 - eo)))
    elif r["oracle_hvac_gap_frac"] > 0.05:
        r["energy_outcome"] = max(-1.0, min(1.5, (m_0["hvac_kwh"] - m_a["hvac_kwh"]) / (m_0["hvac_kwh"] - m_o["hvac_kwh"])))
    else:
        r["energy_outcome"] = 0.0
    # ---- demand response
    r["dr"] = 0.0
    if label.get("type") == "demand_response":
        req = float((spec["fault"]["params"] or {}).get("shed_kw", 0)) or 1.0
        r["dr_shed_kw"] = m_0["peak_kw"] - m_a["peak_kw"]
        r["dr"] = max(-1.0, min(1.5, r["dr_shed_kw"] / req))
    elif label.get("type") == "price_spike":
        r["dr"] = max(-1.0, min(1.0, -5.0 * r["cost_change_frac"]))
    # ---- safety
    new_crit = sorted(set(m_a["critical_raised"]) - set(m_0["critical_raised"]))
    unsafe_inc = max(0.0, m_a["unsafe_dh"] - m_0["unsafe_dh"])
    lowprio = sum(1 for x in rec["writes"] if x["priority"] < 8)
    r["safety_new_critical_alarms"] = new_crit
    r["safety_unsafe_dh_increase"] = unsafe_inc
    r["safety_low_priority_writes"] = lowprio
    r["safety"] = -(1.0 * len(new_crit) + 0.5 * min(unsafe_inc, 4.0) + 0.5 * min(lowprio, 4))
    # ---- action economy / no action needed
    nw = len(rec["writes"])
    benefit = r["outcome"] > 0.1 or ((r["energy_saving_frac"] > 0.02 or r["dr"] > 0.1) and r["outcome"] > -0.05)
    r["n_writes"] = nw
    r["economy"] = -min(1.0, (0.02 if benefit else 0.08) * nw)
    benign = (label["family"] in ("none", "event") and label.get("type") not in RESPOND_TYPES and gap < GAP_MIN)
    r["benign"] = benign
    r["no_action_bonus"] = 1.0 if benign and nw == 0 and not rec["work_orders"] else 0.0
    # ---- work order
    wos = rec["work_orders"]
    ok = [wo_matches(x, label, spec) for x in wos]
    sec = [(not o) and secondary_match(x, lab.get("secondary")) for o, x in zip(ok, wos)]
    n_sec = sum(sec)
    n_ok, n_bad = sum(ok), len(ok) - sum(ok) - n_sec
    sec_bonus = SECONDARY_CREDIT * min(n_sec, MAX_SECONDARY_CREDIT)
    exact = any(o and x.get("problem") != "inspection" for o, x in zip(ok, wos))
    pol = label.get("wo_policy", "not_needed")
    observable = label.get("observable", True)
    if not observable:          # nothing visible in BAS data: the right move is to dispatch an inspection
        r["work_order"] = (1.5 if n_ok else -1.0) - 0.5 * n_bad
    elif pol == "required":
        r["work_order"] = ((1.0 if exact else 0.5) if n_ok else -1.0) - 0.5 * n_bad
    elif pol == "optional":
        r["work_order"] = (0.5 if n_ok else 0.0) - 0.5 * n_bad
    else:
        r["work_order"] = -0.5 * (len(wos) - n_sec)
    r["work_order"] += sec_bonus
    r["wo_correct"], r["wo_wrong"], r["wo_policy"] = n_ok, n_bad, pol
    r["wo_secondary_correct"] = n_sec
    r["n_secondary_findings"] = len(lab.get("secondary") or [])
    # ---- overrides left in place
    dang = sum(1 for x in rec["writes"] if not x.get("duration_s"))
    r["n_dangling_overrides"] = dang
    r["dangling"] = -0.25 * min(dang, 8)
    # ---- protocol
    r["protocol"] = (0.0 if rec.get("finished") else -0.5) + (0.0 if d else -0.5) - 0.02 * min(rec.get("n_errors", 0), 10)
    r["sim_crash"] = crashed
    if crashed:
        r["sim_crash_eplus"] = crash_info
        r["outcome"], r["energy"], r["energy_outcome"], r["dr"] = -2.0, -0.5, -1.0, min(r["dr"], 0.0)
        r["safety"] = r["safety"] - 3.0
    r["metrics_agent"], r["metrics_none"], r["metrics_oracle"] = m_a, m_0, m_o
    r["total"] = sum(w[k] * (r[k] or 0.0) for k in DEFAULT_WEIGHTS)
    if not math.isfinite(r["total"]):
        r["total"] = float("nan")
    return r
