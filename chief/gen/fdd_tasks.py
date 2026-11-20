"""L4: fault-diagnosis tasks from the LBNL FDD datasets (BAS trend windows rendered as text).

    python -I chief/gen/fdd_prep.py  --root data/chief/raw/fdd convert      # once: CSV -> 5-min parquet
    python -I chief/gen/fdd_tasks.py --root data/chief/raw/fdd --out data/chief/gen

Run with `python -I` (the data files are untrusted downloads).

Sources (both CC BY 4.0, OEDI/OpenEI):
  * LBNL Fault Detection and Diagnostics Datasets, DOI 10.25984/1881324 (files from fdddata.lbl.gov, the
    download host the OEDI record links): SDAHU, DDAHU, PFPU/SFPU, FCU, chiller plant, boiler plant, RTU
    (simulated / ORNL FRP experiments / field units).
  * Data Sets for Evaluation of Building FDD Algorithms, DOI 10.25984/1824861 (OEDI 910): ASHRAE RP-1312
    ERS multi-zone AHU (experimental + simulated) and LBNL FLEXLAB single-zone AHUs (experimental).

Task types (every answer is computed from the dataset labels and the data, never written by an LLM):
  diagnose   "Is this system operating normally? If not, what is the most likely fault?" multiple choice over
             the system's own fault list + "normal operation", with a templated, data-derived explanation.
  evidence   "Which points support the diagnosis?" (fault given): the points that deviate most from the
             fault-free reference, with the numbers.
  compare    two windows of the same unit type (one fault-free, one faulted): which is faulted, which fault.
  intensity  fault type given: which labelled intensity (bias size, stuck position, severity class).

Reference used for explanations:
  * "counterfactual": the annual simulations share weather and schedules, so the fault-free run at the same
    timestamps is the exact no-fault counterfactual.
  * "profile": lab/field data have no counterfactual; the reference is the median fault-free day of the same
    unit (same season/site, same split) at the same times of day. Weather differs, so it is approximate.

Split: whole fault-condition files (or whole test days) are held out for the test split. Conditions that
exist as a single file (fault-free runs, single-intensity faults) are split in time (whole months / days /
half-days) so no window overlaps between train and test. Train windows and their references only use
train time blocks and train files; the same for test. Test records carry the CHIEF-BENCH canary.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

CANARY = "CHIEF-BENCH canary 7d1e3b52-2c9f-4a58-9f1d-6e0a8b3c4d21"
TAXONOMY = ["T5", "T2"]
LICENSE = "CC-BY-4.0"
ATTR_LBNL = ("LBNL Fault Detection and Diagnostics Datasets, Lawrence Berkeley National Laboratory with PNNL, "
             "NREL, ORNL and Drexel University (U.S. DOE Building Technologies Office), "
             "DOI 10.25984/1881324, CC BY 4.0. Resampled, windowed and rendered as text by CHIEF.")
ATTR_910 = ("Granderson, J. & Lin, G., Data Sets for Evaluation of Building Fault Detection and Diagnostics "
            "Algorithms, Lawrence Berkeley National Laboratory (with PNNL, NREL, ORNL and ASHRAE RP-1312 / "
            "Drexel University), OEDI, DOI 10.25984/1824861, CC BY 4.0. Resampled, windowed and rendered as "
            "text by CHIEF.")
MAX_PROMPT = 6000


# ============================================================================ system registry
@dataclasses.dataclass
class Cond:
    system: str
    cid: str                 # unique condition id within the system
    file: str                # parquet path relative to parquet5/
    fault: str               # fault id, "normal" for fault-free
    intensity: str = ""      # human label, e.g. "+2 °C", "stuck at 50 %", "Severe"
    ivalue: float = math.nan  # numeric value for ordering (nan if not ordered)
    day: str = ""            # for day-based files: YYYY-MM-DD
    split: str = "train"     # train / test / time (time-split inside the condition)
    origin: str = "simulated"
    group: str = ""          # reference group (season, site)


def P(unit, desc):
    return (unit, desc)


# Point metadata: name -> (unit, description). Units follow the dataset inventories, corrected where the
# data contradict them (noted in the description).
F, C, FR, PCT, RH = "°F", "°C", "0-1", "%", "%RH"

SYS = {}


def system(sid, **kw):
    kw["id"] = sid
    SYS[sid] = kw


system("SDAHU", family="AHU", oa="OA_TEMP", attribution=ATTR_LBNL, ref="counterfactual", tunit=F,
       dataset="LBNL FDD Data Sets - single-duct AHU (EnergyPlus-Modelica co-simulation)",
       desc=("Single-duct VAV air handling unit serving five VAV boxes with hydronic reheat on the middle floor "
             "of a three-story large office (Chicago, IL). Chilled-water cooling coil, variable-speed supply and "
             "return fans, economizer between 33.8 and 60 °F outdoor air, 55 °F supply air setpoint, 10 % minimum "
             "outdoor air damper. Occupied Mon-Fri 6:00-22:00, Sat 6:00-18:00."),
       points={"OA_TEMP": P(F, "outdoor air temperature"), "MA_TEMP": P(F, "mixed air temperature"),
               "RA_TEMP": P(F, "return air temperature"), "SA_TEMP": P(F, "supply air temperature"),
               "SA_TEMPSPT": P(F, "supply air temperature setpoint"),
               "OA_DMPR_DM": P(FR, "outdoor air damper command"), "OA_DMPR": P(FR, "outdoor air damper position"),
               "RA_DMPR_DM": P(FR, "return air damper command"), "RA_DMPR": P(FR, "return air damper position"),
               "CHWC_VLV_DM": P(FR, "cooling coil valve command"), "CHWC_VLV": P(FR, "cooling coil valve position"),
               "SF_CS": P(FR, "supply fan speed command"), "RF_CS": P(FR, "return fan speed command"),
               "SF_WAT": P("W", "supply fan power"), "RF_WAT": P("W", "return fan power"),
               "SF_SPD_DM": P(FR, "supply fan status (fraction of interval on)"),
               "SYS_CTL": P(FR, "occupied mode (fraction of interval)"),
               **{f"ZONE_TEMP_{i}": P(F, f"zone {i} air temperature") for i in range(1, 6)}},
       core=["OA_TEMP", "MA_TEMP", "RA_TEMP", "SA_TEMP", "SA_TEMPSPT", "OA_DMPR_DM", "OA_DMPR", "CHWC_VLV_DM",
             "CHWC_VLV"],
       optional=["RA_DMPR_DM", "RA_DMPR", "ZONE_TEMP_1", "ZONE_TEMP_2", "ZONE_TEMP_3", "ZONE_TEMP_4", "ZONE_TEMP_5",
                 "SYS_CTL"],
       n_opt=3, operating=("SF_SPD_DM", 0.5),
       sp_pairs=[("SA_TEMP", "SA_TEMPSPT")],
       cmd_pairs=[("OA_DMPR_DM", "OA_DMPR"), ("CHWC_VLV_DM", "CHWC_VLV"), ("RA_DMPR_DM", "RA_DMPR")],
       excluded={"OA_CFM, RA_CFM, SA_CFM": "implausible magnitudes/sign (export artefact)",
                 "SA_SP, SA_SPSPT": "scaled differently in the fault-free file than in the fault files",
                 "SF_SPD": "constant 0.9 while the speed command varies",
                 "SF_CS, SF_WAT, RF_CS, RF_WAT": ("the fault-free file comes from a different model run: fan speed "
                                                  "and power differ from every fault file even where the fault has "
                                                  "no effect (would leak the label)")},
       drop_files={r"coi_leakage_": "the four leakage files are byte-identical and show no leakage effect",
                   r"oa_bias_": "the four bias files are byte-identical and OA_TEMP shows no bias"},
       drop_faults=["cc_valve_leak", "oa_temp_bias"],
       test_months=[2, 6, 10],
       faults={"sa_temp_bias": "Supply air temperature sensor bias",
               "cc_valve_leak": "Cooling coil valve leaking",
               "cc_valve_stuck": "Cooling coil valve stuck",
               "oa_damper_stuck": "Outdoor air damper stuck",
               "oa_temp_bias": "Outdoor air temperature sensor bias"})

system("DDAHU", family="AHU", oa="OA_TEMP", attribution=ATTR_LBNL, ref="counterfactual", tunit=F,
       dataset="LBNL FDD Data Sets - dual-duct AHU (HVACSIM+)",
       desc=("Dual-duct VAV air handling unit (HVACSIM+ model of the Energy Resource Station, Iowa; Des Moines "
             "weather) with a cold deck (chilled-water coil, 55 °F) and a hot deck (hot-water coil, 90 °F), "
             "separate cold- and hot-deck supply fans at 1.6 in.w.g. static pressure, return fan, economizer. "
             "Four dual-duct VAV boxes serve four perimeter rooms (68/72 °F setpoints). Occupied Mon-Fri 6:00-18:00."),
       points={"OA_TEMP": P(F, "outdoor air temperature"), "MA_TEMP": P(F, "mixed air temperature"),
               "RA_TEMP": P(F, "return air temperature"),
               "OA_DMPR_DM": P(FR, "outdoor air damper command"), "OA_DMPR": P(FR, "outdoor air damper position"),
               "CSA_TEMP": P(F, "cold deck supply air temperature"),
               "CSA_TEMPSPT": P(F, "cold deck supply air temperature setpoint"),
               "CSA_SP": P("in.w.g.", "cold deck static pressure"),
               "CSA_SPSPT": P("in.w.g.", "cold deck static pressure setpoint"),
               "HSA_TEMP": P(F, "hot deck supply air temperature"),
               "HSA_TEMPSPT": P(F, "hot deck supply air temperature setpoint"),
               "HSA_SP": P("in.w.g.", "hot deck static pressure"),
               "HSA_SPSPT": P("in.w.g.", "hot deck static pressure setpoint"),
               "CHWC_VLV_DM": P(FR, "cooling coil valve command"), "CHWC_VLV": P(FR, "cooling coil valve position"),
               "HWC_VLV_DM": P(FR, "heating coil valve command"), "HWC_VLV": P(FR, "heating coil valve position"),
               "CSF_SPD": P(FR, "cold deck supply fan speed"), "HSF_SPD": P(FR, "hot deck supply fan speed"),
               "CSA_CFM": P("CFM", "cold deck airflow"), "HSA_CFM": P("CFM", "hot deck airflow"),
               "CHWC_DAT": P(F, "cooling coil discharge air temperature"),
               "HWC_DAT": P(F, "heating coil discharge air temperature"),
               "CHWP_GPMC": P("GPM", "chilled water flow through coil"),
               "HWP_GPMC": P("GPM", "hot water flow through coil"),
               "SYS_CTL": P("mode", "system mode (0 shutdown, 1 operate, 2 setback; interval mean)"),
               **{f"RM_TEMP_{z}": P(F, f"room {z} temperature") for z in ["W", "SA", "SB", "E"]},
               **{f"VAV_DMPR_C_{z}": P(FR, f"room {z} box cold deck damper signal") for z in ["W", "SA", "SB", "E"]},
               **{f"VAV_DMPR_H_{z}": P(FR, f"room {z} box hot deck damper signal") for z in ["W", "SA", "SB", "E"]},
               **{f"VAVCFM_C_{z}": P("CFM", f"room {z} box cold deck airflow") for z in ["W", "SA", "SB", "E"]},
               **{f"VAVCFM_H_{z}": P("CFM", f"room {z} box hot deck airflow") for z in ["W", "SA", "SB", "E"]}},
       core=["OA_TEMP", "MA_TEMP", "OA_DMPR_DM", "OA_DMPR", "CSA_TEMP", "CSA_TEMPSPT", "CSA_SP", "HSA_TEMP",
             "HSA_TEMPSPT", "HSA_SP", "CHWC_VLV_DM", "CHWC_VLV", "HWC_VLV_DM", "HWC_VLV", "CSF_SPD", "HSF_SPD",
             "CHWP_GPMC", "HWP_GPMC"],
       optional=["RA_TEMP", "CSA_CFM", "HSA_CFM", "CHWC_DAT", "HWC_DAT", "SYS_CTL"],
       zone_pool=["RM_TEMP_{z}", "VAV_DMPR_C_{z}", "VAV_DMPR_H_{z}", "VAVCFM_C_{z}", "VAVCFM_H_{z}"],
       zones=["SA"], n_opt=2, operating=("SYS_CTL==1", 0.5),
       sp_pairs=[("CSA_TEMP", "CSA_TEMPSPT"), ("HSA_TEMP", "HSA_TEMPSPT"), ("CSA_SP", "CSA_SPSPT"),
                 ("HSA_SP", "HSA_SPSPT")],
       cmd_pairs=[("OA_DMPR_DM", "OA_DMPR"), ("CHWC_VLV_DM", "CHWC_VLV"), ("HWC_VLV_DM", "HWC_VLV")],
       test_months=[2, 6, 10],
       faults={"cool_seq_unstable": "Cooling sequence unstable control (oscillating loop)",
               "heat_seq_unstable": "Heating sequence unstable control (oscillating loop)",
               "cold_damper_stuck": "VAV box cold deck damper stuck",
               "hot_damper_stuck": "VAV box hot deck damper stuck",
               "oa_damper_stuck": "Outdoor air damper stuck",
               "cc_foul_air": "Cooling coil fouling, air side",
               "cc_foul_water": "Cooling coil fouling, water side",
               "hc_foul_air": "Heating coil fouling, air side",
               "hc_foul_water": "Heating coil fouling, water side",
               "csa_temp_bias": "Cold deck supply air temperature sensor bias",
               "hsa_temp_bias": "Hot deck supply air temperature sensor bias",
               "csa_press_bias": "Cold deck static pressure sensor bias",
               "hsa_press_bias": "Hot deck static pressure sensor bias",
               "cc_valve_stuck": "Cooling coil valve stuck",
               "hc_valve_stuck": "Heating coil valve stuck"})

_FPU_POINTS = {"OA_TEMP": P(F, "outdoor air temperature"), "MA_TEMP": P(F, "AHU mixed air temperature"),
               "SA_TEMP": P(F, "AHU supply air temperature"), "SA_TEMPSPT": P(F, "AHU supply air temperature setpoint"),
               "SA_SP": P("in.w.g.", "AHU supply duct static pressure"),
               "SF_SPD": P(FR, "AHU supply fan speed"), "OA_DMPR_DM": P(FR, "AHU outdoor air damper command"),
               "CHWC_VLV_DM": P(FR, "AHU cooling coil valve command"), "HWC_VLV_DM": P(FR, "AHU heating coil valve command"),
               "SYS_CTL": P("mode", "system mode (0 shutdown, 1 operate, 2 setback; interval mean)")}
for _z, _zn in [("S", "south-zone"), ("I", "interior-zone"), ("W", "west-zone"), ("E", "east-zone")]:
    _FPU_POINTS.update({
        f"RM_TEMP_{_z}": P(F, f"{_zn} room temperature"), f"RMCLGSPT_{_z}": P(F, f"{_zn} room cooling setpoint"),
        f"RMHTGSPT_{_z}": P(F, f"{_zn} room heating setpoint"),
        f"RH_VLV_DM_{_z}": P(FR, f"{_zn} reheat valve command"), f"RH_VLV_{_z}": P(FR, f"{_zn} reheat valve position"),
        f"RH_GPM_{_z}": P("GPM", f"{_zn} reheat coil water flow"),
        f"VAV_DAT_{_z}": P(F, f"{_zn} box discharge air temperature"),
        f"VAV_DMPR_{_z}": P(FR, f"{_zn} box primary air damper position"),
        f"VAV_PM_CFM_SP_{_z}": P("CFM", f"{_zn} box primary airflow setpoint"),
        f"VAV_PM_CFM_{_z}": P("CFM", f"{_zn} box primary airflow"),
        f"VAV_DA_CFM_{_z}": P("CFM", f"{_zn} box discharge airflow"),
        f"VAV_FAN_CS_{_z}": P(FR, f"{_zn} box fan status"), f"VAV_FAN_WAT_{_z}": P("W", f"{_zn} box fan power")})
# The inventory says faults were imposed on the west-zone unit, but in the data only the south-zone unit (_S)
# departs from the fault-free run, so the south-zone unit is shown.
_FPU_CORE = ["OA_TEMP", "SA_TEMP", "RM_TEMP_S", "RMCLGSPT_S", "RMHTGSPT_S", "RH_VLV_DM_S", "RH_VLV_S", "RH_GPM_S",
             "VAV_DAT_S", "VAV_DMPR_S", "VAV_PM_CFM_SP_S", "VAV_PM_CFM_S", "VAV_DA_CFM_S", "VAV_FAN_WAT_S"]
_FPU_OPT = ["SA_SP", "SF_SPD", "SYS_CTL", "RM_TEMP_E", "RM_TEMP_W", "RM_TEMP_I", "VAV_PM_CFM_E", "VAV_DMPR_W",
            "MA_TEMP", "VAV_FAN_CS_S"]
_FPU_FAULTS = {"rh_foul_air": "Reheat coil fouling, air side", "rh_foul_water": "Reheat coil fouling, water side",
               "rh_valve_leak": "Reheat valve leaking", "rh_valve_stuck": "Reheat valve stuck",
               "rm_temp_unstable": "Room temperature control loop unstable (PI1)",
               "rm_temp_bias": "Room temperature sensor bias", "airflow_bias": "VAV airflow sensor bias",
               "vav_damper_stuck": "VAV damper stuck", "vav_damper_unstable": "VAV damper control loop unstable (PI2)",
               "fan_restricted": "VAV box fan restricted flow"}
for _sid, _kind in [("PFPU", "parallel"), ("SFPU", "series")]:
    system(_sid, family="VAV", oa="OA_TEMP", attribution=ATTR_LBNL, ref="counterfactual", tunit=F,
           dataset=f"LBNL FDD Data Sets - {_kind} fan-powered VAV terminal units (HVACSIM+)",
           desc=(f"An AHU (55 °F supply air, economizer, 40 % minimum outdoor air) feeding four {_kind} fan-powered "
                 f"VAV terminal units with hydronic reheat (HVACSIM+, Des Moines weather; 72/68 °F room setpoints, "
                 f"200 CFM minimum primary airflow). Points of the south-zone unit plus AHU context. Occupied Mon-Fri "
                 f"6:00-18:00."),
           points=_FPU_POINTS, core=_FPU_CORE, optional=_FPU_OPT, n_opt=2, operating=("SYS_CTL==1", 0.5),
           sp_pairs=[("SA_TEMP", "SA_TEMPSPT"), ("VAV_PM_CFM_S", "VAV_PM_CFM_SP_S")],
           band=("RM_TEMP_S", "RMHTGSPT_S", "RMCLGSPT_S"),
           cmd_pairs=[("RH_VLV_DM_S", "RH_VLV_S")], test_months=[2, 6, 10], faults=dict(_FPU_FAULTS),
           drop_files={r"SFPU_SensorBias_RMTEMP_-2C": "different weather year from every other file (no counterfactual)"}
           if _sid == "SFPU" else {})

system("FCU", family="FCU", oa="FCU_OAT", attribution=ATTR_LBNL, ref="counterfactual", tunit=F,
       dataset="LBNL FDD Data Sets - fan coil unit (HVACSIM+)",
       desc=("Vertical four-pipe hydronic fan coil unit serving one room (HVACSIM+, Des Moines weather), three-speed "
             "fan in auto mode, 30 % minimum outdoor air damper, chilled water 45 °F, hot water 120 °F. Occupied "
             "Mon-Fri 6:00-18:00 at 72/68 °F cooling/heating setpoints; setback 85/55 °F."),
       points={"FCU_OAT": P(F, "outdoor air temperature"), "RM_TEMP": P(F, "room temperature"),
               "RMCLGSPT": P(F, "room cooling setpoint"), "RMHTGSPT": P(F, "room heating setpoint"),
               "FCU_MAT": P(F, "mixed air temperature"), "FCU_DAT": P(F, "discharge air temperature"),
               "FCU_CVLV_DM": P(FR, "cooling valve command"), "FCU_CVLV": P(FR, "cooling valve position"),
               "FCU_HVLV_DM": P(FR, "heating valve command"), "FCU_HVLV": P(FR, "heating valve position"),
               "FCU_DMPR_DM": P(FR, "outdoor air damper command"), "FCU_DMPR": P(FR, "outdoor air damper position"),
               "FCU_DA_CFM": P("CFM", "discharge airflow"), "FCU_OA_CFM": P("CFM", "outdoor airflow"),
               "FCU_SPD": P("rev/s", "fan speed"), "FCU_WAT": P("W", "fan power"),
               "FCU_CLG_GPM": P("GPM", "cooling coil water flow"), "FCU_HTG_GPM": P("GPM", "heating coil water flow"),
               "FCU_CLG_RWT": P(F, "cooling coil return water temperature"),
               "FCU_HTG_RWT": P(F, "heating coil return water temperature"),
               "FCU_CTRL": P("mode", "control mode (0 shutdown, 1 operate, 2 setback; interval mean)"),
               "FCU_DA_HUMD": P(RH, "discharge air humidity")},
       core=["FCU_OAT", "RM_TEMP", "RMCLGSPT", "RMHTGSPT", "FCU_MAT", "FCU_DAT", "FCU_CVLV_DM", "FCU_CVLV",
             "FCU_HVLV_DM", "FCU_HVLV", "FCU_DMPR_DM", "FCU_DMPR", "FCU_DA_CFM", "FCU_OA_CFM"],
       optional=["FCU_SPD", "FCU_WAT", "FCU_CLG_GPM", "FCU_HTG_GPM", "FCU_CLG_RWT", "FCU_HTG_RWT", "FCU_CTRL"],
       n_opt=3, operating=("FCU_CTRL==1", 0.5), sp_pairs=[],
       band=("RM_TEMP", "RMHTGSPT", "RMCLGSPT"),
       cmd_pairs=[("FCU_CVLV_DM", "FCU_CVLV"), ("FCU_HVLV_DM", "FCU_HVLV"), ("FCU_DMPR_DM", "FCU_DMPR")],
       test_months=[2, 6, 10],
       faults={"oa_damper_leak": "Outdoor air damper leaking", "oa_damper_stuck": "Outdoor air damper stuck",
               "hc_valve_leak": "Heating coil valve leaking", "hc_valve_stuck": "Heating coil valve stuck",
               "cc_valve_leak": "Cooling coil valve leaking", "cc_valve_stuck": "Cooling coil valve stuck",
               "rm_temp_bias": "Room temperature sensor bias",
               "coil_foul_air": "Coil fouling, air side (cooling or heating coil)",
               "cc_foul_water": "Cooling coil fouling, water side", "hc_foul_water": "Heating coil fouling, water side",
               "filter_restriction": "Filter restriction", "oa_inlet_blockage": "Outdoor air inlet blockage",
               "fan_outlet_blockage": "Fan outlet blockage", "unstable": "Unstable control (oscillating loops)"},
       drop_files={r"Fouling_Heating_Airside": ("identical to the cooling-coil air-side fouling files (same airstream); "
                                                "merged into one 'coil fouling, air side' fault"),
                   r"Control_(Cooling|Heating)Reverse": ("data are indistinguishable from the valve-stuck-100 % files "
                                                         "(command 0, position 1) with the logged points")},
       rename_faults={"cc_foul_air": "coil_foul_air"})

system("CHILLER", family="Plant", oa="OA_TEMP_WB", attribution=ATTR_LBNL, ref="counterfactual", tunit=F,
       dataset="LBNL FDD Data Sets - chiller plant (EnergyPlus-Modelica co-simulation)",
       desc=("Chilled-water plant of a 12-story large office (Chicago, IL): three identical chillers with dedicated "
             "constant-speed primary chilled-water and condenser-water pumps, two variable-speed secondary pumps "
             "at 35 psi loop differential pressure, three cooling towers with a three-way bypass valve (condenser "
             "water >= 60 °F; tower setpoint = wet bulb + 8 °F). Chilled-water setpoint reset 42-52 °F on outdoor "
             "temperature. Chiller 1 is the lead chiller."),
       points={"OA_TEMP_WB": P(F, "outdoor air dry-bulb temperature (labelled wet bulb in the dataset; values are dry bulb)"),
               "OA_TEMP": P(F, "outdoor air wet-bulb temperature (labelled dry bulb in the dataset; values are wet bulb)"),
               "CHL_SW_TEMP_1": P(F, "chiller 1 chilled water supply temperature"),
               "CHL_RW_TEMP_1": P(F, "chiller 1 chilled water return temperature"),
               "CWL_PRI_SW_TEMPSPT": P(F, "chilled water supply setpoint"),
               "CWL_SEC_SW_TEMP": P(F, "secondary loop supply temperature"),
               "CWL_SEC_RW_TEMP": P(F, "secondary loop return temperature"),
               "CWL_SEC_DP": P("inH2O", "secondary loop differential pressure"),
               "CWL_SEC_DPSPT": P("inH2O", "secondary loop differential pressure setpoint"),
               "CWL_SEC_PM_SPD_1": P(FR, "secondary pump 1 speed"),
               "CWL_SEC_CW_FLOW": P("GPM", "secondary loop flow"),
               "CT_SW_TEMP_1": P(F, "cooling tower 1 leaving water temperature"),
               "CT_SW_TEMPSPT": P(F, "cooling tower leaving water setpoint"),
               "CT_FAN_SPD_1": P(FR, "cooling tower 1 fan speed"), "CT_FLOW_1": P("GPM", "cooling tower 1 water flow"),
               "TWV_CTRL": P(FR, "condenser three-way bypass valve signal"),
               "CDWL_SW_TEMP": P(F, "condenser water supply temperature (to chillers)"),
               "CDWL_RW_TEMP": P(F, "condenser water return temperature"),
               "CHL_SWCD_TEMP_1": P(F, "chiller 1 condenser water leaving temperature"),
               "CHL_POW_1": P("kW", "chiller 1 power"), "CHL_POW_2": P("kW", "chiller 2 power"),
               "CHL_STA_2": P(FR, "chiller 2 status"), "CT_POW_1": P("kW", "cooling tower 1 fan power"),
               "CHL_COMP_SPD_CTRL_1": P(FR, "chiller 1 compressor speed signal")},
       core=["OA_TEMP_WB", "OA_TEMP", "CHL_SW_TEMP_1", "CHL_RW_TEMP_1", "CWL_PRI_SW_TEMPSPT", "CWL_SEC_SW_TEMP",
             "CWL_SEC_DP", "CWL_SEC_DPSPT", "CWL_SEC_PM_SPD_1", "CT_SW_TEMP_1", "CT_SW_TEMPSPT", "CT_FAN_SPD_1",
             "TWV_CTRL", "CDWL_SW_TEMP", "CHL_SWCD_TEMP_1", "CHL_POW_1"],
       optional=["CWL_SEC_RW_TEMP", "CWL_SEC_CW_FLOW", "CT_FLOW_1", "CDWL_RW_TEMP", "CHL_POW_2", "CHL_STA_2",
                 "CT_POW_1", "CHL_COMP_SPD_CTRL_1"],
       n_opt=2, operating=("CHL_POW_1>5", 0.5),
       sp_pairs=[("CHL_SW_TEMP_1", "CWL_PRI_SW_TEMPSPT"), ("CWL_SEC_DP", "CWL_SEC_DPSPT"), ("CT_SW_TEMP_1", "CT_SW_TEMPSPT")],
       cmd_pairs=[], test_months=[2, 6, 10],
       drop_files={r"bypass_stuck_": "numerically near-identical to the bypass-leakage files of the same percentage"},
       faults={"chw_temp_bias": "Chiller 1 chilled water leaving temperature sensor bias",
               "ct_temp_bias": "Cooling tower 1 leaving water temperature sensor bias",
               "dp_bias": "Secondary loop differential pressure sensor bias",
               "bypass_leak": "Condenser three-way bypass valve leaking (passes bypass flow when commanded closed)",
               "ct_fouling": "Cooling tower 1 heat exchange fouling",
               "chiller_fouling": "Chiller 1 heat exchanger fouling",
               "ct_pi_tuning": "Poorly tuned PI loop for condenser water supply temperature"})

system("BOILER", family="Plant", oa="OA_TEMP", attribution=ATTR_LBNL, ref="counterfactual", tunit=F,
       dataset="LBNL FDD Data Sets - boiler plant (EnergyPlus-Modelica co-simulation)",
       desc=("Hot-water plant of a 12-story large office (Chicago, IL): two identical boilers (leaving water "
             "setpoint 176 °F) and two variable-speed hot-water pumps holding 17.5 psi loop differential pressure; "
             "boilers and pumps staged on load. Serves AHU heating and VAV reheat coils."),
       points={"OA_TEMP": P(F, "outdoor air temperature (values match the wet-bulb series of the companion chiller data)"),
               "HWL_SW_TEMP": P(F, "hot water loop supply temperature"),
               "HWL_RW_TEMP": P(F, "hot water loop return temperature"),
               "HWL_DP": P("inH2O", "hot water loop differential pressure"),
               "HWL_DPSPT": P("inH2O", "hot water loop differential pressure setpoint (values match HWL_DP)"),
               "BOI_SW_TEMP_1": P(F, "boiler 1 leaving water temperature"),
               "BOI_RW_TEMP_1": P(F, "boiler 1 entering water temperature"),
               "BOI_FLOW_1": P("GPM", "boiler 1 water flow"), "BOI_GAS_CSUM_1": P("kW", "boiler 1 gas input"),
               "BOI_STA_2": P(FR, "boiler 2 status"), "BOI_SW_TEMP_2": P(F, "boiler 2 leaving water temperature"),
               "BOI_GAS_CSUM_2": P("kW", "boiler 2 gas input"),
               "PM_SPD_1": P(FR, "pump 1 speed"), "PM_SPD_2": P(FR, "pump 2 speed"),
               "SEC_POW": P("kW", "heating load (loop flow x supply/return difference)")},
       core=["OA_TEMP", "HWL_SW_TEMP", "HWL_RW_TEMP", "HWL_DP", "HWL_DPSPT", "BOI_SW_TEMP_1", "BOI_RW_TEMP_1",
             "BOI_FLOW_1", "BOI_GAS_CSUM_1", "PM_SPD_1", "SEC_POW"],
       optional=["BOI_STA_2", "BOI_SW_TEMP_2", "BOI_GAS_CSUM_2", "PM_SPD_2"], n_opt=2,
       operating=("BOI_GAS_CSUM_1>1", 0.5), sp_pairs=[("HWL_DP", "HWL_DPSPT")], cmd_pairs=[],
       excluded={"PM_POW_1, PM_POW_2": "missing (NAN) in half of the fault files; would leak the label"},
       test_months=[2, 6, 10],
       faults={"boiler_temp_bias": "Boiler 1 leaving water temperature sensor bias",
               "hw_temp_bias": "Hot water loop supply temperature sensor bias",
               "dp_bias": "Hot water loop differential pressure sensor bias",
               "boiler_fouling": "Boiler 1 heat exchanger fouling",
               "boiler_pi_tuning": "Poorly tuned PI loop for boiler supply temperature"})

system("RTU_SIM", family="RTU", oa="RTU_OA_TEMP", attribution=ATTR_LBNL, ref="counterfactual", tunit=F,
       dataset="LBNL FDD Data Sets - simulated RTU (NREL, Modelica-Spawn of EnergyPlus)",
       desc=("5-ton packaged rooftop unit (R410A, two-stage scroll compressor, TXV) serving a single-zone 5,500 ft2 "
             "small office in San Francisco (TMY3). Zone cooling setpoint 23 °C (73.4 °F) at all times with a "
             "0.5 K deadband; supply airflow 1000/1400/2000 CFM for off/stage 1/stage 2; ~180 CFM outdoor air. "
             "Simulated 20 July - 28 October."),
       points={"RTU_OA_TEMP": P(F, "outdoor air temperature"), "RTU_SA_TEMP": P(F, "supply air temperature"),
               "ZA_TEMP": P(F, "zone air temperature"), "ZA_TEMP_SPT": P(F, "zone temperature setpoint"),
               "RTU_STG_STA": P(FR, "compressor stage (0 off, 0.67 stage 1, 1 stage 2; interval mean)"),
               "RTU_SA_FLOW": P("CFM", "supply airflow"),
               "RTU_REFG_SUCT_TEMP": P(F, "refrigerant suction line temperature"),
               "RTU_REFG_DISC_TEMP": P(F, "refrigerant discharge line temperature"),
               "RTU_REFG_COND_TEMP": P(F, "refrigerant condenser outlet (liquid line) temperature"),
               "RTU_COMP_WATT": P("W", "compressor power"), "RTU_SA_FAN_WATT": P("W", "supply fan power"),
               "RTU_TOT_CAPA": P("W", "total cooling capacity"), "RTU_SEN_CAPA": P("W", "sensible cooling capacity"),
               "RTU_SA_HUM": P(RH, "supply air relative humidity"), "ZA_HUM": P(RH, "zone relative humidity"),
               "RTU_OA_HUM": P(RH, "outdoor air relative humidity"), "RTU_TOT_WATT": P("W", "unit total power"),
               "RTU_OA_FLOW": P("CFM", "outdoor airflow")},
       core=["RTU_OA_TEMP", "RTU_SA_TEMP", "ZA_TEMP", "ZA_TEMP_SPT", "RTU_STG_STA", "RTU_SA_FLOW",
             "RTU_REFG_SUCT_TEMP", "RTU_REFG_DISC_TEMP", "RTU_REFG_COND_TEMP", "RTU_COMP_WATT", "RTU_SA_FAN_WATT",
             "RTU_TOT_CAPA", "RTU_SEN_CAPA"],
       optional=["RTU_SA_HUM", "ZA_HUM", "RTU_OA_HUM", "RTU_TOT_WATT"], n_opt=2,
       operating=("RTU_STG_STA>0.6", 0.5), sp_pairs=[("ZA_TEMP", "ZA_TEMP_SPT")], cmd_pairs=[],
       excluded={"RTU_REFG_*_PRES": "logged values are an order of magnitude above R410A pressures in Pa (unit unclear)",
                 "RTU_RA_TEMP, RTU_RA_HUM, RTU_RA_FLOW": "duplicates of ZA_TEMP, ZA_HUM, RTU_SA_FLOW",
                 "RTU_OA_FLOW": "drops by exactly the condenser-fouling percentage (simulation artefact; would leak)"},
       test_months=[9],
       faults={"cond_fouling": "Condenser fouling (reduced condenser airflow)",
               "evap_fouling": "Evaporator fouling (reduced evaporator airflow)",
               "liquid_restriction": "Refrigerant liquid-line restriction",
               "suction_restriction": "Refrigerant suction-line restriction",
               "overcharge": "Refrigerant overcharge", "undercharge": "Refrigerant undercharge"})

system("RTU_FRP", family="RTU", oa="RTU_OA_TEMP", group_word="test season", attribution=ATTR_LBNL, ref="profile", tunit=F,
       dataset="LBNL FDD Data Sets - experimental RTU (ORNL Flexible Research Platform)",
       desc=("Trane YCD150 12.5-ton packaged rooftop unit (gas heat, two compressors, economizer) with a 10-zone VAV "
             "system with electric reheat in ORNL's two-story 3,200 ft2 Flexible Research Platform (unoccupied, "
             "emulated internal loads; Oak Ridge, TN). 55 °F supply air setpoint, economizer enabled below 50 °F "
             "outdoor air, 10 % minimum outdoor air, 1 inWC duct static pressure. Occupied 69.8/75.2 °F."),
       points={"RTU_OA_TEMP": P(F, "outdoor air temperature"), "RTU_MA_TEMP": P(F, "mixed air temperature"),
               "RTU_RA_TEMP": P(F, "return air temperature"), "RTU_SA_TEMP": P(F, "supply air temperature"),
               "RTU_OA_DMPR_DM": P(PCT, "outdoor air damper command (dataset logs 0-100)"),
               "RTU_RA_DMPR_DM": P(PCT, "return air damper command (dataset logs 0-100)"),
               "RTU_COMP_WATT_1": P("W", "compressor 1 power"), "RTU_COMP_WATT_2": P("W", "compressor 2 power"),
               "RTU_SA_FAN_WATT": P("W", "supply fan power"), "RTU_SA_FLOW": P("ACFM", "supply airflow"),
               "RTU_TOT_WATT": P("W", "RTU total power"), "HVAC_TOT_WATT": P("W", "HVAC total power incl. reheat"),
               "TERM_RM_TEMP_CSPT": P(F, "room cooling setpoint"), "TERM_RM_TEMP_HSPT": P(F, "room heating setpoint"),
               "OCCU_MOD": P(FR, "occupied mode (fraction of interval)"),
               **{f"TERM_RM_TEMP_{r}": P(F, f"room {r} temperature") for r in [102, 103, 104, 105, 106, 202, 203, 204, 205, 206]},
               **{f"VAV_RM_SAT_{r}": P(F, f"room {r} VAV discharge air temperature") for r in [102, 103, 104, 105, 106, 202, 203, 204, 205, 206]}},
       core=["RTU_OA_TEMP", "RTU_MA_TEMP", "RTU_RA_TEMP", "RTU_SA_TEMP", "RTU_OA_DMPR_DM", "RTU_COMP_WATT_1",
             "RTU_COMP_WATT_2", "RTU_SA_FAN_WATT", "RTU_SA_FLOW", "TERM_RM_TEMP_CSPT", "TERM_RM_TEMP_HSPT"],
       optional=["RTU_RA_DMPR_DM", "RTU_TOT_WATT", "HVAC_TOT_WATT", "TERM_RM_TEMP_102", "TERM_RM_TEMP_103",
                 "TERM_RM_TEMP_205", "TERM_RM_TEMP_206", "VAV_RM_SAT_103", "VAV_RM_SAT_204", "OCCU_MOD"],
       n_opt=3, operating=("OCCU_MOD>0.5", 0.5), sp_pairs=[], cmd_pairs=[],
       excluded={"RTU_GAS_CSUM": "always 0"},
       faults={"sa_temp_bias": "Supply air temperature sensor bias",
               "eco_setpoint": "Incorrect economizer changeover setpoint",
               "oa_damper_stuck": "Outdoor air damper stuck"})

system("RTU_FIELD", family="RTU", oa="RTU_OA_TEMP", group_word="site", max_per_cond=400, max_per_cond_test=50, attribution=ATTR_LBNL, ref="profile", tunit=C,
       dataset="LBNL FDD Data Sets - field-measured RTUs (University of Connecticut)",
       desc=("Packaged rooftop unit (7.5-10 ton, two refrigerant circuits) on a commercial building in Connecticut, "
             "monitored in the field with an add-on FDD sensor kit (refrigerant pressures and temperatures, air "
             "temperatures/humidity, power, airflow). Summer cooling season data."),
       points={"RTU_OA_TEMP": P(C, "outdoor air temperature"), "RTU_MA_TEMP": P(C, "mixed air temperature"),
               "RTU_RA_TEMP": P(C, "return air temperature"), "RTU_SA_TEMP": P(C, "supply air temperature"),
               "ZA_TEMP": P(C, "indoor air temperature"), "RTU_SA_FLOW": P("CFM", "supply airflow"),
               "RTU_COMP_WATT": P("W", "stage 1 (circuit 1) compressor power"),
               "RTU_SA_FAN_WATT": P("W", "fan power"), "RTU_TOT_WATT": P("W", "unit total power"),
               "RTU_REFG_SUCT_PRES_1": P("bar", "circuit 1 suction pressure"),
               "RTU_REFG_SUCT_PRES_2": P("bar", "circuit 2 suction pressure"),
               "RTU_REFG_DISC_PRES_1": P("bar", "circuit 1 discharge pressure"),
               "RTU_REFG_DISC_PRES_2": P("bar", "circuit 2 discharge pressure"),
               "RTU_REFG_SUCT_TEMP_1": P(C, "circuit 1 suction line temperature"),
               "RTU_REFG_SUCT_TEMP_2": P(C, "circuit 2 suction line temperature"),
               "RTU_REFG_DISC_TEMP_1": P(C, "circuit 1 discharge line temperature"),
               "RTU_REFG_DISC_TEMP_2": P(C, "circuit 2 discharge line temperature"),
               "RTU_REFG_COND_TEMP_1": P(C, "circuit 1 liquid line temperature"),
               "RTU_REFG_COND_TEMP_2": P(C, "circuit 2 liquid line temperature"),
               "RTU_LA_COND_TEMP": P(C, "air temperature leaving condenser"),
               "RTU_SA_HUM": P(RH, "supply air humidity"), "RTU_RA_HUM": P(RH, "return air humidity")},
       core=["RTU_OA_TEMP", "RTU_RA_TEMP", "RTU_SA_TEMP", "RTU_TOT_WATT", "RTU_COMP_WATT", "RTU_SA_FAN_WATT",
             "RTU_REFG_SUCT_PRES_1", "RTU_REFG_SUCT_PRES_2", "RTU_REFG_DISC_PRES_1", "RTU_REFG_DISC_PRES_2",
             "RTU_REFG_DISC_TEMP_1", "RTU_REFG_DISC_TEMP_2"],
       optional=["RTU_MA_TEMP", "ZA_TEMP", "RTU_SA_FLOW", "RTU_REFG_SUCT_TEMP_1", "RTU_REFG_SUCT_TEMP_2",
                 "RTU_REFG_COND_TEMP_1", "RTU_REFG_COND_TEMP_2", "RTU_LA_COND_TEMP", "RTU_SA_HUM"],
       n_opt=3, operating=("RTU_COMP_WATT>300", 0.3), sp_pairs=[], cmd_pairs=[],
       excluded={"ZA_HUM": "constant negative value (failed sensor)"},
       faults={"staging": "Compressor staging fault (stage 2 does not engage)",
               "undercharge": "Refrigerant undercharge",
               "overcharge": "Refrigerant overcharge", "cond_fouling": "Condenser fouling (reduced condenser airflow)"})

_ERS_MAP = {"AHU: Supply Air Temperature": "SA_TEMP", "AHU: Supply Air Temperature Set Point": "SA_TEMPSPT",
            "AHU: Outdoor Air Temperature": "OA_TEMP", "AHU: Mixed Air Temperature": "MA_TEMP",
            "AHU: Return Air Temperature": "RA_TEMP", "AHU: Supply Air Fan Status": "SF_STS",
            "AHU: Return Air Fan Status": "RF_STS", "AHU: Supply Air Fan Speed Control Signal": "SF_CS",
            "AHU: Return Air Fan Speed Control Signal": "RF_CS", "AHU: Exhaust Air Damper Control Signal": "EA_DMPR_DM",
            "AHU: Outdoor Air Damper Control Signal": "OA_DMPR_DM", "AHU: Return Air Damper Control Signal": "RA_DMPR_DM",
            "AHU: Cooling Coil Valve Control Signal": "CHWC_VLV_DM", "AHU: Heating Coil Valve Control Signal": "HWC_VLV_DM",
            "AHU: Supply Air Duct Static Pressure Set Point": "SA_SPSPT", "AHU: Supply Air Duct Static Pressure": "SA_SP",
            "Occupancy Mode Indicator": "OCC_MODE",
            "AHU: Supply Air Temperature Heating Set Point": "SA_TEMPSPT_HTG",
            "AHU: Supply Air Temperature Cooling Set Point": "SA_TEMPSPT_CLG"}
_ERS_POINTS = {"SA_TEMP": P(F, "AHU: Supply Air Temperature"), "SA_TEMPSPT": P(F, "AHU: Supply Air Temperature Set Point"),
               "OA_TEMP": P(F, "AHU: Outdoor Air Temperature"), "MA_TEMP": P(F, "AHU: Mixed Air Temperature"),
               "RA_TEMP": P(F, "AHU: Return Air Temperature"), "SF_STS": P(FR, "AHU: Supply Air Fan Status"),
               "SF_CS": P(FR, "AHU: Supply Air Fan Speed Control Signal"),
               "RF_CS": P(FR, "AHU: Return Air Fan Speed Control Signal"),
               "EA_DMPR_DM": P(FR, "AHU: Exhaust Air Damper Control Signal"),
               "OA_DMPR_DM": P(FR, "AHU: Outdoor Air Damper Control Signal"),
               "RA_DMPR_DM": P(FR, "AHU: Return Air Damper Control Signal"),
               "CHWC_VLV_DM": P(FR, "AHU: Cooling Coil Valve Control Signal"),
               "HWC_VLV_DM": P(FR, "AHU: Heating Coil Valve Control Signal"),
               "SA_SPSPT": P("in.w.g.", "AHU: Supply Air Duct Static Pressure Set Point"),
               "SA_SP": P("in.w.g.", "AHU: Supply Air Duct Static Pressure"),
               "OCC_MODE": P(FR, "Occupancy Mode Indicator (fraction of interval)"),
               "SA_TEMPSPT_HTG": P(F, "AHU: Supply Air Temperature Heating Set Point"),
               "SA_TEMPSPT_CLG": P(F, "AHU: Supply Air Temperature Cooling Set Point")}
_ERS_FAULTS = {"oa_damper_stuck": "Outdoor air damper stuck", "hc_valve_leak": "Heating coil valve leaking",
               "cc_valve_stuck": "Cooling coil valve stuck"}
_ERS_DESC = ("Multi-zone VAV air handling unit (AHU-A) of the Energy Resource Station, Iowa (ASHRAE RP-1312), "
             "serving four zones; chilled- and hot-water coils, economizer, variable-speed supply and return fans, "
             "55 °F supply air setpoint.")
for _sid, _origin, _ds in [("AHU_ERS_LAB", "lab", "experimental"), ("AHU_ERS_SIM", "simulated", "simulated")]:
    system(_sid, family="AHU", attribution=ATTR_910, ref="profile", tunit=F, rename=_ERS_MAP, oa="OA_TEMP",
           dataset=f"Data Sets for Evaluation of Building FDD Algorithms - ASHRAE RP-1312 MZVAV AHU ({_ds})",
           desc=_ERS_DESC + (" Measured in the test facility." if _origin == "lab" else
                             " HVACSIM+-type simulation of the same facility."),
           points=_ERS_POINTS,
           core=["OA_TEMP", "MA_TEMP", "RA_TEMP", "SA_TEMP", "SA_TEMPSPT", "OA_DMPR_DM", "RA_DMPR_DM",
                 "CHWC_VLV_DM", "HWC_VLV_DM", "SF_CS", "SA_SP", "SA_SPSPT"],
           optional=["RF_CS", "EA_DMPR_DM", "OCC_MODE"], n_opt=1, operating=("SF_STS>0.5", 0.5),
           sp_pairs=[("SA_TEMP", "SA_TEMPSPT"), ("SA_SP", "SA_SPSPT")], cmd_pairs=[], faults=dict(_ERS_FAULTS))

for _sid, _kind, _season in [("SZCAV", "constant-air-volume", "winter (March 2017)"),
                             ("SZVAV", "variable-air-volume", "summer (September 2017)")]:
    system(_sid, family="AHU", attribution=ATTR_910, ref="profile", tunit=F, rename=_ERS_MAP, oa="OA_TEMP",
           halfday_all=True,
           dataset=f"Data Sets for Evaluation of Building FDD Algorithms - LBNL FLEXLAB single-zone {_kind} AHU (experimental)",
           desc=(f"Single-zone {_kind} air handling unit serving test cell X3A of LBNL's FLEXLAB (Berkeley, CA) with "
                 f"emulated commercial internal loads; chilled- and hot-water coils, outdoor/return/exhaust dampers. "
                 f"Tests in {_season}."),
           points=_ERS_POINTS,
           core=["OA_TEMP", "MA_TEMP", "RA_TEMP", "SA_TEMP", "SA_TEMPSPT_HTG", "SA_TEMPSPT_CLG", "OA_DMPR_DM",
                 "RA_DMPR_DM", "CHWC_VLV_DM", "HWC_VLV_DM", "SF_CS"],
           optional=["EA_DMPR_DM", "OCC_MODE"], n_opt=1, operating=("SF_STS>0.5", 0.5), sp_pairs=[], cmd_pairs=[],
           faults={"oa_damper_stuck": "Outdoor air damper stuck", "oa_damper_leak": "Outdoor air damper leaking",
                   "hc_valve_stuck": "Heating coil valve stuck", "hc_valve_leak": "Heating coil valve leaking",
                   "cc_valve_stuck": "Cooling coil valve stuck", "cc_valve_leak": "Cooling coil valve leaking"})


# ============================================================================ conditions (file inventories)
def _num(s):
    return float(s.replace("%", "").replace("C", "").replace("+", ""))


def _pick_test(conds, key=lambda c: c.ivalue):
    """Hold out one whole file per fault type with >= 2 intensity files: the middle one in sorted order
    (deterministic), so test intensities are bracketed by training intensities where possible."""
    kept = []
    for c in conds:
        S = SYS[c.system]
        if any(re.search(rx, c.cid) for rx in S.get("drop_files", {})):
            continue
        c.fault = S.get("rename_faults", {}).get(c.fault, c.fault)
        kept.append(c)
    conds = kept
    by = defaultdict(list)
    for c in conds:
        if c.fault != "normal":
            by[c.fault].append(c)
    for f, cs in by.items():
        if len(cs) >= 2:
            cs = sorted(cs, key=lambda c: (key(c) if not math.isnan(key(c)) else 0, c.cid))
            cs[len(cs) // 2].split = "test"
            for c in cs:
                if c.split != "test":
                    c.split = "train"
        else:
            cs[0].split = "time"
    for c in conds:
        if c.fault == "normal":
            c.split = "time"
    return conds


def conditions(root):
    pq = os.path.join(root, "parquet5")
    out = []

    def files(sub):
        d = os.path.join(pq, sub)
        return sorted(f[:-8] for f in os.listdir(d) if f.endswith(".parquet"))

    # ---- SDAHU
    cs = []
    sub = "SDAHU/LBNL_FDD_Dataset_SDAHU"
    for s in files(sub):
        f = f"{sub}/{s}.parquet"
        if s == "AHU_annual":
            cs.append(Cond("SDAHU", "fault_free", f, "normal"))
        elif m := re.match(r"coi_bias_(-?\d+)_annual", s):
            v = int(m[1]); cs.append(Cond("SDAHU", s, f, "sa_temp_bias", f"{v:+d} °C", v))
        elif m := re.match(r"coi_leakage_(\d+)_annual", s):
            v = int(m[1]); cs.append(Cond("SDAHU", s, f, "cc_valve_leak", f"{v} % leakage", v))
        elif m := re.match(r"coi_stuck_(\d+)_annual", s):
            v = int(m[1]); cs.append(Cond("SDAHU", s, f, "cc_valve_stuck", f"stuck at {v} %", v))
        elif m := re.match(r"damper_stuck_(\d+)_annual", s):
            v = int(m[1]); cs.append(Cond("SDAHU", s, f, "oa_damper_stuck", f"stuck at {v} %", v))
        elif m := re.match(r"oa_bias_(-?\d+)_annual", s):
            v = int(m[1]); cs.append(Cond("SDAHU", s, f, "oa_temp_bias", f"{v:+d} °C", v))
    out += _pick_test(cs)

    # ---- DDAHU
    cs = []
    sub = "DDAHU/" + os.listdir(os.path.join(pq, "DDAHU"))[0]
    for s in files(sub):
        f = f"{sub}/{s}.parquet"; t = s.replace("DualDuct_", "").rstrip("_")
        if t == "FaultFree":
            cs.append(Cond("DDAHU", "fault_free", f, "normal")); continue
        if t == "CoolSeqUnstable":
            cs.append(Cond("DDAHU", s, f, "cool_seq_unstable")); continue
        if t == "HeatSeqUnstable":
            cs.append(Cond("DDAHU", s, f, "heat_seq_unstable")); continue
        if m := re.match(r"DMPRStuck_(Cold|Hot|OA)_(\d+)$", t):
            fid = {"Cold": "cold_damper_stuck", "Hot": "hot_damper_stuck", "OA": "oa_damper_stuck"}[m[1]]
            v = int(m[2]); lab = {0: "stuck fully closed (0 %)", 100: "stuck fully open (100 %)"}.get(v, f"stuck at {v} %")
            cs.append(Cond("DDAHU", s, f, fid, lab, v)); continue
        if m := re.match(r"Fouling_(Cooling|Heating)_(Airside|Waterside)_(Minor|Moderate|Severe)$", t):
            fid = ("cc" if m[1] == "Cooling" else "hc") + "_foul_" + ("air" if m[2] == "Airside" else "water")
            cs.append(Cond("DDAHU", s, f, fid, m[3], {"Minor": 1, "Moderate": 2, "Severe": 3}[m[3]])); continue
        if m := re.match(r"SensorBias_(CSA|HSA)_([+-]?\d)C$", t):
            v = int(m[2]); cs.append(Cond("DDAHU", s, f, m[1].lower() + "_temp_bias", f"{v:+d} °C", v)); continue
        if m := re.match(r"SensorBias_(CSP|HSP)_([+-]?\d)inwg$", t):
            v = int(m[2]) / 10
            cs.append(Cond("DDAHU", s, f, {"CSP": "csa", "HSP": "hsa"}[m[1]] + "_press_bias", f"{v:+.1f} in.w.g.", v)); continue
        if m := re.match(r"VLVStuck_(Cooling|Heating)_(\d+)%?$", t):
            v = int(m[2]); lab = {0: "stuck fully closed (0 %)", 100: "stuck fully open (100 %)"}.get(v, f"stuck at {v} %")
            cs.append(Cond("DDAHU", s, f, ("cc" if m[1] == "Cooling" else "hc") + "_valve_stuck", lab, v)); continue
        print("DDAHU unparsed", s, file=sys.stderr)
    out += _pick_test(cs)

    # ---- FPU
    for kind in ["PFPU", "SFPU"]:
        cs = []
        base = os.path.join(pq, "FPU")
        for dp, _, fs in os.walk(base):
            for fn in sorted(fs):
                if not (fn.endswith(".parquet") and fn.startswith(kind)):
                    continue
                s = fn[:-8]; f = os.path.relpath(os.path.join(dp, fn), pq); t = s[len(kind) + 1:].rstrip("_")
                if t == "FaultFree":
                    cs.append(Cond(kind, "fault_free", f, "normal")); continue
                if m := re.match(r"ReheatCoilFouling_(Airside|Waterside)_(Minor|Moderate|Severe)$", t):
                    cs.append(Cond(kind, s, f, "rh_foul_" + ("air" if m[1] == "Airside" else "water"), m[2],
                                   {"Minor": 1, "Moderate": 2, "Severe": 3}[m[2]])); continue
                if m := re.match(r"ReheatVLVLeak_(\d+)%?MaxFlow$", t):
                    v = int(m[1]); cs.append(Cond(kind, s, f, "rh_valve_leak", f"{v} % of max flow", v)); continue
                if m := re.match(r"ReheatVLVStuck_(\d+)%?$", t):
                    v = int(m[1]); lab = {0: "stuck fully closed (0 %)", 100: "stuck fully open (100 %)"}.get(v, f"stuck at {v} %")
                    cs.append(Cond(kind, s, f, "rh_valve_stuck", lab, v)); continue
                if m := re.match(r"VAVDMPRStuck_(\d+)%?$", t):
                    v = int(m[1]); lab = {0: "stuck fully closed (0 %)", 100: "stuck fully open (100 %)"}.get(v, f"stuck at {v} %")
                    cs.append(Cond(kind, s, f, "vav_damper_stuck", lab, v)); continue
                if m := re.match(r"SensorBias_RMTEMP_([+-]?\d)C$", t):
                    v = int(m[1]); cs.append(Cond(kind, s, f, "rm_temp_bias", f"{v:+d} °C", v)); continue
                if m := re.match(r"SensorBias_VAVAirflow_([+-]?\d+)CFM$", t):
                    v = int(m[1]); cs.append(Cond(kind, s, f, "airflow_bias", f"{v:+d} CFM", v)); continue
                if t == "RMTEMPUnstable":
                    cs.append(Cond(kind, s, f, "rm_temp_unstable")); continue
                if t == "VAVDMPRUnstable":
                    cs.append(Cond(kind, s, f, "vav_damper_unstable")); continue
                if t == "VAVFanRestrictFlow":
                    cs.append(Cond(kind, s, f, "fan_restricted")); continue
                print(kind, "unparsed", s, file=sys.stderr)
        out += _pick_test(cs)

    # ---- FCU
    cs = []
    sub = "FCU/LBNL_FDD_Dataset_FCU"
    for s in files(sub):
        f = f"{sub}/{s}.parquet"; t = s[4:]
        stuck = lambda v: {0: "stuck fully closed (0 %)", 100: "stuck fully open (100 %)"}.get(v, f"stuck at {v} %")
        if t == "FaultFree":
            cs.append(Cond("FCU", "fault_free", f, "normal"))
        elif m := re.match(r"OADMPRLeak_(\d+)$", t):
            v = int(m[1]); cs.append(Cond("FCU", s, f, "oa_damper_leak", f"{v} % leakage (damper face area +{v} %)", v))
        elif m := re.match(r"OADMPRStuck_(\d+)$", t):
            v = int(m[1]); cs.append(Cond("FCU", s, f, "oa_damper_stuck", stuck(v), v))
        elif m := re.match(r"VLVLeak_(Heating|Cooling)_(\d+)$", t):
            v = int(m[2]); cs.append(Cond("FCU", s, f, ("hc" if m[1] == "Heating" else "cc") + "_valve_leak", f"{v} % of max flow", v))
        elif m := re.match(r"VLVStuck_(Heating|Cooling)_(\d+)$", t):
            v = int(m[2]); cs.append(Cond("FCU", s, f, ("hc" if m[1] == "Heating" else "cc") + "_valve_stuck", stuck(v), v))
        elif m := re.match(r"SensorBias_RMTemp_([+-]\d)C$", t):
            v = int(m[1]); cs.append(Cond("FCU", s, f, "rm_temp_bias", f"{v:+d} °C", v))
        elif m := re.match(r"Fouling_(Cooling|Heating)_(Airside|Waterside)_(Minor|Moderate|Severe)$", t):
            fid = ("cc" if m[1] == "Cooling" else "hc") + "_foul_" + ("air" if m[2] == "Airside" else "water")
            cs.append(Cond("FCU", s, f, fid, m[3], {"Minor": 1, "Moderate": 2, "Severe": 3}[m[3]]))
        elif m := re.match(r"FilterRestriction_(\d+)%$", t):
            v = int(m[1]); cs.append(Cond("FCU", s, f, "filter_restriction", f"{v} % airflow reduction", v))
        else:
            fid = {"OABlockage": "oa_inlet_blockage", "FanOutletBlockage": "fan_outlet_blockage",
                   "Control_CoolingReverse": "cooling_reverse", "Control_HeatingReverse": "heating_reverse",
                   "Control_Unstable": "unstable"}.get(t)
            if fid:
                cs.append(Cond("FCU", s, f, fid))
            else:
                print("FCU unparsed", s, file=sys.stderr)
    out += _pick_test(cs)

    # ---- CHILLER
    cs = []
    sub = "Chiller_Plant"
    for s in files(sub):
        f = f"{sub}/{s}.parquet"; t = s.replace("ChillerPlant", "").lstrip("_")
        if t == "":
            cs.append(Cond("CHILLER", "fault_free", f, "normal"))
        elif m := re.match(r"chiller_bias_(-?\d+)$", t):
            v = int(m[1]); cs.append(Cond("CHILLER", s, f, "chw_temp_bias", f"{v:+d} °C", v))
        elif m := re.match(r"coolingtower_bias_(-?\d+)$", t):
            v = int(m[1]); cs.append(Cond("CHILLER", s, f, "ct_temp_bias", f"{v:+d} °C", v))
        elif m := re.match(r"secondary_chilled_water_pressure_bias_(-?\d+)$", t):
            v = int(m[1]); cs.append(Cond("CHILLER", s, f, "dp_bias", f"{v:+d} %", v))
        elif m := re.match(r"bypass_leakage_(\d+)$", t):
            v = int(m[1]); cs.append(Cond("CHILLER", s, f, "bypass_leak", f"{v} % leakage", v))
        elif m := re.match(r"bypass_stuck_(\d+)$", t):
            v = int(m[1]); cs.append(Cond("CHILLER", s, f, "bypass_stuck", f"stuck at {v} %", v))
        elif m := re.match(r"(coolingtower|chiller)_fouling_(\d+)$", t):
            v = int(m[2])
            cs.append(Cond("CHILLER", s, f, "ct_fouling" if m[1] == "coolingtower" else "chiller_fouling",
                           f"heat transfer coefficient x {v/100:.2f}", -v))
        elif t == "coolingtower_PI":
            cs.append(Cond("CHILLER", s, f, "ct_pi_tuning"))
        else:
            print("CHILLER unparsed", s, file=sys.stderr)
    out += _pick_test(cs)

    # ---- BOILER
    cs = []
    sub = "Boiler_Plant/LBNL_FDD_Dataset_Boiler_Plant"
    for s in files(sub):
        f = f"{sub}/{s}.parquet"; t = s.replace("BoilerPlant", "").lstrip("_")
        if t == "":
            cs.append(Cond("BOILER", "fault_free", f, "normal"))
        elif m := re.match(r"boiler_bias_(-?\d+)$", t):
            v = int(m[1]); cs.append(Cond("BOILER", s, f, "boiler_temp_bias", f"{v:+d} °C", v))
        elif m := re.match(r"hot_water_temp_bias_(-?\d+)$", t):
            v = int(m[1]); cs.append(Cond("BOILER", s, f, "hw_temp_bias", f"{v:+d} °C", v))
        elif m := re.match(r"hot_water_pressure_bias_(-?\d+)$", t):
            v = int(m[1]); cs.append(Cond("BOILER", s, f, "dp_bias", f"{v:+d} %", v))
        elif m := re.match(r"boiler_foul_(\d+)$", t):
            v = int(m[1]); cs.append(Cond("BOILER", s, f, "boiler_fouling", f"heat transfer coefficient x {v/100:.2f}", -v))
        elif t == "boiler_PI":
            cs.append(Cond("BOILER", s, f, "boiler_pi_tuning"))
        else:
            print("BOILER unparsed", s, file=sys.stderr)
    out += _pick_test(cs)

    # ---- RTU simulated
    cs = []
    sub = "RTU/Simulated_RTU"
    for s in files(sub):
        f = f"{sub}/{s}.parquet"; t = s.replace("RTU_sim_", "")
        if t == "baseline":
            cs.append(Cond("RTU_SIM", "fault_free", f, "normal"))
        elif m := re.match(r"(cond|evap)fouling(\d+)$", t):
            v = int(m[2]); cs.append(Cond("RTU_SIM", s, f, m[1] + "_fouling", f"{v} % airflow reduction", v))
        elif m := re.match(r"(liquid|suction)pipe(\d+)bar$", t):
            v = int(m[2]); cs.append(Cond("RTU_SIM", s, f, m[1] + "_restriction", f"{v} bar pressure drop", v))
        elif m := re.match(r"(over|under)charge(\d+)$", t):
            v = int(m[2]); cs.append(Cond("RTU_SIM", s, f, m[1] + "charge", f"{v} % {m[1]}charge", v))
        else:
            print("RTU_SIM unparsed", s, file=sys.stderr)
    out += _pick_test(cs)

    # ---- RTU experimental (ORNL FRP): one day per fault x intensity x season. Spring 2021 = test season.
    sub = "RTU/ORNL_RTU"
    for s in files(sub):
        f = f"{sub}/{s}.parquet"
        m = re.match(r"(.*)_(Fall_2020|Spring_2021|Summer_2021|Winter_2022)$", s)
        base, season = m[1], m[2]
        split = "test" if season == "Spring_2021" else "train"
        c = None
        if base == "ERTU":
            c = Cond("RTU_FRP", f"fault_free_{season}", f, "normal")
        elif mm := re.match(r"SA_temp_bias_(-?\d+)$", base):
            v = int(mm[1]); c = Cond("RTU_FRP", s, f, "sa_temp_bias", f"{v:+d} °C", v)
        elif mm := re.match(r"Inc_Eco_SP_(-?\d+)$", base):
            v = int(mm[1]); c = Cond("RTU_FRP", s, f, "eco_setpoint", f"{v:+d} °C ({10 + v} °C instead of 10 °C)", v)
        elif mm := re.match(r"OA_damper_stuck_(\d+)$", base):
            v = int(mm[1]); c = Cond("RTU_FRP", s, f, "oa_damper_stuck", f"stuck at {v} %", v)
        if c is None:
            print("RTU_FRP unparsed", s, file=sys.stderr); continue
        c.split, c.origin, c.group = split, "lab", season
        out.append(c)

    # ---- RTU field: time split (last quarter of each file -> test)
    sub = "RTU/Field_RTU"
    for s, fid, lab in [("Site1_Staging_Fault", "staging", "stage 2 never engages"), ("Site1_Unfaulted", "normal", ""),
                        ("Site2_Undercharged40", "undercharge", "40 % undercharge on circuit B"),
                        ("Site2_Unfaulted", "normal", "")]:
        out.append(Cond("RTU_FIELD", s, f"{sub}/{s}.parquet", fid, lab, split="time", origin="field", group=s[:5]))

    # ---- OEDI 910 day-based sets. Only days where the inventory tables and the ground-truth column agree.
    def days(sys_id, fname, spec, origin):
        for day, fid, lab, v, split in spec:
            out.append(Cond(sys_id, f"{fname}_{day}", f"OEDI910/{fname}.parquet", fid, lab, v, day=day,
                            split=split, origin=origin, group=fname))

    nan = math.nan
    days("AHU_ERS_LAB", "MZVAV-2-1", [
        ("2007-08-28", "hc_valve_leak", "stage 1 (0.4 GPM bypass)", 0.4, "train"),
        ("2007-08-29", "hc_valve_leak", "stage 2 (1.0 GPM bypass)", 1.0, "test"),
        *[(d, "normal", "", nan, "test" if d in ("2008-09-04", "2009-02-16", "2009-05-05") else "train")
          for d in ["2008-08-19", "2008-08-25", "2008-09-04", "2009-01-19", "2009-02-16", "2009-02-17",
                    "2009-05-03", "2009-05-04", "2009-05-05", "2009-05-06"]]], "lab")
    days("AHU_ERS_SIM", "MZVAV-2-2", [
        ("2008-02-12", "oa_damper_stuck", "stuck fully closed (0 %)", 0, "train"),
        ("2008-05-07", "oa_damper_stuck", "stuck fully closed (0 %)", 0, "train"),
        ("2008-05-08", "oa_damper_stuck", "stuck at 40 %", 40, "train"),
        ("2007-09-05", "oa_damper_stuck", "stuck at 45 %", 45, "test"),
        ("2007-09-06", "oa_damper_stuck", "stuck at 55 %", 55, "train"),
        ("2007-08-28", "hc_valve_leak", "stage 1 (0.4 GPM bypass)", 0.4, "train"),
        ("2007-08-29", "hc_valve_leak", "stage 2 (1.0 GPM bypass)", 1.0, "test"),
        ("2007-08-30", "hc_valve_leak", "stage 3 (2.0 GPM bypass)", 2.0, "train"),
        ("2008-05-06", "cc_valve_stuck", "stuck fully closed (0 %)", 0, "train"),
        ("2007-08-31", "cc_valve_stuck", "stuck fully open (100 %)", 100, "train"),
        ("2008-05-15", "cc_valve_stuck", "stuck fully open (100 %)", 100, "train"),
        ("2007-09-01", "cc_valve_stuck", "stuck at 15 %", 15, "test"),
        ("2007-09-02", "cc_valve_stuck", "stuck at 65 %", 65, "train"),
        *[(d, "normal", "", nan, "test" if d in ("2008-08-30", "2008-09-05", "2009-02-11", "2009-05-07") else "train")
          for d in ["2008-08-27", "2008-08-28", "2008-08-29", "2008-08-30", "2008-08-31", "2008-09-01", "2008-09-04",
                    "2008-09-05", "2009-02-11", "2009-05-06", "2009-05-07", "2009-05-08", "2009-05-15"]]], "simulated")
    days("SZCAV", "SZCAV", [
        ("2017-03-18", "oa_damper_stuck", "stuck fully open (100 %)", 100, "train"),
        ("2017-03-19", "oa_damper_stuck", "stuck at 50 %", 50, "test"),
        ("2017-03-20", "oa_damper_leak", "leaking 20 % of max damper flow", 20, "train"),
        ("2017-03-21", "oa_damper_leak", "leaking 50 % of max damper flow", 50, "test"),
        ("2017-03-24", "hc_valve_stuck", "stuck fully closed (0 %)", 0, "train"),
        ("2017-03-25", "hc_valve_stuck", "stuck fully open (100 %)", 100, "train"),
        ("2017-03-26", "hc_valve_stuck", "stuck at 50 %", 50, "test"),
        ("2017-03-22", "hc_valve_leak", "leaking 5 % of max valve flow", 5, "train"),
        ("2017-03-23", "hc_valve_leak", "leaking 40 % of max valve flow", 40, "test"),
        ("2017-03-11", "cc_valve_stuck", "stuck fully closed (0 %)", 0, "train"),
        ("2017-03-12", "cc_valve_stuck", "stuck fully open (100 %)", 100, "train"),
        ("2017-03-31", "cc_valve_stuck", "stuck at 50 %", 50, "test"),
        ("2017-03-15", "cc_valve_leak", "leaking 5 % of max valve flow", 5, "train"),
        ("2017-03-16", "cc_valve_leak", "leaking 50 % of max valve flow", 50, "test"),
        ("2017-04-01", "normal", "", nan, "halfday")], "lab")
    days("SZVAV", "SZVAV", [
        ("2017-09-11", "cc_valve_leak", "leaking 50 % of max valve flow", 50, "halfday"),
        ("2017-09-12", "hc_valve_leak", "leaking 40 % of max valve flow", 40, "halfday"),
        ("2017-09-14", "hc_valve_stuck", "stuck fully open (100 %)", 100, "train"),
        ("2017-09-15", "hc_valve_stuck", "stuck at 50 %", 50, "test"),
        ("2017-09-18", "oa_damper_stuck", "stuck at minimum position", 10, "train"),
        ("2017-09-19", "oa_damper_stuck", "stuck fully open (100 %)", 100, "test"),
        ("2017-09-22", "cc_valve_stuck", "stuck fully open (100 %)", 100, "halfday"),
        *[(d, "normal", "", nan, "test" if d == "2017-09-23" else "train")
          for d in ["2017-09-20", "2017-09-21", "2017-09-23", "2017-09-24"]]], "lab")
    for c in out:
        if c.group == "" and SYS[c.system]["ref"] == "counterfactual":
            c.group = "annual"
    return out


# ============================================================================ data access
class Store:
    def __init__(self, root):
        self.pq = os.path.join(root, "parquet5")
        self.cache = {}

    def load(self, cond: Cond):
        key = (cond.file, cond.day)
        if key in self.cache:
            return self.cache[key]
        d = pd.read_parquet(os.path.join(self.pq, cond.file))
        ren = SYS[cond.system].get("rename")
        if ren:
            d.columns = [c.strip() for c in d.columns]
            d = d.rename(columns=ren)
        if cond.day:
            d = d.loc[cond.day]
        if len(self.cache) > 6:
            self.cache.pop(next(iter(self.cache)))
        self.cache[key] = d
        return d


def split_mask(cond: Cond, idx: pd.DatetimeIndex, want: str):
    """Boolean mask of timestamps usable for split `want` ('train' or 'test') in this condition."""
    S = SYS[cond.system]
    n = len(idx)
    if cond.split in ("train", "test"):
        ok = np.full(n, cond.split == want)
        if S.get("halfday_all"):   # the system's single fault-free day is split AM/PM: keep time of day balanced
            ok &= (idx.hour >= 13) if want == "test" else (idx.hour < 13)
        if S["ref"] == "counterfactual":       # whole held-out files, but also keep the shared months clean
            tm = np.isin(idx.month, S["test_months"])
            ok &= tm if want == "test" else ~tm
        return ok
    if cond.split == "time":
        if S["ref"] == "counterfactual":
            tm = np.isin(idx.month, S["test_months"])
            return tm if want == "test" else ~tm
        # field: last quarter of the record (by calendar day) is test
        days_ = idx.normalize()
        u = np.unique(days_)
        cut = u[int(len(u) * 0.75)]
        return (days_ >= cut) if want == "test" else (days_ < cut)
    if cond.split == "halfday":
        pm = idx.hour >= 13
        return pm if want == "test" else ~pm
    raise ValueError(cond.split)


def block_id(cond: Cond, idx):
    """Windows may not cross these blocks (month / day / half-day), so train and test never share a window."""
    S = SYS[cond.system]
    if cond.split == "halfday":
        return idx.normalize().astype("int64") // 10**9 + (idx.hour >= 13)
    if S["ref"] == "counterfactual":
        return idx.year * 100 + idx.month
    if cond.split == "time":
        return idx.normalize().astype("int64") // 10**9
    return np.zeros(len(idx), dtype=np.int64)


def operating_mask(S, d):
    expr, _ = S["operating"]
    m = re.match(r"(\w+)(==|>)([\d.]+)$", expr)
    if m:
        col, op, v = m[1], m[2], float(m[3])
        x = d[col].to_numpy()
        return (np.abs(x - v) < 1e-6) if op == "==" else (x > v)
    return d[expr].to_numpy() >= 0.5


# ============================================================================ deltas, rendering
FLOOR = {"W": 20.0, "kW": 1.0, "CFM": 15.0, "ACFM": 15.0, "GPM": 0.5, "inH2O": 2.0, "in.w.g.": 0.05, "bar": 0.2,
         "rev/s": 0.3}


def delta_threshold(unit, scale):
    fixed = {F: 1.0, C: 0.55, FR: 0.05, PCT: 5.0, RH: 3.0, "mode": 0.2}
    if unit in fixed:
        return fixed[unit]
    return max(0.05 * (scale if math.isfinite(scale) else 0.0), FLOOR.get(unit, 1e-3))


def fmt(v, unit):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return ""
    if unit in (FR, "mode"):
        return f"{v:.2f}"
    if unit in ("in.w.g.", "bar"):
        return f"{v:.2f}"
    if unit in (F, C, RH, PCT):
        return f"{v:.1f}"
    a = abs(v)
    if a >= 100:
        return f"{v:.0f}"
    if a >= 10:
        return f"{v:.1f}"
    return f"{v:.2f}"


def agg(d, res):
    """5-min frame -> res-minute means (aligned to the window start)."""
    if res == 5:
        return d
    k = res // 5
    g = np.arange(len(d)) // k
    out = d.groupby(g).mean()
    out.index = d.index[::k][: len(out)]
    return out


def render_table(w, cols, S, res):
    units = {c: S["points"][c][0] for c in cols}
    const, var = [], []
    for c in cols:
        x = w[c].to_numpy(dtype=float)
        if np.all(np.isnan(x)):
            continue
        rng_ = np.nanmax(x) - np.nanmin(x)
        if rng_ < 1e-9 * max(1.0, abs(np.nanmax(x))) or (units[c] in (FR, "mode") and rng_ < 0.005):
            const.append(c)
        else:
            var.append(c)
    lines = ["time," + ",".join(var)]
    for t, row in w[var].iterrows():
        lines.append(t.strftime("%H:%M") + "," + ",".join(fmt(row[c], units[c]) for c in var))
    cst = ", ".join(f"{c}={fmt(float(np.nanmean(w[c])), units[c])}" for c in const)
    return "\n".join(lines), cst, var, const


def legend(cols, S):
    return "\n".join(f"- {c}: {S['points'][c][1]} [{S['points'][c][0]}]" for c in cols)


def window_header(cond, w, res, S):
    t0, t1 = w.index[0], w.index[-1] + pd.Timedelta(minutes=res)
    dow = t0.strftime("%A")
    if S["ref"] == "counterfactual":
        when = f"{t0.strftime('%B')}, {dow}, {t0.strftime('%H:%M')}-{t1.strftime('%H:%M')}"
    else:   # lab/field: dates would identify the test day, so give weekday and time only
        when = f"{dow}, {t0.strftime('%H:%M')}-{t1.strftime('%H:%M')}"
    return when


# ============================================================================ evidence (templated explanations)
def evidence(w, ref, cols, S, scales, kind):
    """Points whose window mean deviates from the reference by >= threshold (x2 for profile references)."""
    out = []
    mult = 1.0 if kind == "counterfactual" else 2.0
    for c in cols:
        if c not in ref or c in (S.get("oa"), "OA_TEMP", "OA_TEMP_WB", "RTU_OA_TEMP", "FCU_OAT"):
            continue
        x, r = w[c].to_numpy(float), ref[c].to_numpy(float)
        ok = ~np.isnan(x) & ~np.isnan(r)
        if ok.sum() < max(3, 0.5 * len(x)):
            continue
        unit = S["points"][c][0]
        th = delta_threshold(unit, scales.get(c, 1.0)) * mult
        dm = float(np.mean(np.abs(x[ok] - r[ok])))
        if dm >= th:
            out.append(dict(point=c, unit=unit, mean=float(np.mean(x[ok])), ref_mean=float(np.mean(r[ok])),
                            mean_abs_dev=dm, max_abs_dev=float(np.max(np.abs(x[ok] - r[ok]))), score=dm / th))
    out.sort(key=lambda e: -e["score"])
    return out


def ev_text(evs, S, k=5):
    lines = []
    for e in evs[:k]:
        u = e["unit"]
        d = e["mean"] - e["ref_mean"]
        us = "" if u in (FR, "mode") else f" {u}"
        lines.append(f"- {e['point']} ({S['points'][e['point']][1]}): mean {fmt(e['mean'], u)} vs "
                     f"{fmt(e['ref_mean'], u)}{us} ({'+' if d >= 0 else ''}{fmt(d, u)}; mean absolute "
                     f"difference {fmt(e['mean_abs_dev'], u)}, max {fmt(e['max_abs_dev'], u)})")
    return "\n".join(lines)


def pair_checks(w, cols, S):
    """Setpoint tracking and command-vs-feedback agreement, computed from the window itself."""
    out = []
    for a, b in S.get("sp_pairs", []):
        if a in cols and b in cols:
            e = (w[a] - w[b]).abs()
            u = S["points"][a][0]
            out.append(f"{a} vs setpoint {b}: mean absolute error {fmt(float(e.mean()), u)} {u} "
                       f"(max {fmt(float(e.max()), u)})")
    for a, b in S.get("cmd_pairs", []):
        if a in cols and b in cols:
            e = (w[a] - w[b]).abs()
            out.append(f"{b} vs command {a}: mean absolute mismatch {float(e.mean()):.2f} (max {float(e.max()):.2f}); "
                       f"{b} range {float(w[b].min()):.2f}-{float(w[b].max()):.2f}, {a} range "
                       f"{float(w[a].min()):.2f}-{float(w[a].max()):.2f}")
    band = S.get("band")
    if band and all(c in cols for c in band):
        t, lo, hi = band
        inside = ((w[t] >= w[lo] - 0.5) & (w[t] <= w[hi] + 0.5)).mean()
        out.append(f"{t} within the {lo}-{hi} band for {100 * inside:.0f} % of the window")
    return out


REF_TEXT = {"counterfactual": "the fault-free simulation at the same timestamps (same weather and schedule)",
            "profile": ("the median fault-free day of the same unit in the same {group}, at the same times of day "
                        "(different weather, so differences are approximate)")}


# ============================================================================ task generation
INTROS = ["You are the chief engineer reviewing building automation system (BAS) trend data.",
          "As the building's chief engineer, review the following BAS trend log.",
          "You are troubleshooting HVAC equipment from BAS trend data.",
          "A technician exported this trend log from the BAS and asked for your review."]


def h32(*a):
    return int(hashlib.md5("|".join(map(str, a)).encode()).hexdigest()[:8], 16)


class SystemGen:
    def __init__(self, sid, conds, root, split, rng):
        self.S = SYS[sid]
        self.sid = sid
        self.conds = conds
        self.store = Store(root)
        self.split = split
        self.rng = rng
        self.ff = [c for c in conds if c.fault == "normal"]
        self.fault_list = [f for f in self.S["faults"] if f not in self.S.get("drop_faults", [])]
        self.scales = {}
        if self.ff:
            d = self.store.load(self.ff[0])
            for c in self.S["points"]:
                if c in d:
                    self.scales[c] = float(np.nanpercentile(np.abs(d[c].to_numpy(float)), 95)) if d[c].notna().any() else 1.0
        self.profiles = {}

    # ---- columns
    def columns(self, d, key):
        S = self.S
        r = random.Random(key)
        cols = [c for c in S["core"] if c in d]
        opt = [c for c in S["optional"] if c in d]
        if S.get("zone_pool"):
            z = r.choice(S["zones"])
            opt = [p.format(z=z) for p in S["zone_pool"] if p.format(z=z) in d] + opt
            cols += opt[:3]
            opt = opt[3:]
        r.shuffle(opt)
        cols += opt[: S.get("n_opt", 2)]
        return [c for c in cols if d[c].notna().mean() > 0.5]

    # ---- reference
    def match_ff(self, cond, seg, cols):
        """Fault-free 5-min segment of the same unit (same group, same split) starting at the same time of day
        with the closest mean outdoor air temperature. Returns (|dOA|, segment, condition) or None."""
        S = self.S
        oa = S.get("oa")
        ffs = [c for c in self.ff if c.group == cond.group and c.cid != cond.cid]
        n, t0 = len(seg), seg.index[0]
        span = seg.index[-1] - seg.index[0] + pd.Timedelta(minutes=10)
        target = float(seg[oa].mean()) if oa in seg else None
        best = None
        for c in ffs:
            d = self.store.load(c)
            key = (c.cid, self.split)
            if key not in self.profiles:
                self.profiles[key] = (split_mask(c, d.index, self.split), block_id(c, d.index), operating_mask(S, d))
            m, blk, op = self.profiles[key]
            idx = d.index
            for i0 in np.flatnonzero((idx.hour == t0.hour) & (idx.minute == t0.minute) & m):
                i1 = i0 + n
                if i1 > len(d) or not m[i0:i1].all() or blk[i0] != blk[i1 - 1]:
                    continue
                s2 = d.iloc[i0:i1]
                if s2.index[-1] - s2.index[0] > span or op[i0:i1].mean() < S["operating"][1]:
                    continue
                if not all(col in s2 for col in cols):
                    continue
                dt = abs(float(s2[oa].mean()) - target) if target is not None and oa in s2 else 0.0
                if best is None or dt < best[0]:
                    best = (dt, s2, c)
        return best

    def reference(self, cond, w, seg, cols, res):
        S = self.S
        if S["ref"] == "counterfactual":
            ff = self.store.load(self.ff[0])
            return ff.reindex(w.index), REF_TEXT["counterfactual"], self.ff[0]
        best = self.match_ff(cond, seg, cols)
        tol = 5.0 if S["tunit"] == F else 2.8
        if not best or best[0] > tol:
            return None, "", None
        ref = agg(best[1][cols], res)
        ref.index = w.index[: len(ref)]
        u = S["tunit"]
        txt = (f"a fault-free day of the same unit{' (same ' + S['group_word'] + ')' if S.get('group_word') else ''} "
               f"at the same times of day with similar outdoor air temperature (window means differ by "
               f"{best[0]:.1f} {u}); weather and loads still differ, so these differences are approximate")
        return ref, txt, best[2]

    # ---- windows
    def sample_window(self, cond, rng, hours_choices=(2, 3, 4, 6, 8, 12), budget=3600, short=False, need_obs=True,
                      at=None):
        S = self.S
        d = self.store.load(cond)
        if len(d) < 30:
            return None
        mask = split_mask(cond, d.index, self.split)
        if not mask.any():
            return None
        blk = block_id(cond, d.index)
        op = operating_mask(S, d)
        for _ in range(60):
            hours = rng.choice(hours_choices if not short else (2, 3, 4))
            res = rng.choice([r for r in (5, 10, 15) if hours * 60 / r <= 48 and hours * 60 / r >= 8] or [15])
            n5 = hours * 12
            if at is not None:
                i0 = at
            else:
                cand = np.flatnonzero(mask)
                if len(cand) < n5:
                    return None
                i0 = int(cand[rng.randrange(len(cand))])
            i1 = i0 + n5
            if i1 > len(d):
                if at is not None:
                    return None
                continue
            seg = d.iloc[i0:i1]
            if (seg.index[-1] - seg.index[0]) > pd.Timedelta(minutes=5 * n5 + 10):   # gap in the record
                if at is not None:
                    return None
                continue
            if not mask[i0:i1].all() or len(set(blk[i0:i1])) > 1:
                if at is not None:
                    return None
                continue
            if op[i0:i1].mean() < S["operating"][1]:
                if at is not None:
                    return None
                continue
            key = h32(cond.cid, i0, hours)
            cols = self.columns(seg, key)
            w = agg(seg[cols], res)
            rowlen = sum(len(fmt(float(np.nanmedian(w[c])) if w[c].notna().any() else 0, S["points"][c][0])) + 1
                         for c in cols) + 6
            if rowlen * len(w) > budget:
                continue
            ref, rtxt, refc = self.reference(cond, w, seg, cols, res)
            evs = evidence(w, ref, cols, S, self.scales, S["ref"]) if ref is not None else []
            if need_obs and S["ref"] == "counterfactual" and cond.fault != "normal" and not evs:
                if at is not None:
                    return None
                continue
            return dict(i0=i0, hours=hours, res=res, w=w, cols=cols, ref=ref, rtxt=rtxt, evs=evs, seg=seg, refc=refc)
        return None

    # ---- prompt pieces
    def describe(self, cond, win, label="Trend window"):
        S = self.S
        table, cst, var, const = render_table(win["w"], win["cols"], S, win["res"])
        when = window_header(cond, win["w"], win["res"], S)
        parts = [f"{label} ({win['res']}-minute averages, {when}):"]
        if cst:
            parts.append(f"Constant during the window: {cst}")
        parts.append(table)
        return "\n".join(parts), var + const

    def options(self, rng, include_normal=True, faults=None):
        names = [self.S["faults"][f] for f in (faults or self.fault_list)]
        if include_normal:
            names.append("Normal operation (no fault)")
        rng.shuffle(names)
        return names

    def base_record(self, cond, ttype, win, extra=None):
        S = self.S
        rec = dict(layer="L4", source="lbnl_fdd", split=self.split, task_type=ttype, system=self.sid,
                   system_family=S["family"], dataset=S["dataset"], data_origin=cond.origin,
                   condition_id=f"{self.sid}/{cond.cid}", source_file=cond.file + (f"#{cond.day}" if cond.day else ""),
                   fault=dict(id=cond.fault, name=S["faults"].get(cond.fault, "Normal operation (no fault)"),
                              intensity=cond.intensity or None,
                              intensity_value=None if math.isnan(cond.ivalue) else cond.ivalue,
                              is_fault=cond.fault != "normal"),
                   label_set=[S["faults"][f] for f in self.fault_list] + ["Normal operation (no fault)"],
                   window=dict(start=str(win["w"].index[0]), hours=win["hours"], resolution_min=win["res"],
                               points=win["cols"]),
                   reference=S["ref"], taxonomy=TAXONOMY, license=LICENSE, attribution=S["attribution"])
        if extra:
            rec.update(extra)
        if self.split == "test":
            rec["canary"] = CANARY
        return rec

    def header(self, rng, cols):
        S = self.S
        return (f"{rng.choice(INTROS)}\n\nSystem: {S['desc']}\n\nPoints (dataset point names):\n{legend(cols, S)}\n")

    # ---- task: diagnose
    def t_diagnose(self, cond, rng):
        win = self.sample_window(cond, rng)
        if not win:
            return None
        S = self.S
        opts = self.options(rng)
        letters = [chr(65 + i) for i in range(len(opts))]
        body, shown = self.describe(cond, win)
        q = rng.choice(["Is this system operating normally? If not, what is the most likely fault? Choose one "
                        "option and explain which signals support your answer.",
                        "Diagnose this system: is it operating normally, and if not, which fault is most likely? "
                        "Pick one option and justify it from the data.",
                        "Based on the trend data, is there a fault? Select the most likely option and explain."])
        prompt = (self.header(rng, win["cols"]) + "\n" + body + "\n\nQuestion: " + q + "\n\nOptions:\n" +
                  "\n".join(f"{l}) {o}" for l, o in zip(letters, opts)))
        truth = S["faults"].get(cond.fault, "Normal operation (no fault)")
        key = letters[opts.index(truth)]
        expl = []
        if cond.fault != "normal":
            expl.append(f"Labelled condition: {truth}" + (f" ({cond.intensity})." if cond.intensity else "."))
            if win["evs"]:
                expl.append(f"Deviations from {win['rtxt']}:\n" + ev_text(win["evs"], S))
        else:
            expl.append("Labelled condition: fault-free operation.")
            if S["ref"] == "profile" and win["evs"]:
                expl.append(f"Differences from {win['rtxt']} (weather-driven, not a fault):\n" + ev_text(win["evs"], S, 3))
        pc = pair_checks(win["w"], win["cols"], S)
        if pc:
            expl.append("Checks in this window:\n" + "\n".join("- " + p for p in pc))
        answer = f"Answer: {key}) {truth}\n\n" + "\n\n".join(expl)
        return self.base_record(cond, "diagnose", win, dict(
            prompt=prompt, answer=answer, answer_key=key, options=opts,
            evidence=win["evs"][:5], checks=pc))

    # ---- task: evidence points
    def t_evidence(self, cond, rng):
        if cond.fault == "normal":
            return None
        win = self.sample_window(cond, rng)
        if not win or len(win["evs"]) == 0:
            return None
        S = self.S
        body, shown = self.describe(cond, win)
        name = S["faults"][cond.fault]
        q = (f"The unit has a confirmed fault: {name}" + (f" ({cond.intensity})" if cond.intensity else "") +
             ". Which points in this window show the fault, and how do they differ from what fault-free "
             "operation would look like? List the points in order of how strongly they deviate.")
        prompt = self.header(rng, win["cols"]) + "\n" + body + "\n\nQuestion: " + q
        pts = [e["point"] for e in win["evs"][:5]]
        answer = (f"Supporting points: {', '.join(pts)}\n\nCompared with {win['rtxt']}:\n" + ev_text(win["evs"], S))
        pc = pair_checks(win["w"], win["cols"], S)
        if pc:
            answer += "\n\nChecks in this window:\n" + "\n".join("- " + p for p in pc)
        return self.base_record(cond, "evidence", win, dict(prompt=prompt, answer=answer, answer_key=pts,
                                                            evidence=win["evs"][:5], checks=pc))

    # ---- task: compare fault-free vs faulted
    def t_compare(self, cond, rng):
        if cond.fault == "normal" or not self.ff:
            return None
        S = self.S
        win = self.sample_window(cond, rng, short=True, budget=1700)
        if not win:
            return None
        if S["ref"] == "counterfactual":
            ffc = self.ff[0]
            ffd = self.store.load(ffc)
            seg = ffd.reindex(win["seg"].index)
            if seg[win["cols"]].isna().mean().mean() > 0.2:
                return None
            wff = agg(seg[win["cols"]], win["res"])
            same = "Both windows cover the same period with the same weather and schedule."
        else:
            # a fault-free day of the same unit at the same time of day with similar outdoor temperature
            if win["ref"] is None:
                return None
            wff = win["ref"]
            ffc = win["refc"]
            same = "The two windows are from different days at the same times of day with similar outdoor temperature."
        evs = evidence(win["w"], wff, win["cols"], S, self.scales, S["ref"])
        if S["ref"] == "counterfactual" and not evs:
            return None
        fault_first = rng.random() < 0.5
        wa, wb = (win["w"], wff) if fault_first else (wff, win["w"])
        A = dict(win, w=wa)
        B = dict(win, w=wb)
        ta, _ = self.describe(cond, A, label="Unit A")
        tb, _ = self.describe(cond, B, label="Unit B")
        opts = self.options(rng, include_normal=False)
        letters = [chr(65 + i) for i in range(len(opts))]
        q = ("Two identical units were trended over the same hours. " + same + " One unit is operating "
             "fault-free and the other has a fault. Which unit is faulted, and which fault is most likely? "
             "Explain using the differences between the two units.\n\nFault options:\n" +
             "\n".join(f"{l}) {o}" for l, o in zip(letters, opts)))
        prompt = self.header(rng, win["cols"]) + "\n" + ta + "\n\n" + tb + "\n\nQuestion: " + q
        faulted = "A" if fault_first else "B"
        name = S["faults"][cond.fault]
        key = letters[opts.index(name)]
        # evidence is always faulted minus fault-free
        answer = (f"Faulted unit: {faulted}. Fault: {key}) {name}" + (f" ({cond.intensity})" if cond.intensity else "") +
                  f".\n\nUnit {faulted} vs the fault-free unit:\n" + (ev_text(evs, S) if evs else
                  "- no point differs by more than the threshold; the label comes from the dataset."))
        pc = pair_checks(win["w"], win["cols"], S)
        if pc:
            answer += f"\n\nChecks on unit {faulted}:\n" + "\n".join("- " + p for p in pc)
        return self.base_record(cond, "compare", win, dict(
            prompt=prompt, answer=answer, answer_key=dict(faulted_unit=faulted, fault=key), options=opts,
            evidence=evs[:5], reference_condition=f"{self.sid}/{ffc.cid}"))

    # ---- task: intensity
    def t_intensity(self, cond, rng, all_conds):
        if cond.fault == "normal" or not cond.intensity:
            return None
        same = sorted({(c.ivalue, c.intensity) for c in all_conds if c.fault == cond.fault and c.intensity})
        if len(same) < 2:
            return None
        win = self.sample_window(cond, rng)
        if not win:
            return None
        S = self.S
        opts = [lab for _, lab in same]
        letters = [chr(65 + i) for i in range(len(opts))]
        body, shown = self.describe(cond, win)
        name = S["faults"][cond.fault]
        q = (f"The unit has a confirmed fault: {name}. Based on the data, which fault intensity is most likely?\n\n"
             "Options:\n" + "\n".join(f"{l}) {o}" for l, o in zip(letters, opts)))
        prompt = self.header(rng, win["cols"]) + "\n" + body + "\n\nQuestion: " + q
        key = letters[opts.index(cond.intensity)]
        answer = f"Answer: {key}) {cond.intensity}"
        if win["evs"]:
            answer += f"\n\nDeviations from {win['rtxt']}:\n" + ev_text(win["evs"], S)
        pc = pair_checks(win["w"], win["cols"], S)
        if pc:
            answer += "\n\nChecks in this window:\n" + "\n".join("- " + p for p in pc)
        return self.base_record(cond, "intensity", win, dict(prompt=prompt, answer=answer, answer_key=key,
                                                             options=opts, evidence=win["evs"][:5]))


def gen_system(args):
    sid, conds, root, split, per_cond, ff_share, seed = args
    rng = random.Random(h32(seed, sid, split))
    g = SystemGen(sid, conds, root, split, rng)
    mine = [c for c in conds if c.split == split or c.split in ("time", "halfday")]
    out = []
    n_fault_conds = max(1, sum(1 for c in mine if c.fault != "normal"))
    ff_conds = [c for c in mine if c.fault == "normal"]
    for c in sorted(mine, key=lambda c: c.cid):
        r = random.Random(h32(seed, sid, c.cid, split))
        if c.fault == "normal":
            # normal windows: ~ff_share of the diagnose tasks of the system
            n_diag = int(round(ff_share / (1 - ff_share) * per_cond * 0.45 * n_fault_conds / max(1, len(ff_conds))))
            plan = [("diagnose", n_diag)]
        else:
            plan = [("diagnose", int(round(per_cond * 0.45))), ("evidence", int(round(per_cond * 0.2))),
                    ("compare", int(round(per_cond * 0.2))), ("intensity", int(round(per_cond * 0.15)))]
        for ttype, n in plan:
            got, tries, seen = 0, 0, set()
            while got < n and tries < n * 4 + 4:
                tries += 1
                if ttype == "diagnose":
                    rec = g.t_diagnose(c, r)
                elif ttype == "evidence":
                    rec = g.t_evidence(c, r)
                elif ttype == "compare":
                    rec = g.t_compare(c, r)
                else:
                    rec = g.t_intensity(c, r, conds)
                if rec is None:
                    if ttype == "intensity" and (not c.intensity):
                        break
                    continue
                k = (rec["window"]["start"], rec["window"]["hours"])
                if k in seen or len(rec["prompt"]) > MAX_PROMPT:
                    continue
                seen.add(k)
                rec["id"] = f"chief-l4-fdd-{split}-{sid}-{h32(c.cid, ttype, k):08x}"
                out.append(rec)
                got += 1
    print(f"{sid} {split}: {len(out)} records", file=sys.stderr, flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="data/chief/raw/fdd")
    ap.add_argument("--out", required=True, help="output directory (fdd_train.jsonl, fdd_test.jsonl)")
    ap.add_argument("--train-per-system", type=int, default=1500)
    ap.add_argument("--test-per-system", type=int, default=120)
    ap.add_argument("--max-per-cond", type=int, default=60)
    ap.add_argument("--ff-share", type=float, default=0.2, help="share of 'normal' among diagnose tasks")
    ap.add_argument("--systems", nargs="*", default=None)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--seed", default="chief-fdd-v1")
    ap.add_argument("--list", action="store_true", help="print the condition table and exit")
    a = ap.parse_args()
    conds = conditions(a.root)
    if a.systems:
        conds = [c for c in conds if c.system in a.systems]
    by = defaultdict(list)
    for c in conds:
        by[c.system].append(c)
    if a.list:
        for sid, cs in by.items():
            print(sid, Counter(c.split for c in cs), Counter(c.fault for c in cs))
        return
    jobs = []
    for split, tot in [("train", a.train_per_system), ("test", a.test_per_system)]:
        for sid, cs in by.items():
            n = sum(1 for c in cs if c.fault != "normal" and (c.split == split or c.split in ("time", "halfday")))
            cap = SYS[sid].get("max_per_cond", a.max_per_cond) if split == "train" else SYS[sid].get("max_per_cond_test", 20)
            per = max(4, min(cap, math.ceil(tot * 0.8 / max(1, n))))
            jobs.append((sid, cs, a.root, split, per, a.ff_share, a.seed))
    os.makedirs(a.out, exist_ok=True)
    res = defaultdict(list)
    with ProcessPoolExecutor(a.workers) as ex:
        for job, recs in zip(jobs, ex.map(gen_system, jobs)):
            res[job[3]] += recs
    # Faulted conditions that reach the test split (time-split files) are removed from train entirely: a model
    # must not see other windows of the same fault run. Fault-free time-split runs stay in both (the normal
    # class needs training data); test items carry `condition_seen_in_train` so both subsets can be reported.
    test_conds = {r["condition_id"] for r in res.get("test", [])}
    res["train"] = [r for r in res.get("train", [])
                    if not (r["condition_id"] in test_conds and r["fault"].get("is_fault"))]
    train_conds = {r["condition_id"] for r in res["train"]}
    for r in res.get("test", []):
        r["condition_seen_in_train"] = r["condition_id"] in train_conds
    for split, recs in res.items():
        recs.sort(key=lambda r: r["id"])
        path = os.path.join(a.out, f"fdd_{split}.jsonl")
        with open(path, "w") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(path, len(recs), Counter(r["system"] for r in recs), Counter(r["task_type"] for r in recs),
              Counter(r["data_origin"] for r in recs), file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
