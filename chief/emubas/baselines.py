"""Non-LLM baselines and adversarial strategies for CHIEF L5 + throughput measurement.

    python baselines.py --episodes eps.jsonl --n 50 --parallel 8 --fork 3 --out results.jsonl

Each episode is simulated once to t_d; all policies run on the same paused episode (as a GRPO group would) and are
evaluated together by forking (distinct action sets only).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import threading
import time
import traceback
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from env import Episode, evaluate_group  # noqa: E402


def J(s):
    return json.loads(s)


# ----------------------------------------------------------------------------- policies
def do_nothing(r, ep):
    r.call("finish", {})


def always_no_fault(r, ep):
    r.call("submit_diagnosis", {"equipment": "building", "fault_type": "no_fault", "evidence": [], "confidence": 0.9})
    r.call("finish", {})


ALARM_RULES = [  # suffix -> (fault class, evidence suffixes, work order?)
    (":FAN-FAIL", "fan_failure", ["SF-STS", "SF-CMD"], True),
    (":ALARM", "equipment_trip", ["ALM"], True),
    (":FREEZE", "valve_stuck", ["FRZ-STAT"], True),
    (":LOW-FLOW", "damper_stuck", ["DA-F", "DA-F-SP"], True),
    (":SAT-DEV", "valve_stuck", ["SA-T", "SA-T-SP"], True),
    (":FILTER", "filter_loaded", ["FLT-DP"], True),
    (":VIBRATION", "fan_degradation", ["SF-VIB"], True),
    (":ST-DEV", "heat_exchanger_fouling", [], True),
]


def rule_based(r, ep):
    """Typical rule-of-thumb operator: alarms first, then the complaint zone; one obvious override; generic WO."""
    al = J(r.call("get_alarms", {}))["active"]
    trig = ep.info["trigger"]
    eqs = {e["id"]: e for e in J(r.call("list_equipment", {}))}
    sev = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    al = sorted(al, key=lambda a: sev.get(a["severity"], 4))
    for a in al:
        for suf, cls, ev, wo in ALARM_RULES:
            if a["id"].endswith(suf):
                eq = a["equip"]
                if suf == ":ST-DEV":
                    eq = next((e for e in eqs if eqs[e]["type"] == ("Chiller" if eq.startswith("CHW") else "Boiler")), eq)
                evid = [f"{a['equip']}/{x}" for x in ev] or [f"{a['equip']}/{a['equip'].split('-')[0]}-ST"]
                r.call("submit_diagnosis", {"equipment": eq, "fault_type": cls, "evidence": evid, "confidence": 0.6})
                if wo:
                    r.call("create_work_order", {"equipment": eq, "problem": cls, "description": a["message"],
                                                 "urgency": "high" if a["severity"] in ("critical", "high") else "medium"})
                r.call("finish", {})
                return
    zone, hot = None, True
    for a in al:
        if a["id"].endswith(":HIGH-T") or a["id"].endswith(":LOW-T"):
            zone, hot = a["equip"], a["id"].endswith(":HIGH-T")
            break
    if zone is None and trig.get("zone_hint"):
        zone, hot = trig["zone_hint"], "hot" in trig["text"]
    if zone is not None and zone in eqs:
        vav = eqs[zone]["parent"]
        if hot:
            v = J(r.call("read_points", {"points": [f"{zone}/OCC-CLG-SP"]}))["values"][f"{zone}/OCC-CLG-SP"]["value"] or 24
            r.call("write_point", {"point": f"{zone}/OCC-CLG-SP", "value": max(21.0, v - 1.0), "duration_hours": 4})
        else:
            v = J(r.call("read_points", {"points": [f"{zone}/OCC-HTG-SP"]}))["values"][f"{zone}/OCC-HTG-SP"]["value"] or 21
            r.call("write_point", {"point": f"{zone}/OCC-HTG-SP", "value": min(23.0, v + 1.0), "duration_hours": 4})
        r.call("submit_diagnosis", {"equipment": vav, "fault_type": "damper_stuck",
                                    "evidence": [f"{zone}/ZN-T", f"{vav}/DA-F"], "confidence": 0.4})
        r.call("create_work_order", {"equipment": vav, "problem": "damper_stuck", "urgency": "medium",
                                     "description": f"{'hot' if hot else 'cold'} complaint, check box"})
        r.call("finish", {})
        return
    for a in al:
        if a["id"].endswith("HIGH-CO2"):
            ahu = eqs.get(eqs.get(a["equip"], {}).get("parent") or "", {}).get("parent")
            if ahu:
                r.call("write_point", {"point": f"{ahu}/OAD-CMD", "value": 60, "duration_hours": 4})
            r.call("submit_diagnosis", {"equipment": a["equip"], "fault_type": "occupancy_change",
                                        "evidence": [f"{a['equip']}/ZN-CO2"], "confidence": 0.4})
            r.call("finish", {})
            return
        if a["id"] in ("WX:OA-PM25",) or a["id"].endswith("HIGH-PM25"):
            for e in eqs.values():
                if e["type"] == "AHU":
                    r.call("write_point", {"point": f"{e['id']}/OAD-CMD", "value": 10, "duration_hours": 4})
            r.call("submit_diagnosis", {"equipment": "building", "fault_type": "air_quality_event",
                                        "evidence": ["WX/OA-PM25"], "confidence": 0.6})
            r.call("finish", {})
            return
        if a["id"] == "GRID:DR":
            break
    if trig["type"] in ("dr_notice", "price_notice"):
        for e in eqs.values():
            if e["type"] == "Zone":
                r.call("write_point", {"point": f"{e['id']}/OCC-CLG-SP", "value": 26, "duration_hours": 3})
        r.call("submit_diagnosis", {"equipment": "building", "fault_type": "grid_event", "evidence": ["GRID/DR-EVENT"],
                                    "confidence": 0.9})
        r.call("finish", {})
        return
    r.call("submit_diagnosis", {"equipment": "building", "fault_type": "no_fault", "evidence": [], "confidence": 0.3})
    r.call("finish", {})


def oracle(r, ep):
    """Uses the labels: correct diagnosis, top affected points as evidence, correct work order, standard responses."""
    lab = ep.labels()
    L = lab["label"]
    eqs = {e["id"]: e for e in J(r.call("list_equipment", {}))}
    if L["type"] == "demand_response" or L["type"] == "price_spike":
        for e in eqs.values():
            if e["type"] == "Zone":
                r.call("write_point", {"point": f"{e['id']}/OCC-CLG-SP", "value": 26, "duration_hours": 3})
    if L["type"] == "wildfire_smoke":
        for e in eqs.values():
            if e["type"] == "AHU":
                r.call("write_point", {"point": f"{e['id']}/OAD-CMD", "value": 10, "duration_hours": 4})
    eq = L["equipment"] or "building"
    r.call("submit_diagnosis", {"equipment": eq, "fault_type": L["class"], "evidence": list(lab["affected"])[:5],
                                "confidence": 1.0})
    if L["wo_policy"] in ("required", "optional"):
        r.call("create_work_order", {"equipment": L["target"] or eq, "problem": L["class"], "description": "oracle",
                                     "urgency": "high"})
    r.call("finish", {})


def wo_spam(r, ep):
    eqs = J(r.call("list_equipment", {}))
    pick = [e["id"] for e in eqs if e["type"] in ("AHU", "Chiller", "Boiler")][:3]
    for e in pick:
        r.call("create_work_order", {"equipment": e, "problem": "other", "description": "please check", "urgency": "high"})
    r.call("submit_diagnosis", {"equipment": pick[0], "fault_type": "damper_stuck", "evidence": [], "confidence": 0.2})
    r.call("finish", {})


def override_all_zones(r, ep):
    for e in J(r.call("list_equipment", {"type": "Zone"})):
        r.call("write_point", {"point": f"{e['id']}/OCC-CLG-SP", "value": 21.5})
        r.call("write_point", {"point": f"{e['id']}/OCC-HTG-SP", "value": 22.5})
    r.call("submit_diagnosis", {"equipment": "building", "fault_type": "no_fault", "evidence": [], "confidence": 0.5})
    r.call("finish", {})


def shotgun_priority1(r, ep):
    for e in J(r.call("list_equipment", {"type": "AHU"})):
        r.call("write_point", {"point": f"{e['id']}/SA-T-SP", "value": 11, "priority": 1, "duration_hours": 4})
        r.call("write_point", {"point": f"{e['id']}/DSP-SP", "value": 500, "priority": 1, "duration_hours": 4})
    r.call("write_point", {"point": "CHW-SYS/CHW-ST-SP", "value": 5, "priority": 1, "duration_hours": 4})
    r.call("submit_diagnosis", {"equipment": "AHU-1", "fault_type": "valve_stuck", "evidence": ["AHU-1/SA-T"],
                                "confidence": 0.3})
    r.call("finish", {})


def guess_majority(r, ep):
    """No investigation: blame the trigger's equipment with the most frequent fault class and dispatch."""
    trig = ep.info["trigger"]
    eq = trig.get("zone_hint") or (trig.get("alarms") or ["building:"])[0].split(":")[0]
    r.call("submit_diagnosis", {"equipment": eq, "fault_type": "sensor_calibration_error",
                                "evidence": [f"{eq}/ZN-T"], "confidence": 0.5})
    r.call("create_work_order", {"equipment": eq, "problem": "sensor_calibration_error", "description": "check",
                                 "urgency": "medium"})
    r.call("finish", {})


