"""Sample a data-center plant design and write a climate-specific EnergyPlus 22.2 IDF.

The physics model is the lab's representative 1 MW water-cooled data center
(EnergyPlus-HeatRejection-Water/models/build_datacenter_idf.py, copied here as dcgen.py).
We vary its design constants, pick a climate, and add fault objects whose availability
schedules are switched at run time by the closed-loop runner.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import random
from dataclasses import dataclass, field, asdict

HERE = os.path.dirname(os.path.abspath(__file__))
EPLUS_DIR = "/srv/data1/EnergyPlus-22-2-0"
LAB_WEATHER = "/srv/data1/liangzhang/EnergyPlus-HeatRejection-Water/weather"
EXTRA_WEATHER = os.path.join(os.path.dirname(HERE), "data", "weather")


def _load(name):
    spec = importlib.util.spec_from_file_location(name + "_fresh", os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def list_climates():
    """All (site_id, epw, ddy) with both files present."""
    out = []
    pats = [os.path.join(LAB_WEATHER, "*", "*.epw"), os.path.join(EPLUS_DIR, "WeatherData", "*.epw"),
            os.path.join(EXTRA_WEATHER, "*", "*.epw"), os.path.join(EXTRA_WEATHER, "*.epw")]
    seen = set()
    for p in pats:
        for epw in sorted(glob.glob(p)):
            ddy = epw[:-4] + ".ddy"
            site = os.path.basename(epw)[:-4]
            if os.path.exists(ddy) and site not in seen:
                seen.add(site)
                out.append((site, epw, ddy))
    return out


@dataclass
class Design:
    seed: int
    site: str
    epw: str
    ddy: str
    plant: str = "base"              # base | modern
    it_w_per_m2: float = 1000.0      # IT density -> IT design power (2 halls x 500 m2)
    t_supply: float = 20.0           # CRAH supply air design (C)
    t_return_sp: float = 31.0        # hot-aisle / return cooling setpoint (C)
    t_chw: float = 10.0              # CHW supply design (C)
    dt_chw: float = 6.0
    approach: float = 3.9            # tower design approach (K)
    tower_cells: int = 3
    coc: float = 4.0                 # cycles of concentration
    drift_pct: float = 0.001
    crah_dp: float = 400.0
    ups_eff: float = 0.95
    recirc: float = 0.05
    chw_pump_head: float = 250000.0
    cw_pump_head: float = 200000.0
    timestep: int = 6
    tower_design_wb: float = 25.6
    cw_reset: list = field(default_factory=list)
    faults: list = field(default_factory=list)   # list of fault dicts, see FAULTS
    # v1 physics (version >= 1): return setpoint tracks supply air (fixed rack dT), server airflow and
    # CPU leakage rise with inlet temperature: f += b (T - T0)^2 for T > T0
    version: int = 0
    server_t0: float = 22.0
    ite_fan_frac: float = 0.10
    itfan_temp_b: float = 0.0
    cpu_temp_b: float = 0.0

    def to_json(self):
        return asdict(self)


# Fault library. "idf" faults are FaultModel objects (availability schedule toggled at run time);
# "rt" faults are applied at run time through actuators by the runner.
FAULTS = {
    "chiller_fouling":      dict(kind="idf", sev=(0.55, 0.9), unit="UA fraction (lower = worse)"),
    "tower_fouling":        dict(kind="rt", sev=(0.3, 0.85), unit="UA reduction factor (lower = worse)"),
    "chw_sensor_offset":    dict(kind="idf", sev=(-2.5, 2.5), unit="K"),
    "cw_sensor_offset":     dict(kind="rt", sev=(-3.0, 3.0), unit="K"),
    "sat_sensor_offset":    dict(kind="idf", sev=(-2.5, 2.5), unit="K"),
    "chiller_trip":         dict(kind="rt", sev=(1, 1), unit="chiller offline"),
    "crah_fan_degrade":     dict(kind="rt", sev=(0.45, 0.85), unit="fan efficiency multiplier"),
    "chw_pump_stuck":       dict(kind="rt", sev=(0.45, 0.9), unit="fixed flow fraction of max observed"),
    "it_recirc_increase":   dict(kind="rt", sev=(1.5, 4.0), unit="recirculation multiplier"),
}


def sample_fault(rng, name, n_days=365):
    lo, hi = FAULTS[name]["sev"]
    sev = rng.uniform(lo, hi)
    if name in ("chw_sensor_offset", "cw_sensor_offset", "sat_sensor_offset") and abs(sev) < 0.5:
        sev = 0.5 if sev >= 0 else -0.5
    start = rng.uniform(15, n_days - 20)                       # day of year (float)
    dur = rng.choice([rng.uniform(0.25, 3), rng.uniform(3, 30), rng.uniform(30, 200)])
    if name == "chiller_trip":
        dur = rng.uniform(0.05, 2.0)
    target = {"chiller_fouling": f"Chiller {rng.randint(1, 2)}", "chw_sensor_offset": f"Chiller {rng.randint(1, 2)}",
              "chiller_trip": f"Chiller {rng.randint(1, 2)}", "sat_sensor_offset": rng.choice(["DataHall1", "DataHall2"]),
              "crah_fan_degrade": rng.choice(["DataHall1", "DataHall2"])}.get(name, "")
    return dict(name=name, severity=round(sev, 4), start_day=round(start, 3),
                end_day=round(min(start + dur, n_days), 3), target=target)


def sample_design(seed, climates=None, fault_rate=0.7, version=0):
    rng = random.Random(seed)
    climates = climates or list_climates()
    site, epw, ddy = climates[rng.randrange(len(climates))]
    plant = rng.choice(["base", "modern"])
    d = Design(seed=seed, site=site, epw=epw, ddy=ddy, plant=plant)
    d.it_w_per_m2 = round(rng.uniform(500, 2000), 1)
    d.t_supply = round(rng.uniform(17.0, 24.0), 2)
    d.t_return_sp = round(d.t_supply + rng.uniform(9.0, 14.0), 2)
    d.t_chw = round(rng.uniform(7.0, 12.0) if plant == "base" else rng.uniform(12.0, 16.0), 2)
    d.t_chw = min(d.t_chw, d.t_supply - 4.0)
    d.dt_chw = round(rng.uniform(5.0, 8.0), 2)
    d.approach = round(rng.uniform(3.2, 6.0), 2)
    d.tower_cells = rng.choice([2, 3, 4])
    d.coc = round(rng.uniform(2.5, 8.0), 2)
    d.drift_pct = rng.choice([0.0005, 0.001, 0.002, 0.005])
    d.crah_dp = round(rng.uniform(300, 600), 0)
    d.ups_eff = round(rng.uniform(0.92, 0.975), 3)
    d.recirc = round(rng.uniform(0.02, 0.10), 3)
    d.chw_pump_head = round(rng.uniform(150e3, 300e3), -3)
    d.cw_pump_head = round(rng.uniform(120e3, 250e3), -3)
    if rng.random() < fault_rate:
        names = rng.sample(sorted(FAULTS), k=rng.choice([1, 1, 1, 2]))
        d.faults = [sample_fault(rng, n) for n in names]
    if version >= 1:                      # separate stream, so v0 draws are unchanged
        r1 = random.Random(seed * 7 + 1)
        d.version = version
        d.server_t0 = round(r1.uniform(20.0, 25.0), 2)          # inlet temp where server fans start ramping
        span2 = (32.0 - d.server_t0) ** 2
        d.itfan_temp_b = round(r1.uniform(0.2, 0.6) / span2, 6)  # +20-60 % server airflow at 32 C inlet
        d.cpu_temp_b = round(r1.uniform(0.02, 0.06) / span2, 6)  # +2-6 % CPU power at 32 C (leakage)
        d.ite_fan_frac = round(r1.uniform(0.04, 0.10), 3)        # server fan share of ITE design power
    return d


def _v1_curves(d):
    """Biquadratic f(u, T) = a + c*u + b (T-T0)^2, with T clamped at >= T0 by the curve limits."""
    out, t0 = [], d.server_t0
    for name, a, c, b, mx in (("ITE Airflow fLT1", 0.60, 0.40, d.itfan_temp_b, 1.8),
                              ("ITE CPU Power fLT1", 0.30, 0.70, d.cpu_temp_b, 1.3)):
        out.append(f"  Curve:Biquadratic, {name}, {a + b * t0 * t0:.6f}, {c}, 0, {-2 * b * t0:.6f}, {b:.6f}, 0, "
                   f"0, 1.0, {t0}, 45, 0.0, {mx}, Dimensionless, Temperature, Dimensionless;\n")
    return "".join(out)


def _fault_objects(d: Design):
    out = []
    for i, f in enumerate(d.faults):
        n, sev, tgt = f["name"], f["severity"], f["target"]
        avail = f"Fault {i} Availability"
        if FAULTS[n]["kind"] != "idf":
            continue
        out.append(f"  Schedule:Compact, {avail}, On/Off, Through: 12/31, For: AllDays, Until: 24:00, 0;")
        if n == "chiller_fouling":
            out.append(f"  FaultModel:Fouling:Chiller, Fault {i}, {avail}, Always On, Chiller:Electric:EIR, {tgt}, {sev};")
        elif n == "tower_fouling":
            out.append(f"  FaultModel:Fouling:CoolingTower, Fault {i}, {avail}, Always On, "
                       f"CoolingTower:VariableSpeed:Merkel, Tower 1, {sev};")
        elif n == "chw_sensor_offset":
            out.append(f"  FaultModel:TemperatureSensorOffset:ChillerSupplyWater, Fault {i}, {avail}, Always On, "
                       f"Chiller:Electric:EIR, {tgt}, {sev};")
        elif n == "cw_sensor_offset":
            out.append(f"  FaultModel:TemperatureSensorOffset:CondenserSupplyWater, Fault {i}, {avail}, Always On, "
                       f"CoolingTower:VariableSpeed:Merkel, Tower 1, {sev};")
        elif n == "sat_sensor_offset":
            out.append(f"  FaultModel:TemperatureSensorOffset:CoilSupplyAir, Fault {i}, {avail}, Always On, "
                       f"Coil:Cooling:Water, {tgt} CRAH CHW Coil, {tgt} CRAH Coil Controller, {sev};")
    return "\n".join(out)


def write_idf(d: Design, out_path: str):
    g = _load("dcgen")
    sdd = _load("set_design_days")
    if d.plant == "modern":
        g.set_modern()
    g.IT_W_PER_M2 = d.it_w_per_m2
    g.T_SUPPLY = d.t_supply
    g.T_COIL_OUT = d.t_supply - 0.5
    g.T_RETURN_SP = d.t_return_sp
    g.T_CHW = d.t_chw
    g.DT_CHW = d.dt_chw
    g.APPROACH = d.approach
    g.TOWER_CELLS = d.tower_cells
    g.COC = d.coc
    g.DRIFT_PCT = d.drift_pct
    g.CRAH_DP = d.crah_dp
    g.UPS_EFF = d.ups_eff
    g.RECIRC = d.recirc
    if d.version >= 1:
        g.ITE_FAN_FRAC = d.ite_fan_frac
    g.CHW_PUMP_HEAD = d.chw_pump_head
    g.CW_PUMP_HEAD = d.cw_pump_head
    g.CW_MIN = min(g.CW_MIN, 15.5) if d.plant == "modern" else g.CW_MIN

    class A:  # argparse stand-in
        wse = False; idle_tower_test = False; tower2_threshold = None
        heat_rejection = "tower"; timestep = d.timestep; out = out_path + ".phx.idf"
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        g.build(A)
    text, info = sdd.apply(sdd.read_text(A.out), sdd.read_text(d.ddy), tower_update=True, log=lambda *a, **k: None)
    os.remove(A.out)
    # hall 2 gets its own utilisation schedule (actuated at run time)
    i2 = text.index("DataHall2 ITE,")
    j2 = text.index("ITE CPU Utilization,", i2)
    text = text[:j2] + "ITE CPU Utilization 2," + text[j2 + len("ITE CPU Utilization,"):]
    text += "\n  Schedule:Compact, ITE CPU Utilization 2, Fraction, Through: 12/31, For: SummerDesignDay WinterDesignDay, Until: 24:00, 1.0, For: AllOtherDays, Until: 24:00, 0.8;\n"
    import re
    m = re.search(r"([-\d.]+),\s*!- Design Inlet Air Wet-Bulb Temperature", text)
    d.tower_design_wb = float(m.group(1)) if m else 25.6
    m = re.search(r"OutdoorAirWetBulb,.*?\n\s*([-\d.]+),.*?\n\s*([-\d.]+),.*?\n\s*([-\d.]+),", text, re.S)
    d.cw_reset = [float(m.group(1)), float(m.group(3)), float(m.group(2))] if m else [d.approach, 18.0, 29.4]  # offset, min, max
    # condenser-water setpoint: replace the wet-bulb-reset SPM by a scheduled SPM; the runner computes
    # the reset (or the policy's command) and writes the schedule each timestep (node actuators are ignored)
    m = re.search(r"  SetpointManager:FollowOutdoorAirTemperature,\s*\n\s*CW WB Reset SPM,.*?;[^\n]*\n", text, re.S)
    if not m:
        raise RuntimeError("CW reset SPM not found")
    text = text[:m.start()] + ("  SetpointManager:Scheduled, CW WB Reset SPM, Temperature, CW Supply Setpoint, CW Supply Outlet Node;\n"
                               f"  Schedule:Compact, CW Supply Setpoint, Temperature, Through: 12/31, For: AllDays, Until: 24:00, {d.cw_reset[2]};\n") + text[m.end():]
    if d.version >= 1:
        n_air = len(re.findall(r"ITE Airflow fLoadTemp,(\s*!- Air Flow Function)", text))
        n_cpu = len(re.findall(r"ITE CPU Power fLoadTemp,(\s*!- CPU Power Input Function)", text))
        if n_air != 2 or n_cpu != 2:
            raise RuntimeError(f"ITE curve references not found ({n_air}, {n_cpu})")
        text = re.sub(r"ITE Airflow fLoadTemp,(\s*!- Air Flow Function)", r"ITE Airflow fLT1,\1", text)
        text = re.sub(r"ITE CPU Power fLoadTemp,(\s*!- CPU Power Input Function)", r"ITE CPU Power fLT1,\1", text)
        text += "\n! ---- DC-Gym v1 server temperature response\n" + _v1_curves(d)
    text += "\n! ---- DC-Gym fault objects\n" + _fault_objects(d) + "\n"
    with open(out_path, "w", encoding="latin-1") as f:
        f.write(text)
    return info


if __name__ == "__main__":
    import sys
    d = sample_design(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    print(json.dumps(d.to_json(), indent=1))
    write_idf(d, "runs/sample.idf")
