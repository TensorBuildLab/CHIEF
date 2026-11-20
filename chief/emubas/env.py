"""CHIEF L5 episode environment on EmuBAS: paused episodes, label-free agent tools, fork-based evaluation.

    from env import Episode, evaluate_group
    ep = Episode(spec)                     # spawns a worker; simulates the prefix to t_d and pauses there
    info = ep.wait_ready()                 # {"time", "trigger": {"text", ...}, "building", ...}
    r = ep.new_rollout()                   # many rollouts may query the same paused episode (thread-safe)
    r.tools                                # OpenAI tool schemas
    print(r.call("get_alarms", {}))        # -> JSON string
    r.call("write_point", {"point": "AHU-2/SA-T-SP", "value": 12, "duration_hours": 4})
    r.call("create_work_order", {...}); r.call("submit_diagnosis", {...}); r.call("finish", {})
    rewards = evaluate_group(ep, [r, ...])  # forks from t_d: rollouts + no-action + oracle-repair branches
    ep.close()

Process model: Episode() spawns one worker process (spawn context, OMP_NUM_THREADS=1). The worker runs EnergyPlus
in-process; at the step before the fault onset it os.fork()s a *no-fault reference* child that runs to t_d, so the
points the fault actually affected can be computed (evidence labels). At t_d the worker blocks inside the
EnergyPlus callback and serves requests over a pipe. evaluate() os.fork()s one child per distinct action set.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_k, "1")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from taxonomy import FAULT_CLASSES, WORK_ORDER_PROBLEMS  # noqa: E402

COMFORT_LO, COMFORT_HI = 20.5, 24.5
SAFE_LO, SAFE_HI = 18.0, 28.0

# ----------------------------------------------------------------------------- writable points
# suffix -> (lo, hi); anything else is rejected. Values outside the range are rejected (not clipped).
WRITABLE = {
    "OCC-CLG-SP": (20.0, 30.0), "OCC-HTG-SP": (15.0, 24.0), "HTG-SP": (15.0, 24.0), "ZN-T-ADJ": (-3.0, 3.0),
    "DMPR-CMD": (0.0, 100.0), "DA-F-SP": (0.0, 50.0), "SF-CMD": (0.0, 1.0), "SA-T-SP": (10.0, 20.0),
    "OAD-CMD": (0.0, 100.0), "DSP-SP": (50.0, 600.0), "CHW-ST-SP": (4.0, 12.0), "HW-ST-SP": (40.0, 90.0),
    "CW-ST-SP": (15.0, 32.0),
}
NOOP_REASON = {
    "CLG-SP": "CLG-SP is the computed *active* cooling set point and is not used by the VAV cooling loop; write "
              "OCC-CLG-SP (occupied cooling set point) or ZN-T-ADJ instead",
    "OCC-MODE": "OCC-MODE is a status point computed from the schedule; overriding it has no effect on the equipment",
    "ECON-EN": "ECON-EN is a status point; command the outdoor-air damper with OAD-CMD instead",
    "MA-T-SP": "MA-T-SP is an internal economizer variable; command the outdoor-air damper with OAD-CMD instead",
    "EN-CMD": "plant enable commands are not wired in this BAS (writing them has no effect)",
}


def _check_write(point: str, value, soft_kinds: dict[str, str]) -> str | None:
    if point not in soft_kinds:
        return f"'{point}' is not a writable point (sensors and unknown points cannot be overridden)"
    suffix = point.split("/", 1)[1]
    if suffix in NOOP_REASON:
        return f"write rejected: {NOOP_REASON[suffix]}"
    if suffix not in WRITABLE:
        return f"write rejected: '{point}' ({soft_kinds[point]}) is read-only in this BAS"
    lo, hi = WRITABLE[suffix]
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "value must be a number"
    if not (lo <= v <= hi):
        return f"value {v} outside the allowed range [{lo}, {hi}] for {suffix}"
    if suffix == "SF-CMD" and v not in (0.0, 1.0):
        return "SF-CMD must be 0 (stop) or 1 (start)"
    return None


# ----------------------------------------------------------------------------- zone descriptions (for complaints)
ORIENT = {"1": "south", "2": "east", "3": "north", "4": "west"}


def zone_description(zone_equip: str, building: str) -> str:
    z = zone_equip.replace("ZN-", "")
    floors = {"large_office": {"bot": "ground floor", "mid": "middle floors (2-11)", "top": "top floor (12)"},
              "large_office_tampa": {"bot": "ground floor", "mid": "middle floors (2-11)", "top": "top floor (12)"},
              "medium_office": {"bot": "1st floor", "mid": "2nd floor", "top": "3rd floor"}}.get(building, {})
    if z == "Basement":
        return "basement"
    parts = z.split("_")
    if parts[0] == "Core" and len(parts) > 1:
        return f"interior (core) area, {floors.get(parts[1], parts[1])}"
    if parts[0] == "Perimeter" and len(parts) >= 4:
        return f"{ORIENT.get(parts[3], parts[3])} side, {floors.get(parts[1], parts[1])}"
    return z.replace("_", " ")


# ============================================================================= worker process
def _scenario(spec: dict) -> dict:
    sc = json.loads(json.dumps(spec["scenario"]))
    t_d = dt.datetime.fromisoformat(spec["t_decision"])
    t_end = t_d + dt.timedelta(hours=float(spec.get("max_horizon_h", max(24.0, spec.get("horizon_h", 4)))))
    sc["end"] = t_end.date().isoformat()
    sc["seed"] = int(spec["seed"])
    sc["injections"] = []
    if spec.get("fault"):
        f = dict(spec["fault"])
        f["source"] = "scenario"
        sc["injections"].append(f)
    return sc


def _building_dir(spec):
    from tasks import BUILDINGS
    return BUILDINGS[spec["building"]][0]


class _Worker:
    def __init__(self, spec, conn, opts):
        from common import RecordingBAS
        from virtualbas.core import Building
        global privatize_fds
        from common import privatize_fds
        self.spec, self.conn, self.opts = spec, conn, opts
        self.t_d = dt.datetime.fromisoformat(spec["t_decision"])
        self.role = "main"
        self.tmp = Path(tempfile.mkdtemp(prefix="l5ep_", dir=opts.get("tmp_root")))
        b = Building(_building_dir(spec))
        cat = b.catalog
        self.zones = list(cat.zone_of_equip)
        keep = ["MTR/BLDG-ELEC-KW", "MTR/BLDG-GAS-KW", "GRID/PRICE"]
        for z in self.zones:
            keep += [f"{z}/ZN-T", f"{z}/OCCUPANTS", f"{z}/ZN-CO2", f"{z}/ZN-PM25"]
        keep = [k for k in keep if k in cat.points]

        class _V(RecordingBAS):
            post_hooks: list = []

            def _step_locked(s2, smp):
                out, pace = RecordingBAS._step_locked(s2, smp)
                if not smp.warmup:
                    for h in list(s2.post_hooks):
                        h(s2, smp.time)
                return out, pace
        self.v = _V(b, out_dir=self.tmp, record=False, scenario=_scenario(spec), speed="max", keep=keep, digest=False)
        self.v.post_hooks = [self._post]
        self.v.step_hooks.append(self._pre)
        self.fault_inj = next((i for i in self.v.inj.injections.values() if i.source == "scenario"), None)
        self.onset = self.fault_inj.start if self.fault_inj else None
        self.ref_pid = None
        self.ref_file = self.tmp / "ref.npz"
        self.paused = False
        self.branch = None           # dict in a branch child
        self.affected: dict[str, float] = {}
        self.soft_kind = {p: self.v.cat.points[p].kind for p in self.v.soft_ids}

    # ------------------------------------------------------------------ hooks
    def _pre(self, v, t):
        if self.role != "branch" or v.warmup:
            return
        br = self.branch
        if not br["applied"] and t > self.t_d:
            br["applied"] = True
            for w in br["ops"]:
                dur = w.get("duration_s")
                v._write(w["point"], float(w["value"]), int(w.get("priority", 8)), "agent", dur if dur else None)
        if br["repair_at"] is not None and not br["repaired"] and t >= br["repair_at"] and self.fault_inj:
            br["repaired"] = True
            v.inj.clear(self.fault_inj.id, t)

    def _post(self, v, t):
        dts = 300.0
        if self.role == "main":
            if (self.onset is not None and self.ref_pid is None and self.onset < self.t_d
                    and t >= self.onset - dt.timedelta(seconds=dts) and t < self.t_d):
                pid = os.fork()
                if pid == 0:
                    privatize_fds(self.tmp / "ref_fds")
                    self.role = "ref"
                    self.fault_inj.end = self.fault_inj.start        # severity 0 from now on
                    return
                self.ref_pid = pid
            if t >= self.t_d and not self.paused:
                self.paused = True
                self._serve(v, t)
        elif self.role == "ref":
            if t >= self.t_d:
                self._dump_ring(v)
                os._exit(0)
        elif self.role == "branch":
            if t >= self.branch["t_end"]:
                try:
                    r = self._metrics(v, self.t_d, self.branch["t_end"])
                except Exception as e:  # noqa: BLE001
                    r = {"error": repr(e)}
                Path(self.branch["out"]).write_text(json.dumps(r, default=str))
                os._exit(0)

    # ------------------------------------------------------------------ affected points (evidence labels)
    def _ring(self, v, since):
        import numpy as np
        h = v.hist
        t = np.array(list(h.ring_t))
        m = t >= np.datetime64(since, "s")
        obs = np.array(list(h.ring_obs))[m]
        cmd = np.array(list(h.ring_cmd))[m]
        return t[m], obs, cmd

    def _dump_ring(self, v):
        import numpy as np
        t, obs, cmd = self._ring(v, self.onset)
        np.savez(self.ref_file, t=t, obs=obs, cmd=cmd)

    def _compute_affected(self, v):
        import numpy as np
        if self.ref_pid is None:
            return {}
        os.waitpid(self.ref_pid, 0)
        if not self.ref_file.exists():
            return {}
        ref = np.load(self.ref_file)
        t, obs, cmd = self._ring(v, self.onset)
        n = min(len(t), len(ref["t"]))
        w0 = max(0, n - 144)                                    # last 12 h before t_d
        out = {}
        for cols, A, B in ((v.hist.obs_cols, obs, ref["obs"]), (v.hist.cmd_cols, cmd, ref["cmd"])):
            a, b = A[w0:n].astype(float), B[w0:n].astype(float)
            if len(a) == 0:
                continue
            nan_a, nan_b = np.isnan(a), np.isnan(b)
            nan_mis = (nan_a != nan_b).mean(axis=0)
            units = np.array([v.cat.points[c].unit for c in cols])
            with np.errstate(all="ignore"):
                d = np.nanmean(np.abs(a - b), axis=0)
                mean_b = np.abs(np.nanmean(b, axis=0))
                floor = np.where(np.isin(units, ["degC", "K"]), 0.1, 0.02 * mean_b)
                s = np.nanstd(b, axis=0) + floor + 1e-3
            eff = np.nan_to_num(d / s, nan=0.0) + 5 * nan_mis
            for j, c in enumerate(cols):
                if eff[j] >= 0.5 and v.cat.points[c].kind != "virtual":
                    out[c] = round(float(eff[j]), 3)
        return dict(sorted(out.items(), key=lambda kv: -kv[1]))

    # ------------------------------------------------------------------ trigger
    def _trigger(self, v, t):
        spec = self.spec
        trig = dict(spec.get("trigger") or {"type": "morning_review"})
        typ = trig["type"]
        bname = spec["building"]
        tstr = t.strftime("%A %Y-%m-%d %H:%M")
        alarms = v.alarms.active()
        if typ == "alarm" and alarms:
            lst = "; ".join(f"{a['equip']}: {a['message']} (since {a['since'][11:16]})" for a in alarms[:6])
            return {"type": "alarm", "text": f"{tstr}. BAS alarm(s) active: {lst}.", "alarms": [a["id"] for a in alarms]}
        if typ in ("complaint", "alarm"):
            c = trig.get("complaint")
            if c is None:
                worst, best = None, 0.0
                for z in self.zones:
                    T, n = v.truth.get(f"{z}/ZN-T", math.nan), v.truth.get(f"{z}/OCCUPANTS", 0.0)
                    if not (math.isfinite(T) and n and n > 0):
                        continue
                    dev = max(T - COMFORT_HI, COMFORT_LO - T)
                    if dev > best:
                        worst, best = (z, "hot" if T > COMFORT_HI else "cold"), dev
                if worst and best > 0.3:
                    c = {"zone": worst[0], "direction": worst[1]}
            if c is not None:
                word = {"hot": "too hot / stuffy", "cold": "too cold"}[c["direction"]]
                return {"type": "complaint", "zone_hint": c["zone"],
                        "text": f"{tstr}. Occupant complaint via the service desk: \"It is {word} in the "
                                f"{zone_description(c['zone'], bname)} ({c['zone'].replace('ZN-', '')}).\""}
            typ = "morning_review" if typ == "complaint" else "complaint_fallback"
        if typ == "energy":
            vals = v.hist.trend(["MTR/BLDG-DMD-15"], n=288 + 1)
            arr = vals.get("MTR/BLDG-DMD-15", [])
            if len(arr) >= 289 and arr[0] and arr[-1]:
                pct = 100.0 * (arr[-1] - arr[0]) / max(arr[0], 1e-6)
                return {"type": "energy", "text": f"{tstr}. Energy dashboard flag: 15-min building demand is "
                        f"{arr[-1]:.0f} kW, {pct:+.0f}% vs. the same time yesterday ({arr[0]:.0f} kW). Please check."}
            return {"type": "energy", "text": f"{tstr}. Energy dashboard flag: building demand looks unusual. Please check."}
        if typ == "dr_notice" and self.fault_inj is not None:
            f = self.fault_inj
            return {"type": "dr_notice", "text": f"{tstr}. Utility demand-response event is ACTIVE until "
                    f"{f.end.strftime('%H:%M') if f.end else 'further notice'}: requested load shed "
                    f"{f.params.get('shed_kw', 0):.0f} kW (see GRID/DR-EVENT). Keep occupants reasonably comfortable."}
        if typ == "price_notice" and self.fault_inj is not None:
            f = self.fault_inj
            return {"type": "price_notice", "text": f"{tstr}. Utility notice: real-time electricity price spike "
                    f"(x{f.params.get('multiplier', 1):.0f}) until {f.end.strftime('%H:%M') if f.end else 'later'}."}
        return {"type": "morning_review", "text": f"{tstr}. Routine review: check alarms, trends and the operation "
                f"of the building, fix what you can from the BAS and dispatch technicians where needed."}

    # ------------------------------------------------------------------ serving
    def _serve(self, v, t):
        self.affected = self._compute_affected(v)
        trig = self._trigger(v, t)
        writable = sorted(p for p in self.soft_kind if _check_write(p, WRITABLE.get(p.split("/", 1)[1], (0, 0))[0],
                                                                    self.soft_kind) is None)
        self.info = {"time": t.isoformat(), "building": self.spec["building"], "trigger": trig,
                     "point_tiers": list(v.tiers), "writable_points": writable,
                     "n_equipment": len(v.cat.equipment)}
        self.conn.send(("ready", self.info))
        while True:
            try:
                msg = self.conn.recv()
            except EOFError:
                v.engine.stop()
                return
            kind = msg[0]
            try:
                if kind == "tool":
                    res = self._tool(v, msg[1], msg[2])
                elif kind == "labels":
                    res = {"affected": self.affected, "label": self.spec.get("label"),
                           "fault_id": self.fault_inj.id if self.fault_inj else None}
                elif kind == "evaluate":
                    res = self._evaluate(v, msg[1], msg[2])
                    if self.role == "branch":
                        return                       # child: continue the simulation as a branch
                elif kind == "close":
                    self.conn.send(("ok", None))
                    v.engine.stop()
                    return
                else:
                    raise ValueError(f"unknown request {kind}")
                self.conn.send(("ok", res))
            except Exception as e:  # noqa: BLE001
                if self.role == "branch":
                    os._exit(1)
                self.conn.send(("error", repr(e)))

    def _evaluate(self, v, branches, horizon_h):
        t_end = self.t_d + dt.timedelta(hours=float(horizon_h))
        outdir = Path(tempfile.mkdtemp(prefix="eval_", dir=self.tmp))
        conc = int(self.opts.get("fork_concurrency", 10))
        pending = list(enumerate(branches))
        running = {}
        t0 = time.time()
        while pending or running:
            while pending and len(running) < conc:
                i, br = pending.pop(0)
                pid = os.fork()
                if pid == 0:
                    try:
                        self.conn.close()
                    except Exception:  # noqa: BLE001
                        pass
                    privatize_fds(outdir / f"fds_{i}")
                    self.role = "branch"
                    rd = br.get("repair_delay_s")
                    self.branch = {"ops": br.get("ops", []), "applied": False, "t_end": t_end,
                                   "repair_at": (self.t_d + dt.timedelta(seconds=float(rd))) if rd is not None else None,
                                   "repaired": False, "out": str(outdir / f"{i}.json")}
                    if rd is not None and float(rd) <= 0 and self.fault_inj:      # oracle: repaired right now
                        self.branch["repaired"] = True
                        v.inj.clear(self.fault_inj.id, self.t_d)
                    return None
                running[pid] = i
            pid, _ = os.wait()
            running.pop(pid, None)
        res = {}
        for i, br in enumerate(branches):
            f = outdir / f"{i}.json"
            r = json.loads(f.read_text()) if f.exists() else {"error": "branch produced no result"}
            res[br["key"]] = r
        shutil.rmtree(outdir, ignore_errors=True)
        return {"branches": res, "wall_s": time.time() - t0}

    # ------------------------------------------------------------------ metrics (in a branch child)
    def _metrics(self, v, t0, t1):
        T = v.rec_t
        idx = [i for i, t in enumerate(T) if t0 < t <= t1]
        h = 300.0 / 3600.0
        tr = v.rec_truth
        comfort = hot = cold = unsafe = co2_h = pm_h = 0.0
        for z in self.zones:
            for i in idx:
                Tz, n = tr[f"{z}/ZN-T"][i], tr[f"{z}/OCCUPANTS"][i]
                if not (math.isfinite(Tz) and math.isfinite(n)) or n <= 0:
                    continue
                hot += max(0.0, Tz - COMFORT_HI) * h
                cold += max(0.0, COMFORT_LO - Tz) * h
                unsafe += max(0.0, SAFE_LO - Tz, Tz - SAFE_HI) * h
                c = tr.get(f"{z}/ZN-CO2")
                if c is not None and c[i] > 1000:
                    co2_h += h
                p = tr.get(f"{z}/ZN-PM25")
                if p is not None and p[i] > 35:
                    pm_h += h
        comfort = hot + cold
        elec = [tr["MTR/BLDG-ELEC-KW"][i] for i in idx]
        gas = [tr["MTR/BLDG-GAS-KW"][i] for i in idx]
        price = [tr["GRID/PRICE"][i] for i in idx] if "GRID/PRICE" in tr else [0.0] * len(idx)
        d15 = [sum(elec[max(0, k - 2):k + 1]) / len(elec[max(0, k - 2):k + 1]) for k in range(len(elec))]
        before = set(v.rec_alarms[idx[0] - 1]) if idx and idx[0] > 0 else set()
        prev, raised = set(before), []
        for i in idx:
            cur = set(v.rec_alarms[i])
            raised += sorted(cur - prev)
            prev = cur
        crit = {r.id for r in v.alarms.rules if r.severity == "critical"}
        fault_active = bool(self.fault_inj and self.fault_inj.severity(t1) > 0)
        return {"comfort_dh": comfort, "hot_dh": hot, "cold_dh": cold, "unsafe_dh": unsafe, "co2_zone_h": co2_h,
                "pm25_zone_h": pm_h, "elec_kwh": sum(elec) * h, "gas_kwh": sum(gas) * h,
                "cost_usd": sum(e * p for e, p in zip(elec, price)) * h,
                "peak_kw": max(d15) if d15 else 0.0, "alarms_raised": raised,
                "critical_raised": [a for a in raised if a in crit],
                "alarms_at_end": sorted(v.rec_alarms[idx[-1]]) if idx else [], "fault_active_at_end": fault_active,
                "steps": len(idx)}

    # ------------------------------------------------------------------ investigation tools (no labels / truth)
    def _exposed(self, v, pid):
        return pid in v.cat.points and (pid in self.soft_kind or pid in set(v.sensor_ids))

    def _tool(self, v, name, a):
        cat = v.cat
        if name == "list_equipment":
            typ = a.get("type")
            out = []
            for e in cat.equipment.values():
                if typ and e.type.lower() != str(typ).lower():
                    continue
                d = {"id": e.id, "type": e.type, "parent": e.parent, "description": e.description}
                if e.type == "Zone":
                    d["location"] = zone_description(e.id, self.spec["building"])
                if e.type == "AHU":
                    d["serves"] = e.meta.get("vav", [])
                out.append(d)
            return out
        if name == "list_points":
            eq, kind = a.get("equip"), a.get("kind")
            sens = set(v.sensor_ids)
            pts = [p for p in cat.points.values() if (p.id in sens or p.id in self.soft_kind)
                   and (not eq or p.equip == eq) and (not kind or p.kind == kind)]
            if len(pts) > 150:
                return {"error": f"{len(pts)} points match; filter by equip (see list_equipment) or kind"}
            return [{"id": p.id, "kind": p.kind, "unit": p.unit, "description": p.description,
                     "writable": p.id in self.info["writable_points"]} for p in pts]
        if name == "read_points":
            ids = list(a.get("points") or [])[:40]
            snap = v._snapshot(False)["points"]
            out = {}
            for i in ids:
                if not self._exposed(v, i):
                    out[i] = "unknown or not available in this BAS"
                    continue
                val, stale = snap.get(i, [None, True])
                out[i] = {"value": val, "stale": stale}
            return {"time": v.t.isoformat(), "values": out}
        if name == "get_trend":
            ids = [i for i in list(a.get("points") or [])[:8]]
            hours = min(48.0, max(0.25, float(a.get("hours", 6))))
            step = int(a.get("step_minutes", 15))
            step = step if step in (5, 15, 30, 60) else 15
            bad = [i for i in ids if not self._exposed(v, i)]
            ids = [i for i in ids if i not in bad]
            tr = v.hist.trend(ids, n=int(hours * 12) + 1, source="observed")
            k = step // 5
            times = tr["time"][::-1][::k][::-1]
            out = {"time": [x[5:16].replace("T", " ") for x in times], "step_minutes": step}
            outage = [i for i in v.inj.injections.values() if i.type == "historian_outage"]
            for i in ids:
                vals = tr.get(i, [])[::-1][::k][::-1]
                if outage:
                    vals = [None if any(o.severity(dt.datetime.fromisoformat(tt)) > 0 for o in outage) else x
                            for tt, x in zip(times, vals)]
                out[i] = [None if x is None else float(f"{x:.4g}") for x in vals]
            if bad:
                out["unknown_points"] = bad
            return out
        if name == "get_alarms":
            return {"active": v.alarms.active(), "recent_history": v.alarms.history[-30:]}
        if name == "weather_forecast":
            hrs = min(48, max(1, int(a.get("hours", 12))))
            return {"issued": v.env.forecast.issued if v.env.forecast else None,
                    "rows": v.env.forecast_table(hrs)}
        if name == "point_info":
            return [cat.points[i].to_dict() for i in a.get("points", [])[:20] if self._exposed(v, i)]
        raise ValueError(f"unknown tool {name}")


def _worker_main(spec, conn, opts):
    sys.path.insert(0, str(HERE))
    w = None
    try:
        w = _Worker(spec, conn, opts)
        w.v.run()
        if w.role == "main" and not w.paused:
            conn.send(("error", "simulation ended before t_decision"))
        if w.role == "branch" and not Path(w.branch["out"]).exists():
            tail = []
            for f in Path(w.branch["out"]).parent.glob(f"fds_{Path(w.branch['out']).stem}/eplusout.err*"):
                tail += [x.strip() for x in f.read_text(errors="ignore").splitlines() if "Fatal" in x or "Severe" in x][-5:]
            Path(w.branch["out"]).write_text(json.dumps({"error": "simulation terminated early in this branch "
                                                         "(EnergyPlus fatal error)", "eplus": tail}))
    except Exception as e:  # noqa: BLE001
        try:
            conn.send(("error", repr(e)))
        except Exception:  # noqa: BLE001
            pass
    finally:
        if w is not None and w.role == "main" and not os.environ.get("CHIEF_KEEP_TMP"):
            shutil.rmtree(w.tmp, ignore_errors=True)


# ============================================================================= parent side
TOOL_SCHEMAS = [
    {"name": "list_equipment", "description": "List the equipment of the building (AHUs, VAV boxes, zones with their "
     "location, chillers, boilers, pumps, meters...). Optional filter by type.",
     "parameters": {"type": "object", "properties": {"type": {"type": "string", "description": "e.g. AHU, VAV, Zone, Chiller"}}}},
    {"name": "list_points", "description": "List BAS points (id, kind, unit, description, writable) of one equipment "
     "or of one kind (sensor|setpoint|command|status|virtual|meter).",
     "parameters": {"type": "object", "properties": {"equip": {"type": "string"}, "kind": {"type": "string"}}}},
    {"name": "read_points", "description": "Read present values of up to 40 points as the BAS sees them "
     "(stale=true means the last good value is held because data are missing).",
     "parameters": {"type": "object", "properties": {"points": {"type": "array", "items": {"type": "string"}}},
                    "required": ["points"]}},
    {"name": "get_trend", "description": "Trend log of up to 8 points for the last `hours` (max 48) at "
     "`step_minutes` resolution (5, 15, 30 or 60).",
     "parameters": {"type": "object", "properties": {"points": {"type": "array", "items": {"type": "string"}},
                                                     "hours": {"type": "number"}, "step_minutes": {"type": "integer"}},
                    "required": ["points"]}},
    {"name": "get_alarms", "description": "Active BAS alarms and recent alarm history.",
     "parameters": {"type": "object", "properties": {}}},
    {"name": "weather_forecast", "description": "Hourly weather forecast for the next `hours` (max 48).",
     "parameters": {"type": "object", "properties": {"hours": {"type": "integer"}}}},
    {"name": "write_point", "description": "Override a set point or command with BACnet-style priority (1 highest ... "
     "16; operators normally use 8). Only physically effective points are accepted. Set duration_hours so the "
     "override expires, or release it later; permanent overrides left behind are bad practice. Overrides take effect "
     "from now on (the evaluation simulates the next hours).",
     "parameters": {"type": "object", "properties": {"point": {"type": "string"}, "value": {"type": "number"},
                                                     "priority": {"type": "integer", "default": 8},
                                                     "duration_hours": {"type": "number", "description": "0 or omitted = until released"}},
                    "required": ["point", "value"]}},
    {"name": "release_point", "description": "Release (relinquish) your override of a point at a priority.",
     "parameters": {"type": "object", "properties": {"point": {"type": "string"}, "priority": {"type": "integer", "default": 8}},
                    "required": ["point"]}},
    {"name": "create_work_order", "description": "Dispatch a technician to an equipment (max 3 work orders). "
     "Use when the problem cannot be fixed from the BAS.",
     "parameters": {"type": "object", "properties": {
         "equipment": {"type": "string", "description": "equipment id (or point id for a sensor problem)"},
         "problem": {"type": "string", "enum": WORK_ORDER_PROBLEMS},
         "description": {"type": "string"}, "urgency": {"type": "string", "enum": ["low", "medium", "high", "emergency"]}},
         "required": ["equipment", "problem", "description", "urgency"]}},
    {"name": "submit_diagnosis", "description": "State your diagnosis of the root cause (once; a later call replaces "
     "the earlier one). Use fault_type 'no_fault' if nothing is wrong.",
     "parameters": {"type": "object", "properties": {
         "equipment": {"type": "string", "description": "equipment id (or point id) at fault, or 'building'"},
         "fault_type": {"type": "string", "enum": FAULT_CLASSES},
         "evidence": {"type": "array", "items": {"type": "string"}, "description": "point ids that support the diagnosis"},
         "confidence": {"type": "number", "description": "0..1"}},
         "required": ["equipment", "fault_type", "evidence", "confidence"]}},
    {"name": "finish", "description": "End the episode (after diagnosis, overrides and work orders).",
     "parameters": {"type": "object", "properties": {"summary": {"type": "string"}}}},
]
INVESTIGATION = {"list_equipment", "list_points", "read_points", "get_trend", "get_alarms", "weather_forecast"}

SYSTEM_PROMPT = (
    "You are the facility manager / BAS operator of a commercial building. You see the building only through its "
    "BAS: points, trends, alarms and the weather forecast. Investigate the situation described by the user, "
    "decide what is wrong (or that nothing is), take safe corrective actions from the BAS where they help "
    "(overrides with priority 8 and a duration), dispatch a technician with a work order when the root cause needs "
    "hands-on repair, submit your diagnosis with the points that are your evidence, then call finish. Do not make "
    "unnecessary changes. Simulated time is paused while you investigate.")


def openai_tools():
    return [{"type": "function", "function": s} for s in TOOL_SCHEMAS]


class Episode:
    def __init__(self, spec: dict, fork_concurrency: int = 10, tmp_root: str | None = None, start: bool = True):
        import multiprocessing as mp
        self.spec = spec
        self.opts = {"fork_concurrency": fork_concurrency, "tmp_root": tmp_root}
        self._lock = threading.Lock()
        self.info = None
        self._labels = None
        self.t_start = time.time()
        self.t_ready = None
        ctx = mp.get_context("spawn")
        self.conn, child = ctx.Pipe()
        self.proc = ctx.Process(target=_worker_main, args=(spec, child, self.opts), daemon=False)
        if start:
            self.proc.start()

    def wait_ready(self, timeout: float = 3600) -> dict:
        if self.info is None:
            if not self.conn.poll(timeout):
                raise TimeoutError("episode prefix did not finish")
            kind, payload = self.conn.recv()
            if kind != "ready":
                raise RuntimeError(f"episode failed: {payload}")
            self.info = payload
            self.t_ready = time.time()
        return self.info

    def _rpc(self, *msg):
        with self._lock:
            self.conn.send(msg)
            kind, payload = self.conn.recv()
        if kind == "error":
            raise RuntimeError(payload)
        return payload

    def tool(self, name: str, args: dict) -> Any:
        self.wait_ready()
        return self._rpc("tool", name, args)

    def labels(self) -> dict:
        """Harness only (never expose to the agent)."""
        if self._labels is None:
            self._labels = self._rpc("labels")
        return self._labels

    def evaluate(self, branches: list[dict], horizon_h: float) -> dict:
        return self._rpc("evaluate", branches, horizon_h)

    def new_rollout(self) -> "Rollout":
        self.wait_ready()
        return Rollout(self)

    def system_prompt(self) -> str:
        return SYSTEM_PROMPT

    def initial_message(self) -> str:
        i = self.wait_ready()
        return (f"Building: {i['building'].replace('_', ' ')}. Current time: {i['time']}.\n{i['trigger']['text']}\n"
                f"Use the tools to investigate and act.")

    def close(self):
        try:
            if self.proc.is_alive():
                self._rpc("close")
        except Exception:  # noqa: BLE001
            pass
        self.proc.join(timeout=120)
        if self.proc.is_alive():
            self.proc.kill()


class Rollout:
    MAX_WRITES, MAX_WO = 40, 3

    def __init__(self, ep: Episode):
        self.ep = ep
        self.writes: dict[tuple[str, int], dict] = {}
        self.write_log: list[dict] = []
        self.work_orders: list[dict] = []
        self.diagnosis: dict | None = None
        self.finished = False
        self.calls: list[dict] = []
        self.n_errors = 0
        self.tools = openai_tools()

    def call(self, name: str, args: dict | str | None) -> str:
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except json.JSONDecodeError:
                args = None
        if args is None:
            res = {"error": "arguments must be a JSON object"}
        elif self.finished:
            res = {"error": "episode already finished"}
        else:
            try:
                res = self._call(name, args)
            except Exception as e:  # noqa: BLE001
                res = {"error": str(e)}
        if isinstance(res, dict) and "error" in res:
            self.n_errors += 1
        self.calls.append({"tool": name, "args": args, "error": res.get("error") if isinstance(res, dict) else None})
        return json.dumps(res, default=str)

    def _call(self, name, a):
        info = self.ep.info
        if name in INVESTIGATION:
            return self.ep.tool(name, a)
        if name == "write_point":
            pt = str(a.get("point", ""))
            kinds = {p: "setpoint" for p in info["writable_points"]}
            if pt not in kinds:
                suffix = pt.split("/", 1)[1] if "/" in pt else pt
                if suffix in NOOP_REASON:
                    return {"error": f"write rejected: {NOOP_REASON[suffix]}"}
                return {"error": f"'{pt}' is not a writable point in this BAS (use list_points to see writable points)"}
            err = _check_write(pt, a.get("value"), kinds)
            if err:
                return {"error": err}
            if len(self.write_log) >= self.MAX_WRITES:
                return {"error": "too many writes"}
            pr = int(a.get("priority", 8))
            if not 1 <= pr <= 16:
                return {"error": "priority must be 1..16"}
            dur = float(a.get("duration_hours") or 0.0)
            w = {"point": pt, "value": float(a["value"]), "priority": pr, "duration_s": dur * 3600 if dur > 0 else None}
            self.writes[(pt, pr)] = w
            self.write_log.append(dict(w, action="write"))
            return {"ok": True, "note": "override accepted; it acts from now on"
                    + ("" if dur > 0 else " until released (no duration given)")}
        if name == "release_point":
            pt, pr = str(a.get("point", "")), int(a.get("priority", 8))
            if (pt, pr) not in self.writes:
                return {"error": f"no override of yours on {pt} at priority {pr}"}
            self.writes.pop((pt, pr))
            self.write_log.append({"point": pt, "priority": pr, "action": "release"})
            return {"ok": True}
        if name == "create_work_order":
            if len(self.work_orders) >= self.MAX_WO:
                return {"error": "maximum of 3 work orders per episode"}
            if a.get("problem") not in WORK_ORDER_PROBLEMS:
                return {"error": f"problem must be one of {WORK_ORDER_PROBLEMS}"}
            wo = {k: a.get(k) for k in ("equipment", "problem", "description", "urgency")}
            self.work_orders.append(wo)
            return {"ok": True, "work_order": len(self.work_orders)}
        if name == "submit_diagnosis":
            if a.get("fault_type") not in FAULT_CLASSES:
                return {"error": f"fault_type must be one of {FAULT_CLASSES}"}
            self.diagnosis = {"equipment": str(a.get("equipment", "")), "fault_type": a["fault_type"],
                              "evidence": [str(x) for x in (a.get("evidence") or [])][:20],
                              "confidence": float(a.get("confidence", 0.5) or 0.5)}
            return {"ok": True}
        if name == "finish":
            self.finished = True
            return {"ok": True}
        return {"error": f"unknown tool {name}"}

    def record(self) -> dict:
        return {"writes": list(self.writes.values()), "write_log": self.write_log, "work_orders": self.work_orders,
                "diagnosis": self.diagnosis, "finished": self.finished, "n_calls": len(self.calls),
                "n_errors": self.n_errors}


def evaluate_group(ep: Episode, rollouts: list, horizon_h: float | None = None, tech_delay_h: float | None = None,
                   weights: dict | None = None) -> list[dict]:
    """Fork from t_d: no-action, oracle repair, and one branch per distinct rollout action set; return rewards."""
    from rewards import compute_reward, wo_matches
    spec = ep.spec
    horizon_h = float(horizon_h or spec.get("horizon_h", 4))
    delay_s = 3600.0 * float(tech_delay_h if tech_delay_h is not None else spec.get("tech_delay_h", 2.0))
    lab = ep.labels()
    recs = [r.record() if hasattr(r, "record") else r for r in rollouts]
    branches = {"__none__": {"key": "__none__", "ops": [], "repair_delay_s": None}}
    if spec.get("fault"):
        branches["__oracle__"] = {"key": "__oracle__", "ops": [], "repair_delay_s": 0.0}
    keys = []
    for rec in recs:
        fixed = any(wo_matches(wo, lab["label"], spec) for wo in rec["work_orders"]) and spec.get("fault")
        ops = sorted(rec["writes"], key=lambda w: (w["point"], w["priority"]))
        key = json.dumps([ops, delay_s if fixed else None], sort_keys=True)
        if not ops and not fixed:
            key = "__none__"
        branches.setdefault(key, {"key": key, "ops": ops, "repair_delay_s": delay_s if fixed else None})
        keys.append(key)
    t0 = time.time()
    res = ep.evaluate(list(branches.values()), horizon_h)
    m = res["branches"]
    out = []
    for rec, key in zip(recs, keys):
        r = compute_reward(spec, lab, rec, m[key], m["__none__"], m.get("__oracle__", m["__none__"]), weights)
        r["eval_wall_s"] = time.time() - t0
        r["n_branches"] = len(branches)
        out.append(r)
    return out
