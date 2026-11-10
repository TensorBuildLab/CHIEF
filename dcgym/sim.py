"""Run one closed-loop DC-Gym episode (one data center, one weather year).

    python -m dcgym.sim SEED OUTDIR

Writes OUTDIR/ep_<seed>.parquet (one row per zone timestep: BAS points, actions,
exogenous inputs, fault labels) and OUTDIR/ep_<seed>.json (design, faults, point
catalog with Brick classes, summary KPIs).
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time

import numpy as np

sys.path.insert(0, "/srv/data1/EnergyPlus-22-2-0")
from pyenergyplus.api import EnergyPlusAPI  # noqa: E402

from . import design as D  # noqa: E402
from . import policies as P  # noqa: E402
from . import traces as T  # noqa: E402

# ---------------------------------------------------------------- point catalog
# id: (variable name, key, unit, brick class, equipment)
H = ["DataHall1", "DataHall2"]
POINTS = {
    "oa_tdb": ("Site Outdoor Air Drybulb Temperature", "Environment", "degC", "Outside_Air_Temperature_Sensor", "site"),
    "oa_twb": ("Site Outdoor Air Wetbulb Temperature", "Environment", "degC", "Outside_Air_Wet_Bulb_Temperature_Sensor", "site"),
    "oa_rh": ("Site Outdoor Air Relative Humidity", "Environment", "%", "Outside_Air_Humidity_Sensor", "site"),
}
for i, h in enumerate(H, 1):
    POINTS.update({
        f"h{i}_it_power": ("ITE CPU Electricity Rate", f"{h} ITE", "W", "Electric_Power_Sensor", f"{h}_ITE"),
        f"h{i}_itfan_power": ("ITE Fan Electricity Rate", f"{h} ITE", "W", "Electric_Power_Sensor", f"{h}_ITE"),
        f"h{i}_ups_loss": ("ITE UPS Electricity Rate", f"{h} ITE", "W", "Electric_Power_Sensor", f"{h}_UPS"),
        f"h{i}_ite_inlet_t": ("ITE Air Inlet Dry-Bulb Temperature", f"{h} ITE", "degC", "Air_Temperature_Sensor", f"{h}_ITE"),
        f"h{i}_return_t": ("Zone Air Temperature", h, "degC", "Return_Air_Temperature_Sensor", f"{h}_CRAH"),
        f"h{i}_sat": ("System Node Temperature", f"{h} CRAH Supply Outlet Node", "degC", "Supply_Air_Temperature_Sensor", f"{h}_CRAH"),
        f"h{i}_fan_power": ("Fan Electricity Rate", f"{h} CRAH Fan", "W", "Electric_Power_Sensor", f"{h}_CRAH_Fan"),
        f"h{i}_airflow": ("Fan Air Mass Flow Rate", f"{h} CRAH Fan", "kg/s", "Supply_Air_Flow_Sensor", f"{h}_CRAH_Fan"),
        f"h{i}_coil_load": ("Cooling Coil Total Cooling Rate", f"{h} CRAH CHW Coil", "W", "Thermal_Power_Sensor", f"{h}_CRAH_Coil"),
        f"h{i}_coil_chw_flow": ("System Node Mass Flow Rate", f"{h} CRAH CHW Coil Water Inlet", "kg/s", "Chilled_Water_Flow_Sensor", f"{h}_CRAH_Coil"),
    })
POINTS.update({
    "chw_supply_t": ("System Node Temperature", "CHW Supply Outlet Node", "degC", "Chilled_Water_Supply_Temperature_Sensor", "CHW_Loop"),
    "chw_return_t": ("System Node Temperature", "CHW Supply Inlet Node", "degC", "Chilled_Water_Return_Temperature_Sensor", "CHW_Loop"),
    "chw_flow": ("System Node Mass Flow Rate", "CHW Supply Outlet Node", "kg/s", "Chilled_Water_Flow_Sensor", "CHW_Loop"),
    "chw_pump_power": ("Pump Electricity Rate", "CHW Primary Pump", "W", "Electric_Power_Sensor", "CHW_Pump"),
    "cw_supply_t": ("System Node Temperature", "CW Supply Outlet Node", "degC", "Condenser_Water_Supply_Temperature_Sensor", "CW_Loop"),
    "cw_return_t": ("System Node Temperature", "CW Supply Inlet Node", "degC", "Condenser_Water_Return_Temperature_Sensor", "CW_Loop"),
    "cw_flow": ("System Node Mass Flow Rate", "CW Supply Outlet Node", "kg/s", "Condenser_Water_Flow_Sensor", "CW_Loop"),
    "cw_pump_power": ("Pump Electricity Rate", "CW Pump", "W", "Electric_Power_Sensor", "CW_Pump"),
    "tower_fan_power": ("Cooling Tower Fan Electricity Rate", "Tower 1", "W", "Electric_Power_Sensor", "Cooling_Tower"),
    "tower_fan_speed": ("Cooling Tower Fan Speed Ratio", "Tower 1", "-", "Speed_Sensor", "Cooling_Tower"),
    "tower_cells_on": ("Cooling Tower Operating Cells Count", "Tower 1", "-", "Status", "Cooling_Tower"),
    "tower_heat": ("Cooling Tower Heat Transfer Rate", "Tower 1", "W", "Thermal_Power_Sensor", "Cooling_Tower"),
    "tower_makeup": ("Cooling Tower Make Up Water Volume Flow Rate", "Tower 1", "m3/s", "Water_Flow_Sensor", "Cooling_Tower"),
    "tower_evap": ("Cooling Tower Water Evaporation Volume Flow Rate", "Tower 1", "m3/s", "Water_Flow_Sensor", "Cooling_Tower"),
    "tower_blowdown": ("Cooling Tower Water Blowdown Volume Flow Rate", "Tower 1", "m3/s", "Water_Flow_Sensor", "Cooling_Tower"),
})
for k in (1, 2, 3):
    c = f"Chiller {k}"
    POINTS.update({
        f"ch{k}_power": ("Chiller Electricity Rate", c, "W", "Electric_Power_Sensor", f"Chiller_{k}"),
        f"ch{k}_plr": ("Chiller Part Load Ratio", c, "-", "Load_Sensor", f"Chiller_{k}"),
        f"ch{k}_evap_q": ("Chiller Evaporator Cooling Rate", c, "W", "Thermal_Power_Sensor", f"Chiller_{k}"),
        f"ch{k}_chw_out_t": ("Chiller Evaporator Outlet Temperature", c, "degC", "Leaving_Chilled_Water_Temperature_Sensor", f"Chiller_{k}"),
        f"ch{k}_cw_in_t": ("Chiller Condenser Inlet Temperature", c, "degC", "Entering_Condenser_Water_Temperature_Sensor", f"Chiller_{k}"),
        f"ch{k}_cw_out_t": ("Chiller Condenser Outlet Temperature", c, "degC", "Leaving_Condenser_Water_Temperature_Sensor", f"Chiller_{k}"),
    })
SETPOINTS = {  # read back the setpoint actually on the node
    "chw_sp": ("System Node Setpoint Temperature", "CHW Supply Outlet Node", "degC", "Chilled_Water_Supply_Temperature_Setpoint", "CHW_Loop"),
    "cw_sp": ("System Node Setpoint Temperature", "CW Supply Outlet Node", "degC", "Condenser_Water_Temperature_Setpoint", "CW_Loop"),
    "h1_sat_sp": ("System Node Setpoint Temperature", "DataHall1 CRAH Supply Outlet Node", "degC", "Supply_Air_Temperature_Setpoint", "DataHall1_CRAH"),
    "h2_sat_sp": ("System Node Setpoint Temperature", "DataHall2 CRAH Supply Outlet Node", "degC", "Supply_Air_Temperature_Setpoint", "DataHall2_CRAH"),
}
ALLPTS = {**POINTS, **SETPOINTS}

TOPOLOGY = [  # brick:feeds (upstream -> downstream)
    ("Cooling_Tower", "CW_Loop"), ("CW_Pump", "CW_Loop"), ("CW_Loop", "Chiller_1"), ("CW_Loop", "Chiller_2"),
    ("CW_Loop", "Chiller_3"), ("Chiller_1", "CHW_Loop"), ("Chiller_2", "CHW_Loop"), ("Chiller_3", "CHW_Loop"),
    ("CHW_Pump", "CHW_Loop"), ("CHW_Loop", "DataHall1_CRAH_Coil"), ("CHW_Loop", "DataHall2_CRAH_Coil"),
    ("DataHall1_CRAH_Coil", "DataHall1_CRAH"), ("DataHall2_CRAH_Coil", "DataHall2_CRAH"),
    ("DataHall1_CRAH_Fan", "DataHall1_CRAH"), ("DataHall2_CRAH_Fan", "DataHall2_CRAH"),
    ("DataHall1_CRAH", "DataHall1_ITE"), ("DataHall2_CRAH", "DataHall2_ITE"),
]
EQUIP_CLASS = {"Cooling_Tower": "Cooling_Tower", "CW_Loop": "Condenser_Water_Loop", "CW_Pump": "Condenser_Water_Pump",
               "CHW_Loop": "Chilled_Water_Loop", "CHW_Pump": "Chilled_Water_Pump", "Chiller_1": "Centrifugal_Chiller",
               "Chiller_2": "Centrifugal_Chiller", "Chiller_3": "Centrifugal_Chiller", "site": "Site"}
for h in H:
    EQUIP_CLASS.update({f"{h}_CRAH": "CRAH", f"{h}_CRAH_Fan": "Supply_Fan", f"{h}_CRAH_Coil": "Chilled_Water_Coil",
                        f"{h}_ITE": "Equipment", f"{h}_UPS": "Uninterruptible_Power_Supply"})

# sensor-offset faults: (fault, target) -> measured point that carries the offset
OFFSET_POINT = {"chw_sensor_offset": lambda t: f"ch{t.split()[-1]}_chw_out_t", "cw_sensor_offset": lambda t: "cw_supply_t",
                "sat_sensor_offset": lambda t: f"h{t[-1]}_sat"}


def run_episode(seed, outdir, climates=None, fault_rate=0.7, design=None, retries=3, version=0, **kw):
    """Run one episode; if tower UA autosizing fails (small approach in mild climates), widen the approach."""
    d = design or D.sample_design(seed, climates, fault_rate=fault_rate, version=version)
    for attempt in range(retries + 1):
        m = _run_once(seed, outdir, d, **kw)
        if m["steps"] > 0 or not m.get("tower_ua_failed"):
            m["sizing_retries"] = attempt
            return m
        d.approach = round(d.approach + 0.7, 2)
    m["sizing_retries"] = retries
    return m


def _run_once(seed, outdir, d, keep_eplus=False, policy_weights=None, trace_family=None, tag=None, const_action=None):
    t0 = time.time()
    rng = np.random.default_rng(seed + 7919)
    os.makedirs(outdir, exist_ok=True)
    work = tempfile.mkdtemp(prefix=f"dcg{seed}_", dir=os.environ.get("DCGYM_TMP", "/dev/shm"))
    idf = os.path.join(work, "in.idf")
    D.write_idf(d, idf)
    spd = d.timestep
    n = 365 * 24 * spd
    fam = trace_family or rng.choice(T.FAMILIES, p=[0.25, 0.25, 0.2, 0.1, 0.2])
    util = T.make_trace(fam, n, spd, rng)
    rho = rng.uniform(0.3, 0.95)              # hall 2 shares the site trend, with its own variation
    util2 = np.clip(rho * util + (1 - rho) * T.make_trace(fam, n, spd, rng), 0.05, 1.0)
    bounds = P.Bounds(d.plant, d.t_chw, d.t_supply)
    sched = P.ConstSchedule(bounds, const_action) if const_action else P.Schedule(bounds, rng, spd, n, policy_weights)

    api = EnergyPlusAPI()
    x, rt = api.exchange, api.runtime
    st = api.state_manager.new_state()
    for vid, (var, key, *_r) in ALLPTS.items():
        x.request_variable(st, var, key)
    h = {}
    cols = list(ALLPTS)
    data = np.full((n, len(cols)), np.nan, dtype=np.float32)
    act = np.full((n, 3), np.nan, dtype=np.float32)
    pol_idx = np.zeros(n, dtype=np.int8)
    fault_lab = np.zeros((n, max(len(d.faults), 1)), dtype=np.float32)
    S = {"k": 0, "chw_max_flow": 0.0, "pending": None, "err": None}
    pnames = list(P.REGISTRY)

    def handles(s):
        for vid, (var, key, *_r) in ALLPTS.items():
            h[vid] = x.get_variable_handle(s, var, key)
        A = {"chw": ("Schedule:Compact", "Schedule Value", "CHW Supply Setpoint"),
             "sat": ("Schedule:Compact", "Schedule Value", "CRAH Supply Air Setpoint"),
             "util": ("Schedule:Compact", "Schedule Value", "ITE CPU Utilization"),
             "util2": ("Schedule:Compact", "Schedule Value", "ITE CPU Utilization 2"),
             "cw": ("Schedule:Compact", "Schedule Value", "CW Supply Setpoint"),
             "zsp": ("Schedule:Compact", "Schedule Value", "Zone Cooling Setpoint"),
             "recirc": ("Curve", "Curve Result", "ITE Recirc fLoadTemp"),
             "pump": ("Pump", "Pump Mass Flow Rate", "CHW Primary Pump")}
        for k in (1, 2, 3):   # branch on/off works at begin-timestep; component on/off does not (tested)
            A[f"ch{k}"] = ("Supply Side Branch", "On/Off Supervisory", f"CHW Chiller{k} Branch")
        A["ua_wb"] = ("Curve", "Curve Result", "Merkel UA fWetbulbDifference")
        for hh in H:
            A[f"fan_{hh}"] = ("Fan", "Fan Total Efficiency", f"{hh} CRAH Fan")
        for i, f in enumerate(d.faults):
            if D.FAULTS[f["name"]]["kind"] == "idf":
                A[f"fault{i}"] = ("Schedule:Compact", "Schedule Value", f"Fault {i} Availability")
        for k, (a, b, c) in A.items():
            h["A_" + k] = x.get_actuator_handle(s, a, b, c)
        missing = [k for k, v in h.items() if v < 0]
        if missing:
            S["err"] = "missing handles: " + ",".join(missing)
        h["ok"] = True

    def active_faults(k):
        day = k / (24 * spd)
        return [(i, f) for i, f in enumerate(d.faults) if f["start_day"] <= day < f["end_day"]]

    def in_run(s):
        return (not x.warmup_flag(s)) and x.kind_of_sim(s) == 3

    def obs_now(s):
        return {"oa_twb": x.get_variable_value(s, h["oa_twb"]),
                "ite_inlet_max": max(x.get_variable_value(s, h["h1_ite_inlet_t"]),
                                     x.get_variable_value(s, h["h2_ite_inlet_t"]))}

    def before_predictor(s):           # schedules + component actuators (start of each system timestep)
        if not x.api_data_fully_ready(s):
            return
        if "ok" not in h:
            handles(s)
        if not in_run(s) or S["k"] >= n:
            return
        k = S["k"]
        if S["pending"] is None or S["pending"][0] != k:
            (chw, sat, cw), pname = sched.act(k, obs_now(s))
            S["pending"] = (k, chw, sat, cw, pname)
        _, chw, sat, cw, pname = S["pending"]
        x.set_actuator_value(s, h["A_chw"], chw)
        o, lo, hi = d.cw_reset
        cw_t = cw if cw is not None else min(max(x.get_variable_value(s, h["oa_twb"]) + o, lo), hi)   # design WB reset
        for _, f in active_faults(k):
            if f["name"] == "cw_sensor_offset":   # controller sees T + offset -> true T = setpoint - offset
                cw_t -= f["severity"]
        x.set_actuator_value(s, h["A_cw"], cw_t)
        x.set_actuator_value(s, h["A_sat"], sat)
        if d.version >= 1:              # return/hot-aisle setpoint keeps the design rack dT
            x.set_actuator_value(s, h["A_zsp"], sat + (d.t_return_sp - d.t_supply))
        x.set_actuator_value(s, h["A_util"], float(util[k]))
        x.set_actuator_value(s, h["A_util2"], float(util2[k]))
        af = active_faults(k)
        names = {f["name"]: (i, f) for i, f in af}
        for i, f in enumerate(d.faults):
            if D.FAULTS[f["name"]]["kind"] == "idf":
                x.set_actuator_value(s, h[f"A_fault{i}"], 1.0 if (i, f) in af else 0.0)
        for kk in (1, 2, 3):
            trip = "chiller_trip" in names and names["chiller_trip"][1]["target"] == f"Chiller {kk}"
            if trip:
                x.set_actuator_value(s, h[f"A_ch{kk}"], 0.0)
            else:
                x.reset_actuator(s, h[f"A_ch{kk}"])
        for i, hh in enumerate(H):
            f = names.get("crah_fan_degrade")
            if f and f[1]["target"] == hh:
                x.set_actuator_value(s, h[f"A_fan_{hh}"], 0.65 * f[1]["severity"])
            else:
                x.reset_actuator(s, h[f"A_fan_{hh}"])
        f = names.get("it_recirc_increase")
        if f:
            x.set_actuator_value(s, h["A_recirc"], f[1]["severity"])
        else:
            x.reset_actuator(s, h["A_recirc"])
        f = names.get("tower_fouling")
        if f:   # UA(dWB) = 1 + 0.0081 (WB_design - WB) clipped to [0.85, 1.3], times the UA reduction factor
            dwb = min(max(d.tower_design_wb - x.get_variable_value(s, h["oa_twb"]), -10.0), 25.0)
            x.set_actuator_value(s, h["A_ua_wb"], f[1]["severity"] * min(max(1 + 0.0081 * dwb, 0.85), 1.3))
        else:
            x.reset_actuator(s, h["A_ua_wb"])
        f = names.get("chw_pump_stuck")
        if f and S["chw_max_flow"] > 0:
            x.set_actuator_value(s, h["A_pump"], f[1]["severity"] * S["chw_max_flow"])
        else:
            x.reset_actuator(s, h["A_pump"])

    def end_zone(s):
        if "ok" not in h or not in_run(s) or S["k"] >= n:
            return
        k = S["k"]
        row = data[k]
        for j, c in enumerate(cols):
            row[j] = x.get_variable_value(s, h[c])
        _, chw, sat, cw, pname = S["pending"] if S["pending"] else (k, np.nan, np.nan, None, "fixed")
        act[k] = (chw, sat, np.nan if cw is None else cw)
        pol_idx[k] = pnames.index(pname)
        for i, f in active_faults(k):
            fault_lab[k, i] = f["severity"]
        if not active_faults(k) or "chw_pump_stuck" not in [f["name"] for _, f in active_faults(k)]:
            S["chw_max_flow"] = max(S["chw_max_flow"], float(row[cols.index("chw_flow")]))
        S["k"] = k + 1

    rt.callback_begin_system_timestep_before_predictor(st, before_predictor)
    rt.callback_end_zone_timestep_after_zone_reporting(st, end_zone)
    rt.set_console_output_status(st, False)
    code = rt.run_energyplus(st, ["-w", d.epw, "-d", work, idf])
    api.state_manager.delete_state(st)
    nrun = S["k"]
    errtail = ""
    try:
        errtxt = open(os.path.join(work, "eplusout.err"), errors="ignore").read()
        errtail = errtxt[-400:]
        n_severe = errtxt.count("** Severe  **")
        ua_failed = "cooling tower UA failed" in errtxt or "calculating tower free convection UA" in errtxt
    except OSError:
        n_severe, ua_failed = -1, False

    # measured values: sensor offsets show up on the faulty sensor
    meas = data.copy()
    for i, f in enumerate(d.faults):
        if f["name"] in OFFSET_POINT:
            j = cols.index(OFFSET_POINT[f["name"]](f["target"]))
            on = fault_lab[:, i] != 0
            meas[on, j] += f["severity"]

    import pandas as pd
    df = pd.DataFrame(meas[:nrun], columns=cols)
    df.insert(0, "step", np.arange(nrun, dtype=np.int32))
    df["act_chw_sp"], df["act_sat_sp"], df["act_cw_sp"] = act[:nrun, 0], act[:nrun, 1], act[:nrun, 2]
    df["h1_it_util"] = util[:nrun].astype(np.float32)
    df["h2_it_util"] = util2[:nrun].astype(np.float32)
    df["policy"] = pol_idx[:nrun]
    for i in range(fault_lab.shape[1]):
        df[f"fault{i}"] = fault_lab[:nrun, i]
    # true (un-offset) values of faulty sensors, for virtual-sensing targets
    for i, f in enumerate(d.faults):
        if f["name"] in OFFSET_POINT:
            c = OFFSET_POINT[f["name"]](f["target"])
            df[c + "__true"] = data[:nrun, cols.index(c)]
    base = os.path.join(outdir, tag or f"ep_{seed:07d}")
    df.to_parquet(base + ".parquet", index=False, compression="zstd")

    dt = 3600.0 / spd
    it = (df.h1_it_power + df.h1_itfan_power + df.h2_it_power + df.h2_itfan_power).sum() * dt
    fac_cols = ["h1_it_power", "h1_itfan_power", "h1_ups_loss", "h2_it_power", "h2_itfan_power", "h2_ups_loss",
                "h1_fan_power", "h2_fan_power", "chw_pump_power", "cw_pump_power", "tower_fan_power",
                "ch1_power", "ch2_power", "ch3_power"]
    fac = df[fac_cols].sum(axis=1).sum() * dt
    water = df.tower_makeup.sum() * dt
    meta = dict(seed=seed, design=d.to_json(), trace_family=str(fam), policy_segments=sched.segments,
                policy_names=pnames, steps=nrun, expected_steps=n, eplus_exit=code, n_severe=n_severe,
                handle_error=S["err"], wall_s=round(time.time() - t0, 1), steps_per_hour=spd,
                kpi=dict(pue_approx=float(fac / it) if it else None,           # excludes lights
                         wue_L_per_kWh=float(water * 1000 / (it / 3.6e6)) if it else None,
                         it_MWh=float(it / 3.6e9), water_m3=float(water),
                         max_ite_inlet=float(np.nanmax(df[["h1_ite_inlet_t", "h2_ite_inlet_t"]].values)) if nrun else None,
                         hours_inlet_gt27=float((df[["h1_ite_inlet_t", "h2_ite_inlet_t"]].max(axis=1) > 27).sum() / spd)),
                points={c: dict(var=v[0], key=v[1], unit=v[2], brick=v[3], equip=v[4]) for c, v in ALLPTS.items()},
                equipment=EQUIP_CLASS, topology=TOPOLOGY, err_tail=errtail, tower_ua_failed=ua_failed)
    with open(base + ".json", "w") as f:
        json.dump(meta, f, indent=1, default=str)
    if keep_eplus:
        shutil.copytree(work, base + "_eplus", dirs_exist_ok=True)
    shutil.rmtree(work, ignore_errors=True)
    return meta


if __name__ == "__main__":
    m = run_episode(int(sys.argv[1]), sys.argv[2], keep_eplus="--keep" in sys.argv)
    print(json.dumps({k: m[k] for k in ("seed", "steps", "expected_steps", "eplus_exit", "n_severe", "handle_error",
                                         "wall_s", "trace_family", "kpi")}, indent=1, default=str))
    print(json.dumps(m["design"]["faults"], indent=1))
