"""Verify env.py: fork evaluation == replay evaluation (same action set), incl. 24 h horizons, work-order repair,
oracle repair, and a live (wait) rollout == the equivalent fork branch.

    python verify_env.py --episodes eps.jsonl --types chiller_fouling,vav_damper_stuck,... --parallel 3
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from env import Episode, replay_evaluate  # noqa: E402


def check(spec):
    t0 = time.time()
    ep = Episode(spec, fork_concurrency=4, allow_wait=True)
    try:
        info = ep.wait_ready()
        lab = ep.labels()
        L = lab["label"]
        zone = next((p for p in info["writable_points"] if p.endswith("/OCC-CLG-SP")), None)
        ahu = next((p for p in info["writable_points"] if p.endswith("/SA-T-SP")), None)
        ops_a = [{"point": zone, "value": 22.0, "priority": 8, "duration_s": 3 * 3600},
                 {"point": ahu, "value": 12.0, "priority": 8, "duration_s": None}]
        H = float(spec["horizon_h"])
        branches = [{"key": "none", "ops": [], "repair_delay_s": None},
                    {"key": "oracle", "ops": [], "repair_delay_s": 0.0},
                    {"key": "writes", "ops": ops_a, "repair_delay_s": None},
                    {"key": "wo_2h", "ops": ops_a[:1], "repair_delay_s": 7200.0}]
        if not spec.get("fault"):
            branches = branches[:1] + branches[2:3]
        # live rollout: same writes as "writes", then wait 60 min twice -> evaluation via its live fork
        r = ep.new_rollout()
        for o in ops_a:
            r.call("write_point", {"point": o["point"], "value": o["value"],
                                   "duration_hours": (o["duration_s"] or 0) / 3600})
        tw = time.time()
        w1 = json.loads(r.call("wait", {"minutes": 60}))
        t_wait1 = time.time() - tw
        rd = json.loads(r.call("read_points", {"points": [zone]}))
        tw = time.time()
        json.loads(r.call("wait", {"minutes": 60}))
        t_wait2 = time.time() - tw
        rec = r.record()
        branches.append({"key": "live", "live": rec["rid"], "ops": rec["pending"], "repair_at": None})
        tf = time.time()
        fork = ep.evaluate(branches, H)["branches"]
        t_fork = time.time() - tf
    finally:
        ep.close()
    tr = time.time()
    with ThreadPoolExecutor(len(branches) - 1) as ex:
        rep = dict(zip([b["key"] for b in branches if b["key"] != "live"],
                       ex.map(lambda b: replay_evaluate(spec, b, H), [b for b in branches if b["key"] != "live"])))
    t_rep = time.time() - tr
    res = {k: fork[k] == rep[k] for k in rep}
    res["live==writes(fork)"] = fork["live"] == fork["writes"]
    diffs = {k: [m for m in rep[k] if fork[k].get(m) != rep[k].get(m)][:5] for k in rep if fork[k] != rep[k]}
    return {"id": spec["id"], "type": L["type"], "building": spec["building"], "horizon_h": H, "pass": res,
            "diffs": diffs, "gap_dh": fork["none"]["comfort_dh"] - fork.get("oracle", fork["none"])["comfort_dh"],
            "wait_live_time": w1.get("time"), "read_after_wait": rd.get("values"),
            "timing_s": {"prefix+fork_eval": round(tf - t0 + t_fork, 1), "fork_eval": round(t_fork, 1),
                         "wait60_first": round(t_wait1, 2), "wait60_second": round(t_wait2, 2),
                         "replay_all_parallel": round(t_rep, 1)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", required=True)
    ap.add_argument("--types", default="chiller_fouling,vav_damper_stuck,sensor_bias,schedule_error_off,filter_fouling")
    ap.add_argument("--parallel", type=int, default=3)
    a = ap.parse_args()
    specs = [json.loads(x) for x in Path(a.episodes).read_text().splitlines() if x.strip()]
    chosen, seen = [], set()
    for t in a.types.split(","):
        s = next(s for s in specs if s["label"]["type"] == t and s["id"] not in seen)
        seen.add(s["id"])
        chosen.append(s)
    with ThreadPoolExecutor(a.parallel) as ex:
        for out in ex.map(check, chosen):
            print(json.dumps(out, default=str), flush=True)


if __name__ == "__main__":
    main()
