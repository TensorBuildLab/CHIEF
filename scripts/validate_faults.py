"""Paired check: same design + fixed policy, with vs without each fault (summer window, Phoenix)."""
import copy, json, sys, os
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from dcgym import design as D, sim

OUT = "runs/validate_faults"
def base_design():
    cl = [c for c in D.list_climates() if "Phoenix-Sky.Harbor" in c[0] and "TMY3" in c[0]]
    d = D.sample_design(11, cl, fault_rate=0.0)
    d.plant = "base"; d.t_chw = 10.0; d.t_supply = 20.0; d.t_return_sp = 31.0
    return d
SEV = {"chiller_fouling": 0.6, "tower_fouling": 0.4, "chw_sensor_offset": 2.0, "cw_sensor_offset": -2.5,
       "sat_sensor_offset": 2.0, "chiller_trip": 1, "crah_fan_degrade": 0.5, "chw_pump_stuck": 0.6, "it_recirc_increase": 3.0}
TGT = {"chiller_fouling": "Chiller 1", "chw_sensor_offset": "Chiller 1", "chiller_trip": "Chiller 1",
       "sat_sensor_offset": "DataHall1", "crah_fan_degrade": "DataHall1"}
def job(name):
    d = base_design()
    if name != "none":
        d.faults = [dict(name=name, severity=SEV[name], start_day=190.0, end_day=197.0, target=TGT.get(name, ""))]
    sim.run_episode(11, OUT, design=d, policy_weights=[1, 0, 0, 0, 0], trace_family="enterprise", tag=name)
    return name
if __name__ == "__main__":
    names = ["none"] + list(SEV)
    with ProcessPoolExecutor(len(names)) as ex:
        list(ex.map(job, names))
    ref = pd.read_parquet(f"{OUT}/none.parquet")
    win = (ref.step / 144 >= 190) & (ref.step / 144 < 197)
    cols = ["ch1_power", "ch2_power", "ch3_power", "chw_supply_t", "ch1_chw_out_t", "cw_supply_t", "h1_sat", "h1_ite_inlet_t",
            "h1_fan_power", "chw_flow", "tower_fan_power", "tower_makeup"]
    rows = []
    for n in SEV:
        f = pd.read_parquet(f"{OUT}/{n}.parquet")
        rows.append({"fault": n, **{c: round(float((f[c][win] - ref[c][win]).mean()), 4 if "makeup" in c else 2) for c in cols}})
    print(pd.DataFrame(rows).set_index("fault").to_string())
