"""Counterfactual branching on EmuBAS by replay-to-t.

EnergyPlus cannot snapshot its state, so a "branch" is a full re-simulation from the scenario start with the same
seed. Because EmuBAS is bit-deterministic for a given (scenario, seed) (see determinism.py), every branch shares an
identical prefix up to ``t_decision``; at ``t_decision`` the branch's action is applied and the run continues for
``horizon`` and is then stopped. The shared prefix is verified with per-step float64 digests.

    from branch import run_branches
    res = run_branches(scenario, seed=1, t_decision="2023-07-11T10:00:00",
                       actions=[None,
                                {"name": "sat_13", "ops": [{"op": "write", "point": "AHU-1/SA-T-SP", "value": 13.0}]},
                                {"name": "repair", "ops": [{"op": "clear", "type": "vav_damper_stuck"}]}],
                       horizon="4h")

Action ops (applied at the first BAS sample with time >= t_decision, in order):

* ``{"op": "write", "point": P, "value": x, "priority": 8, "duration_s": None}`` - BACnet-like priority write,
  exactly what REST ``POST /api/write`` / MCP ``write_point`` do (operator = 8, MCP default = 10).
* ``{"op": "release", "point": P, "priority": 8}`` - relinquish a priority slot.
* ``{"op": "clear", "type": T, "target": X}`` or ``{"op": "clear", "id": "inj-0002"}`` - end an injection now
  (= REST ``DELETE /api/injections/{id}``). In CHIEF terms this is a *technician repair*, not a BAS action.
* ``{"op": "inject", "spec": {...}}`` - add an injection/event (same spec as the REST API).

Metrics are computed from the EnergyPlus truth over [t_decision, t_decision + horizon) and are independent of the
agent's own set-point writes (the emulator's built-in comfort KPI is measured against the *active* set points and
counts only zones in OCC-MODE, so an agent could game it by writing CLG-SP/HTG-SP/OCC-MODE; we report it only for
reference as ``vbas_comfort_kh``).
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import math
import multiprocessing as mp
import os
import shutil
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# fixed comfort band for scoring (occupied set points of the DOE large office), +/- 0.5 K tolerance like EmuBAS
COMFORT_LO, COMFORT_HI = 21.0 - 0.5, 24.0 + 0.5
SAFE_LO, SAFE_HI = 18.0, 28.0            # "unsafe / unacceptable" zone temperature band (any time people present)


def _parse_dt(x) -> dt.datetime:
    return x if isinstance(x, dt.datetime) else dt.datetime.fromisoformat(str(x))


def _parse_dur(x) -> dt.timedelta:
    if isinstance(x, dt.timedelta):
        return x
    if isinstance(x, (int, float)):
        return dt.timedelta(hours=float(x))
    s = str(x).strip()
    return dt.timedelta(seconds=float(s[:-1]) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[s[-1]])


def _equip_of(cat, target: str) -> str | None:
    if target in cat.points:
        return cat.points[target].equip
    if target in cat.equipment:
        return target
    for eid, zname in cat.zone_of_equip.items():
        if zname == target:
            return eid
    return None


def _zones_affected(cat, equip: str | None) -> list[str]:
    """Zone equipment ids served by / identical to ``equip``."""
    if equip is None:
        return []
    e = cat.equipment.get(equip)
    if e is None:
        return []
    if e.type == "Zone":
        return [equip]
    if e.type == "VAV":
        return [e.meta["zone_equip"]]
    if e.type == "AHU":
        return [cat.equipment[v].meta["zone_equip"] for v in e.meta.get("vav", []) if v in cat.equipment]
    return list(cat.zone_of_equip)       # plant equipment / building-level: all zones


# ----------------------------------------------------------------------------- one branch (worker process)
def _apply_ops(v, ops: list[dict], t: dt.datetime, log: list) -> None:
    for op in ops or []:
        kind = op["op"]
        try:
            if kind == "write":
                if op["point"] not in v.cat.points or v.cat.points[op["point"]].kind not in ("setpoint", "command", "virtual", "status"):
                    raise ValueError(f"{op['point']} is not a writable software point")
                v._write(op["point"], float(op["value"]), int(op.get("priority", 8)), op.get("source", "agent"),
                         op.get("duration_s"))
            elif kind == "release":
                v._write(op["point"], None, int(op.get("priority", 8)), "agent", None)
            elif kind == "clear":
                ids = [op["id"]] if "id" in op else [
                    i.id for i in v.inj.injections.values()
                    if i.type == op.get("type", i.type) and i.target == op.get("target", i.target) and i.severity(t) > 0]
                if not ids:
                    raise ValueError(f"no active injection matches {op}")
                for i in ids:
                    v.inj.clear(i, t)
            elif kind == "inject":
                v._inject(dict(op["spec"]), source=op["spec"].get("source", "agent"), ref=t)
            else:
                raise ValueError(f"unknown op {kind}")
            log.append({"time": t.isoformat(), "op": op, "ok": True})
        except Exception as e:  # noqa: BLE001
            log.append({"time": t.isoformat(), "op": op, "ok": False, "error": str(e)})


def _build(job: dict[str, Any]):
    from common import BUILDING, RecordingBAS
    from virtualbas.core import Building
    sc = copy.deepcopy(job["scenario"])
    sc["seed"] = job["seed"]
    t_end = _parse_dt(job["t_end"])
    sc["end"] = t_end.date().isoformat()            # E+ run period is whole days; we stop early at t_end
    sc.pop("speed", None)
    tmp = Path(tempfile.mkdtemp(prefix="branch_", dir=job.get("tmp_root")))
    b = Building(job.get("building") or str(BUILDING))
    cat = b.catalog
    zones = list(cat.zone_of_equip)
    keep = ["MTR/BLDG-ELEC-KW", "MTR/BLDG-GAS-KW", "MTR/HVAC-ELEC-KW", "GRID/PRICE"]
    keep += [f"{z}/ZN-T" for z in zones] + [f"{z}/OCCUPANTS" for z in zones] + [f"{z}/ZN-CO2" for z in zones]
    sym_points = set()
    for spec in sc.get("injections", []) or []:
        tgt = spec.get("target", "building")
        if tgt in cat.points:
            sym_points.add(tgt)
        e = cat.equipment.get(tgt)
        if e is not None and e.type == "VAV":
            sym_points |= {f"{tgt}/DA-F", f"{tgt}/DA-F-SP"}
    keep += sorted(sym_points)
    v = RecordingBAS(b, out_dir=tmp, record=False, scenario=sc, speed="max", keep=keep)
    return v, tmp


def _run_one(job: dict[str, Any]) -> dict[str, Any]:
    """Replay mode: one full simulation (setup + warm-up + prefix + horizon) for one action."""
    wall0 = time.time()
    t_dec, t_end = _parse_dt(job["t_decision"]), _parse_dt(job["t_end"])
    v, tmp = _build(job)
    marks = {"first_step_wall": None, "decision_wall": None}
    action = job["action"] or {}
    applied: list = []
    state = {"done": False}

    def hook(vb, t):
        if vb.warmup:
            return
        if marks["first_step_wall"] is None:
            marks["first_step_wall"] = time.time()
        if not state["done"] and t >= t_dec:
            state["done"] = True
            marks["decision_wall"] = time.time()
            _apply_ops(vb, action.get("ops", []), t, applied)
        if t >= t_end:
            vb.engine.stop()
    v.step_hooks.append(hook)
    res = v.run()
    wall_end = time.time()
    v.engine.close()
    shutil.rmtree(tmp, ignore_errors=True)
    wall = {"mode": "replay", "total_s": wall_end - wall0,
            "setup_and_warmup_s": (marks["first_step_wall"] or wall_end) - wall0,
            "prefix_s": (marks["decision_wall"] or wall_end) - (marks["first_step_wall"] or wall0),
            "horizon_s": wall_end - (marks["decision_wall"] or wall_end)}
    return _metrics(v, t_dec, t_end, action, applied, res.get("exit_code"), res.get("error"), wall)


def _run_fork(job: dict[str, Any]) -> list[dict[str, Any]]:
    """Fork mode: simulate the shared prefix ONCE, then os.fork() the whole process (Python outer space +
    in-process EnergyPlus C++ state) at t_decision, one child per action. Linux only."""
    wall0 = time.time()
    t_dec, t_end = _parse_dt(job["t_decision"]), _parse_dt(job["t_end"])
    actions = job["actions"]
    conc = int(job.get("fork_concurrency") or len(actions))
    v, tmp = _build(job)
    resdir = Path(tempfile.mkdtemp(prefix="forkres_", dir=job.get("tmp_root")))
    marks = {"first_step_wall": None, "decision_wall": None}
    st = {"child": None, "forked": False, "applied": [], "t_child0": None, "threads": None}

    def hook(vb, t):
        if vb.warmup:
            return
        if marks["first_step_wall"] is None:
            marks["first_step_wall"] = time.time()
        if st["child"] is None and not st["forked"] and t >= t_dec:
            st["forked"] = True
            marks["decision_wall"] = time.time()
            st["threads"] = len(os.listdir("/proc/self/task"))
            pending = list(enumerate(actions))
            running = {}
            while pending or running:
                while pending and len(running) < conc:
                    i, a = pending.pop(0)
                    pid = os.fork()
                    if pid == 0:                       # ---- child: becomes branch i and continues the run
                        from common import privatize_fds
                        privatize_fds(resdir / f"fds_{i}")
                        st["child"] = i
                        st["t_child0"] = time.time()
                        _apply_ops(vb, (a or {}).get("ops", []), t, st["applied"])
                        return
                    running[pid] = i
                pid, status = os.wait()
                running.pop(pid, None)
            vb.engine.stop()                           # parent: all branches done
            return
        if st["child"] is not None and t >= t_end:     # ---- child at the horizon: report and exit hard
            i = st["child"]
            a = actions[i] or {}
            now = time.time()
            wall = {"mode": "fork", "shared_setup_and_warmup_s": marks["first_step_wall"] - wall0,
                    "shared_prefix_s": marks["decision_wall"] - marks["first_step_wall"],
                    "horizon_s": now - st["t_child0"], "threads_at_fork": st["threads"]}
            try:
                r = _metrics(vb, t_dec, t_end, a, st["applied"], 0, None, wall)
            except Exception as e:  # noqa: BLE001
                r = {"name": a.get("name", "no_action"), "error": repr(e)}
            (resdir / f"{i}.json").write_text(json.dumps(r, default=str))
            os._exit(0)
    v.step_hooks.append(hook)
    v.run()
    out = []
    for i, a in enumerate(actions):
        f = resdir / f"{i}.json"
        out.append(json.loads(f.read_text()) if f.exists() else {"name": (a or {}).get("name", "no_action"),
                                                                  "error": "branch produced no result"})
    total = time.time() - wall0
    for r in out:
        r.setdefault("wall", {})["fork_job_total_s"] = total
    v.engine.close()
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(resdir, ignore_errors=True)
    return out


def _metrics(v, t_dec, t_end, action, applied, exit_code, error, wall) -> dict[str, Any]:
    """Branch metrics over the decision window [t_dec, t_end), all from EnergyPlus truth."""
    cat = v.cat
    zones = list(cat.zone_of_equip)
    T = v.rec_t
    idx = [i for i, t in enumerate(T) if t_dec <= t < t_end]
    pre = [i for i, t in enumerate(T) if t < t_dec]
    h = 300.0 / 3600.0
    if T and len(T) > 1:
        h = (T[1] - T[0]).total_seconds() / 3600.0
    tr = v.rec_truth
    comfort = comfort_pp = unsafe = 0.0
    zone_dh = {}
    for z in zones:
        dz = 0.0
        for i in idx:
            Tz, n = tr[f"{z}/ZN-T"][i], tr[f"{z}/OCCUPANTS"][i]
            if not (math.isfinite(Tz) and math.isfinite(n)) or n <= 0:
                continue
            dev = max(0.0, COMFORT_LO - Tz, Tz - COMFORT_HI)
            dz += dev * h
            comfort_pp += dev * n * h
            unsafe += max(0.0, SAFE_LO - Tz, Tz - SAFE_HI) * h
        zone_dh[z] = dz
        comfort += dz
    elec = [tr["MTR/BLDG-ELEC-KW"][i] for i in idx]
    gas = [tr["MTR/BLDG-GAS-KW"][i] for i in idx]
    hvac = [tr["MTR/HVAC-ELEC-KW"][i] for i in idx]
    price = [tr["GRID/PRICE"][i] for i in idx]
    co2_h = sum(h for i in idx for z in zones
                if tr[f"{z}/OCCUPANTS"][i] > 0 and tr[f"{z}/ZN-CO2"][i] > 1000)
    # 15-min rolling demand peak
    d15 = [sum(elec[max(0, k - 2):k + 1]) / len(elec[max(0, k - 2):k + 1]) for k in range(len(elec))]
    # alarms in window
    prev = set(v.rec_alarms[pre[-1]]) if pre else set()
    raised, alarm_steps = [], 0
    for i in idx:
        cur = set(v.rec_alarms[i])
        alarm_steps += len(cur)
        for a in sorted(cur - prev):
            raised.append({"time": T[i].isoformat(), "id": a})
        prev = cur
    end_alarms = sorted(v.rec_alarms[idx[-1]]) if idx else []
    critical = [r for r in v.alarms.rules if r.severity == "critical"]
    crit_ids = {r.id for r in critical}
    # fault symptoms: for each scripted injection, did it still act / show at the end of the horizon?
    last_h = [i for i in idx if T[i] >= t_end - dt.timedelta(hours=1)]
    first_h = [i for i in idx if T[i] < t_dec + dt.timedelta(hours=1)]
    symptoms = []
    for inj in v.inj.injections.values():
        if inj.source == "random" and inj.start >= t_end:
            continue
        eq = _equip_of(cat, inj.target)
        rec = {"id": inj.id, "type": inj.type, "target": inj.target, "source": inj.source,
               "active_at_end": inj.severity(t_end - dt.timedelta(minutes=5)) > 0,
               "alarms_on_equip_at_end": [a for a in end_alarms if eq and a.split(":")[0] == eq]}
        zs = _zones_affected(cat, eq)
        if zs and idx:
            rec["served_zone_comfort_dh_first_h"] = sum(
                max(0.0, COMFORT_LO - tr[f"{z}/ZN-T"][i], tr[f"{z}/ZN-T"][i] - COMFORT_HI) * h
                for z in zs for i in first_h if tr[f"{z}/OCCUPANTS"][i] > 0)
            rec["served_zone_comfort_dh_last_h"] = sum(
                max(0.0, COMFORT_LO - tr[f"{z}/ZN-T"][i], tr[f"{z}/ZN-T"][i] - COMFORT_HI) * h
                for z in zs for i in last_h if tr[f"{z}/OCCUPANTS"][i] > 0)
        if inj.target in v.rec_obs and last_h:
            errs = [abs(v.rec_obs[inj.target][i] - tr[inj.target][i]) for i in last_h
                    if math.isfinite(v.rec_obs[inj.target][i])]
            rec["sensor_abs_error_last_h"] = sum(errs) / len(errs) if errs else None
            rec["sensor_missing_frac_last_h"] = 1 - len(errs) / len(last_h)
        if f"{inj.target}/DA-F" in tr and last_h:
            rec["flow_tracking_error_last_h_m3s"] = sum(
                abs(tr[f"{inj.target}/DA-F"][i] - v.rec_cmd[f"{inj.target}/DA-F-SP"][i]) for i in last_h) / len(last_h)
        rec["symptom_persists"] = bool(rec["active_at_end"] or rec["alarms_on_equip_at_end"]
                                       or (rec.get("served_zone_comfort_dh_last_h") or 0) > 0.05)
        symptoms.append(rec)
    n_steps = len(T)
    return {
        "name": action.get("name", "no_action") if action else "no_action",
        "ops_log": applied,
        "exit_code": exit_code, "error": error,
        "steps_total": n_steps, "steps_window": len(idx),
        "prefix_steps": len(pre),
        "prefix_digest": v.rec_digest[len(pre) - 1] if pre else None,
        "digests": [d for d, t in zip(v.rec_digest, T) if t < t_end],
        "comfort_dh": comfort, "comfort_person_dh": comfort_pp, "zone_comfort_dh": zone_dh,
        "unsafe_temp_dh": unsafe, "co2_over_1000_zone_h": co2_h,
        "elec_kwh": sum(elec) * h, "gas_kwh": sum(gas) * h, "hvac_elec_kwh": sum(hvac) * h,
        "cost_usd_elec": sum(e * p for e, p in zip(elec, price)) * h,
        "peak_elec_kw": max(elec) if elec else None, "peak_15min_kw": max(d15) if d15 else None,
        "alarms_raised": raised, "alarm_steps": alarm_steps, "alarms_active_at_end": end_alarms,
        "critical_alarms_raised": [r for r in raised if r["id"] in crit_ids],
        "fault_symptoms": symptoms,
        "vbas_comfort_kh_total": v.kpi["comfort_kh"],
        "wall": wall,
    }


# ----------------------------------------------------------------------------- public API
def run_branches(scenario: dict | str, seed: int, t_decision, actions: list, horizon="4h", *,
                 mode: str = "replay", max_workers: int | None = None, building: str | None = None,
                 keep_digests: bool = False, tmp_root: str | None = None) -> list[dict[str, Any]]:
    """Run one simulation per action (``None`` = no action) from the same (scenario, seed), branch at t_decision.

    mode="replay": one independent full simulation per action (``max_workers`` processes in parallel).
    mode="fork":   the prefix is simulated once in a fresh process, which os.fork()s at t_decision (one child per
                   action, at most ``max_workers`` alive at a time). Same results, much cheaper (see README).

    Returns one metrics dict per branch, in the order of ``actions``. Each dict has ``prefix_identical`` (digest of
    every pre-decision step equal to branch 0) and ``diverge_step`` (first post-decision step that differs from
    branch 0; None if never).
    """
    if isinstance(scenario, (str, Path)):
        from common import load_scenario
        scenario = load_scenario(scenario)
    t_dec = _parse_dt(t_decision)
    t_end = t_dec + _parse_dur(horizon)
    jobs = [{"scenario": scenario, "seed": seed, "t_decision": t_dec.isoformat(), "t_end": t_end.isoformat(),
             "action": a, "building": building, "tmp_root": tmp_root} for a in actions]
    n = max_workers or min(len(jobs), 32)
    if mode == "fork":
        job = dict(jobs[0], actions=actions, fork_concurrency=n)
        job.pop("action")
        ctx = mp.get_context("spawn")
        with ProcessPoolExecutor(max_workers=1, mp_context=ctx, max_tasks_per_child=1) as ex:
            out = ex.submit(_run_fork, job).result()
    elif n == 1:
        out = [_run_one(j) for j in jobs]
    else:
        ctx = mp.get_context("spawn")
        with ProcessPoolExecutor(max_workers=n, mp_context=ctx, max_tasks_per_child=1) as ex:
            out = list(ex.map(_run_one, jobs))
    ref = out[0]
    for r in out:
        p = r["prefix_steps"]
        if "digests" not in r or "digests" not in ref:
            r["prefix_identical"], r["diverge_step"] = None, None
            continue
        r["prefix_identical"] = (p == ref["prefix_steps"] and r["digests"][:p] == ref["digests"][:p])
        r["diverge_step"] = next((i - p for i in range(p, min(len(r["digests"]), len(ref["digests"])))
                                  if r["digests"][i] != ref["digests"][i]), None)
    if not keep_digests:
        for r in out:
            r.pop("digests", None)
    return out


def summarize(results: list[dict]) -> str:
    rows = ["branch                     prefix_ok diverge comfort_dh unsafe_dh  elec_kWh  gas_kWh  peak_kW "
            "alarms_raised symptom_persists  wall"]
    for r in results:
        if "comfort_dh" not in r:
            rows.append(f"{r.get('name')}: ERROR {r.get('error')}")
            continue
        sp = [s["symptom_persists"] for s in r["fault_symptoms"] if s["source"] != "random"]
        w = r["wall"]
        if w.get("mode") == "fork":
            ws = f"fork: shared setup {w['shared_setup_and_warmup_s']:.0f}s + prefix {w['shared_prefix_s']:.0f}s, horizon {w['horizon_s']:.1f}s"
        else:
            ws = f"replay: {w['total_s']:.0f}s (setup {w['setup_and_warmup_s']:.0f} / prefix {w['prefix_s']:.0f} / horizon {w['horizon_s']:.1f})"
        rows.append(f"{r['name'][:26]:26s} {str(r['prefix_identical']):9s} {str(r['diverge_step']):7s} "
                    f"{r['comfort_dh']:10.3f} {r['unsafe_temp_dh']:9.3f} {r['elec_kwh']:9.1f} {r['gas_kwh']:8.1f} "
                    f"{r['peak_elec_kw']:8.1f} {len(r['alarms_raised']):13d} {str(sp):16s}  {ws}")
    return "\n".join(rows)


DEMO_SCENARIO = {
    "start": "2023-07-10", "realism": 1.0, "occupancy": {"stochastic": True},
    "injections": [{"type": "schedule_error_off", "target": "AHU-2", "start": "2023-07-11T00:00:00",
                    "note": "AHU-2 never starts (schedule deleted)"}]}
DEMO_VAVS = ["VAV-Core_mid", "VAV-Perimeter_mid_ZN_1", "VAV-Perimeter_mid_ZN_2", "VAV-Perimeter_mid_ZN_3",
             "VAV-Perimeter_mid_ZN_4"]
DEMO_ACTIONS = [
    None,
    {"name": "AHU-2 fan on (SF-CMD=1)", "ops": [{"op": "write", "point": "AHU-2/SF-CMD", "value": 1.0}]},
    {"name": "fan on + VAV dampers 70%", "ops": [{"op": "write", "point": "AHU-2/SF-CMD", "value": 1.0}] +
        [{"op": "write", "point": f"{v}/DMPR-CMD", "value": 70.0} for v in DEMO_VAVS]},
    {"name": "fan on + dampers + OA 20%", "ops": [{"op": "write", "point": "AHU-2/SF-CMD", "value": 1.0},
                                                  {"op": "write", "point": "AHU-2/OAD-CMD", "value": 20.0}] +
        [{"op": "write", "point": f"{v}/DMPR-CMD", "value": 70.0} for v in DEMO_VAVS]},
    {"name": "zone CLG-SP 22 (no effect)", "ops": [{"op": "write", "point": f"ZN-{v[4:]}/OCC-CLG-SP", "value": 22.0}
                                                  for v in DEMO_VAVS]},
    {"name": "repair: clear fault", "ops": [{"op": "clear", "type": "schedule_error_off"}]},
    {"name": "chiller CH-1 EN-CMD=0", "ops": [{"op": "write", "point": "CH-1/EN-CMD", "value": 0.0}]},
    {"name": "AHU-1 fan off (harmful)", "ops": [{"op": "write", "point": "AHU-1/SF-CMD", "value": 0.0}]},
]


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Demo: AHU-2 schedule deleted (never starts) on a July weekday.")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--t-decision", default="2023-07-11T10:00:00")
    ap.add_argument("--horizon", default="4h")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--mode", default="both", choices=["replay", "fork", "both"])
    ap.add_argument("--out", default=None, help="write JSON results here")
    a = ap.parse_args()
    allres = {}
    for mode in (["replay", "fork"] if a.mode == "both" else [a.mode]):
        t0 = time.time()
        res = run_branches(DEMO_SCENARIO, a.seed, a.t_decision, DEMO_ACTIONS, a.horizon, mode=mode,
                           max_workers=a.workers, keep_digests=True)
        print(f"=== mode={mode}: {len(DEMO_ACTIONS)} branches, {a.workers} workers, wall {time.time() - t0:.1f} s")
        print(summarize(res))
        allres[mode] = res
    if len(allres) == 2:
        same = [r.get("digests") == f.get("digests") for r, f in zip(allres["replay"], allres["fork"])]
        print("replay vs fork: per-branch step digests identical:", same)
    if a.out:
        for res in allres.values():
            for r in res:
                r.pop("digests", None)
        Path(a.out).write_text(json.dumps(allres, indent=1, default=str))
