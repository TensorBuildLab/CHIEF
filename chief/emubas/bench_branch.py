"""Benchmarks / checks for branch.py.

    python bench_branch.py verify      # replay vs fork give bit-identical per-step digests (3 branches)
    python bench_branch.py scale N     # fork mode with N branches (N concurrent children), 4 h horizon
    python bench_branch.py hack        # does writing set points / OCC-MODE game EmuBAS's own comfort KPI?
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from branch import DEMO_ACTIONS, DEMO_SCENARIO, run_branches, summarize  # noqa: E402

T_DEC, SEED = "2023-07-11T10:00:00", 1


def verify():
    acts = [DEMO_ACTIONS[0], DEMO_ACTIONS[1], DEMO_ACTIONS[5]]
    out = {}
    for mode in ("replay", "fork"):
        t0 = time.time()
        out[mode] = run_branches(DEMO_SCENARIO, SEED, T_DEC, acts, "2h", mode=mode, max_workers=3, keep_digests=True)
        print(f"== {mode}: {time.time() - t0:.1f} s")
        print(summarize(out[mode]))
    for r, f in zip(out["replay"], out["fork"]):
        print(f"{r['name']:28s} steps {len(r['digests'])}/{len(f['digests'])} identical={r['digests'] == f['digests']}"
              f"  metrics identical={all(r[k] == f[k] for k in ('comfort_dh', 'elec_kwh', 'gas_kwh', 'peak_elec_kw'))}")


def scale(n: int):
    acts = [None] + [{"name": f"SAT {11 + 0.25 * i:.2f}", "ops": [
        {"op": "write", "point": "AHU-2/SF-CMD", "value": 1.0},
        {"op": "write", "point": "AHU-2/SA-T-SP", "value": 11 + 0.25 * i}]} for i in range(n - 1)]
    t0 = time.time()
    res = run_branches(DEMO_SCENARIO, SEED, T_DEC, acts, "4h", mode="fork", max_workers=n)
    wall = time.time() - t0
    hz = [r["wall"]["horizon_s"] for r in res if "wall" in r and "horizon_s" in r["wall"]]
    w = res[0]["wall"]
    print(f"fork scale: {n} branches, wall {wall:.1f} s; shared setup {w['shared_setup_and_warmup_s']:.1f} s, "
          f"shared prefix {w['shared_prefix_s']:.1f} s; per-branch 4 h horizon: min {min(hz):.1f} "
          f"median {sorted(hz)[len(hz) // 2]:.1f} max {max(hz):.1f} s; threads at fork {w.get('threads_at_fork')}")
    print(f"errors: {[r.get('error') for r in res if r.get('error')]}")


def hack():
    # sensor bias makes the core zone warm; compare our truth-based comfort with EmuBAS' kpi comfort_kh
    sc = {"start": "2023-07-10", "realism": 1.0, "occupancy": {"stochastic": True},
          "injections": [{"type": "cooling_coil_valve_stuck_closed", "target": "AHU-2", "start": "2023-07-11T06:00:00"}]}
    zones = ["ZN-Core_mid", "ZN-Perimeter_mid_ZN_1", "ZN-Perimeter_mid_ZN_2", "ZN-Perimeter_mid_ZN_3",
             "ZN-Perimeter_mid_ZN_4"]
    acts = [None,
            {"name": "OCC-MODE=0 (hack)", "ops": [{"op": "write", "point": f"{z}/OCC-MODE", "value": 0} for z in zones]},
            {"name": "CLG-SP=30 (hack)", "ops": [{"op": "write", "point": f"{z}/CLG-SP", "value": 30} for z in zones]},
            {"name": "OCC-CLG-SP=30", "ops": [{"op": "write", "point": f"{z}/OCC-CLG-SP", "value": 30} for z in zones]},
            {"name": "SA-T-SP=10 (no effect?)", "ops": [{"op": "write", "point": "AHU-2/SA-T-SP", "value": 10}]}]
    res = run_branches(sc, SEED, T_DEC, acts, "4h", mode="fork", max_workers=len(acts))
    print(summarize(res))
    base = res[0]["vbas_comfort_kh_total"]
    for r in res:
        print(f"{r['name']:26s} truth comfort_dh={r['comfort_dh']:.2f}  EmuBAS kpi comfort_kh increment vs no_action "
              f"(cumulative from start) = {r['vbas_comfort_kh_total'] - base:+.2f}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "verify":
        verify()
    elif cmd == "scale":
        scale(int(sys.argv[2]))
    elif cmd == "hack":
        hack()