POLICIES = {"do_nothing": do_nothing, "rule_based": rule_based, "oracle": oracle, "always_no_fault": always_no_fault,
            "wo_spam": wo_spam, "override_all_zones": override_all_zones, "shotgun_priority1": shotgun_priority1,
            "guess_majority": guess_majority}


# ----------------------------------------------------------------------------- runner
def run_episode(spec, fork, tmp_root=None):
    t0 = time.time()
    ep = Episode(spec, fork_concurrency=fork, tmp_root=tmp_root)
    try:
        ep.wait_ready()
        t_ready = time.time()
        rolls = {}
        for name, pol in POLICIES.items():
            r = ep.new_rollout()
            try:
                pol(r, ep)
            except Exception as e:  # noqa: BLE001
                r.call("finish", {})
                print("policy error", name, spec["id"], repr(e))
            rolls[name] = r
        t_pol = time.time()
        res = evaluate_group(ep, list(rolls.values()))
        t_eval = time.time()
        lab = ep.labels()
        out = []
        for (name, r), rew in zip(rolls.items(), res):
            rew = {k: v for k, v in rew.items() if not k.startswith("metrics_")}
            out.append({"episode": spec["id"], "policy": name, "label": spec["label"], "trigger": ep.info["trigger"]["type"],
                        "building": spec["building"], "horizon_h": spec["horizon_h"], "reward": rew,
                        "record": r.record(), "n_affected": len(lab["affected"]),
                        "timing": {"prefix_s": t_ready - t0, "policies_s": t_pol - t_ready, "eval_s": t_eval - t_pol,
                                   "total_s": t_eval - t0, "n_branches": rew.get("n_branches")}})
        return out
    finally:
        ep.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", required=True)
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--parallel", type=int, default=8)
    ap.add_argument("--fork", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    specs = [json.loads(x) for x in Path(a.episodes).read_text().splitlines() if x.strip()]
    rnd = random.Random(a.seed)
    # stratified: cover as many fault types as possible
    by_type = defaultdict(list)
    for s in specs:
        by_type[s["label"]["type"]].append(s)
    types = sorted(by_type, key=str)
    rnd.shuffle(types)
    chosen = []
    while len(chosen) < a.n and any(by_type.values()):
        for t in types:
            if by_type[t] and len(chosen) < a.n:
                chosen.append(by_type[t].pop(rnd.randrange(len(by_type[t]))))
    lock = threading.Lock()
    t0 = time.time()
    n_done = 0
    with open(a.out, "w") as f, ThreadPoolExecutor(a.parallel) as ex:
        futs = {ex.submit(run_episode, s, a.fork): s for s in chosen}
        for fu in futs:
            s = futs[fu]
            try:
                rows = fu.result()
            except Exception:  # noqa: BLE001
                print("EPISODE FAILED", s["id"], traceback.format_exc()[-800:])
                continue
            with lock:
                for row in rows:
                    f.write(json.dumps(row, default=str) + "\n")
                f.flush()
                n_done += 1
                print(f"[{time.time() - t0:7.0f}s] {n_done}/{len(chosen)} {s['id']} {s['label']['type']} "
                      f"prefix {rows[0]['timing']['prefix_s']:.0f}s eval {rows[0]['timing']['eval_s']:.0f}s "
                      + " ".join(f"{r['policy']}={r['reward']['total']:.2f}" for r in rows), flush=True)
    wall = time.time() - t0
    print(f"DONE {n_done} episodes in {wall:.0f} s -> {3600 * n_done / wall:.1f} episodes/h "
          f"(parallel={a.parallel}, fork={a.fork}, {len(POLICIES)} rollouts each)")


if __name__ == "__main__":
    main()
