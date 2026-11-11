"""L3: engineering calculations a building operator does, with exact answers computed by code.

    python -m chief.gen.calc --n 20000 --out data/chief/gen/calc.jsonl

Each record: {id, family, taxonomy, units, difficulty, question, answer, unit, tol_rel, solution, inputs}.
`answer` is checked by code, so the records serve both SFT (question -> worked solution) and RL with
verifiable rewards (parse the final number, compare within tol_rel). Phrasings vary and come with an
operational context, so the model learns *when* a calculation matters, not only the formula.
Physics: PsychroLib (ASHRAE Handbook formulations, MIT licence) and CoolProp; the rest is basic engineering.
"""
from __future__ import annotations

import argparse
import json
import math
import random

import psychrolib as psy

psy.SetUnitSystem(psy.SI)
P_ATM = 101325.0

FAMILIES = {}


def family(name, taxonomy, difficulty=1):
    def deco(f):
        FAMILIES[name] = (f, taxonomy, difficulty)
        return f
    return deco


def r(x, n=2):
    return round(x, n)


def pick(rng, *opts):
    return opts[rng.randrange(len(opts))]


# ----------------------------------------------------------------- psychrometrics (T1, T6, T7)
@family("psy_humidity_ratio", ["T1", "T6"])
def psy_w(rng, ip):
    t = rng.uniform(15, 35); rh = rng.uniform(0.2, 0.9)
    w = psy.GetHumRatioFromRelHum(t, rh, P_ATM)
    ctx = pick(rng, "A zone humidity complaint came in.", "You are checking a return-air sensor.",
               "During rounds you read the space conditions.")
    if ip:
        tf = t * 1.8 + 32
        q = f"{ctx} The space is at {tf:.1f} °F dry bulb and {rh*100:.0f} % relative humidity at sea level. What is the humidity ratio in grains of moisture per pound of dry air?"
        ans, unit = w * 7000, "gr/lb"
        sol = (f"Convert to SI: {tf:.1f} °F = {t:.2f} °C. Saturation vapour pressure at {t:.2f} °C: "
               f"{psy.GetSatVapPres(t):.0f} Pa. Partial pressure = RH × p_ws = {rh*psy.GetSatVapPres(t):.0f} Pa. "
               f"W = 0.621945 × p_w / (p − p_w) = {w:.5f} lb/lb. × 7000 gr/lb = {ans:.1f} gr/lb.")
    else:
        q = f"{ctx} The space is at {t:.1f} °C and {rh*100:.0f} % RH at standard pressure (101.325 kPa). What is the humidity ratio in g/kg dry air?"
        ans, unit = w * 1000, "g/kg"
        sol = (f"p_ws({t:.1f} °C) = {psy.GetSatVapPres(t):.0f} Pa; p_w = RH × p_ws = {rh*psy.GetSatVapPres(t):.0f} Pa; "
               f"W = 0.621945 p_w/(p − p_w) = {w:.5f} kg/kg = {ans:.2f} g/kg.")
    return q, ans, unit, 0.02, sol, dict(t_c=t, rh=rh)


@family("psy_dew_point", ["T1", "T6"])
def psy_dp(rng, ip):
    t = rng.uniform(18, 35); rh = rng.uniform(0.25, 0.9)
    dp = psy.GetTDewPointFromRelHum(t, rh)
    surf = dp + rng.uniform(-4, 4)
    cond = surf < dp
    if ip:
        q = (f"Chilled-water pipes in a mechanical room have a surface temperature of {surf*1.8+32:.1f} °F. The room air is "
             f"{t*1.8+32:.1f} °F at {rh*100:.0f} % RH. What is the room dew point in °F (and will the pipes sweat)?")
        ans, unit = dp * 1.8 + 32, "°F"
        sol = (f"Dew point from T = {t:.2f} °C and RH = {rh:.2f}: {dp:.2f} °C = {ans:.1f} °F. The pipe surface "
               f"({surf*1.8+32:.1f} °F) is {'below' if cond else 'above'} the dew point, so condensation "
               f"{'will form: insulate the pipe or dehumidify the room' if cond else 'will not form'}.")
    else:
        q = (f"Chilled-water pipes have a surface temperature of {surf:.1f} °C. Room air is {t:.1f} °C at {rh*100:.0f} % RH. "
             f"What is the dew point (°C), and will the pipes sweat?")
        ans, unit = dp, "°C"
        sol = (f"Dew point = {dp:.2f} °C. The surface ({surf:.1f} °C) is {'below' if cond else 'above'} it, so "
               f"{'condensation forms' if cond else 'no condensation'}.")
    return q, ans, unit, 0.03 if not ip else 0.015, sol, dict(t_c=t, rh=rh, surf_c=surf)


@family("mixed_air_temp", ["T1", "T2"])
def mixed_air(rng, ip):
    toa = rng.uniform(-10, 38); tra = rng.uniform(21, 26); f = rng.uniform(0.1, 0.6)
    tma = f * toa + (1 - f) * tra
    if ip:
        q = (f"An AHU runs with {f*100:.0f} % outdoor air by mass. Outdoor air is {toa*1.8+32:.1f} °F and return air is "
             f"{tra*1.8+32:.1f} °F. What should the mixed-air temperature be (°F)? (Useful to check whether the mixed-air sensor is reading correctly.)")
        ans, unit = tma * 1.8 + 32, "°F"
    else:
        q = (f"An AHU runs with {f*100:.0f} % outdoor air by mass. OAT = {toa:.1f} °C, RAT = {tra:.1f} °C. "
             f"What mixed-air temperature (°C) do you expect? (Use it to check the MAT sensor.)")
        ans, unit = tma, "°C"
    sol = (f"Energy balance with equal specific heats: T_ma = x·T_oa + (1 − x)·T_ra = {f:.2f}×{toa:.2f} + {1-f:.2f}×{tra:.2f} "
           f"= {tma:.2f} °C" + (f" = {ans:.1f} °F." if ip else ".") +
           " If the MAT sensor differs by more than ~2 K, suspect sensor error, damper leakage or stratification.")
    return q, ans, unit, 0.02 if ip else 0.03, sol, dict(toa=toa, tra=tra, oa_frac=f)


@family("oa_fraction_from_temps", ["T2", "T5"], 2)
def oa_frac(rng, ip):
    toa = rng.uniform(-5, 10); tra = rng.uniform(21, 25); f = rng.uniform(0.15, 0.7)
    tma = f * toa + (1 - f) * tra
    cv = (lambda c: c * 1.8 + 32) if ip else (lambda c: c)
    u = "°F" if ip else "°C"
    q = (f"Trend data from an AHU in winter: outdoor air {cv(toa):.1f} {u}, return air {cv(tra):.1f} {u}, mixed air {cv(tma):.1f} {u}. "
         f"What fraction of outdoor air is the unit actually bringing in (%)?")
    ans = f * 100
    sol = (f"x_oa = (T_ra − T_ma)/(T_ra − T_oa) = ({cv(tra):.2f} − {cv(tma):.2f})/({cv(tra):.2f} − {cv(toa):.2f}) = {f:.3f} → {ans:.1f} %. "
           "Compare with the damper command and the minimum outdoor-air requirement; the method is unreliable when "
           "T_ra − T_oa is small (< ~5 K).")
    return q, ans, "%", 0.03, sol, dict(toa=toa, tra=tra, tma=tma)


@family("coil_load_air_side", ["T1", "T7"], 2)
def coil_load(rng, ip):
    t1 = rng.uniform(24, 32); rh1 = rng.uniform(0.4, 0.65); t2 = rng.uniform(11, 15); rh2 = rng.uniform(0.85, 0.97)
    w1 = psy.GetHumRatioFromRelHum(t1, rh1, P_ATM); w2 = min(psy.GetHumRatioFromRelHum(t2, rh2, P_ATM), w1)
    h1 = psy.GetMoistAirEnthalpy(t1, w1); h2 = psy.GetMoistAirEnthalpy(t2, w2)
    vflow = rng.uniform(2, 20)                     # m3/s
    mda = vflow / psy.GetMoistAirVolume(t1, w1, P_ATM)          # kg dry air / s
    q_kw = mda * (h1 - h2) / 1000
    if ip:
        cfm = vflow * 2118.88
        q = (f"A cooling coil handles {cfm:,.0f} cfm. Entering air: {t1*1.8+32:.1f} °F, {rh1*100:.0f} % RH; leaving air: "
             f"{t2*1.8+32:.1f} °F, {rh2*100:.0f} % RH (sea level). What is the total coil load in tons of refrigeration?")
        ans, unit = q_kw / 3.51685, "ton"
    else:
        q = (f"A cooling coil handles {vflow:.2f} m³/s of air. Entering: {t1:.1f} °C, {rh1*100:.0f} % RH; leaving: {t2:.1f} °C, "
             f"{rh2*100:.0f} % RH, at 101.325 kPa. What is the total coil load (kW)?")
        ans, unit = q_kw, "kW"
    sol = (f"Inlet: W1 = {w1:.5f}, h1 = {h1/1000:.2f} kJ/kg_da, specific volume {psy.GetMoistAirVolume(t1, w1, P_ATM):.3f} m³/kg_da. "
           f"Outlet: W2 = {w2:.5f}, h2 = {h2/1000:.2f} kJ/kg_da. Dry-air mass flow = {vflow:.2f}/{psy.GetMoistAirVolume(t1, w1, P_ATM):.3f} = {mda:.2f} kg/s. "
           f"Q = ṁ(h1 − h2) = {q_kw:.1f} kW" + (f" = {ans:.1f} tons (1 ton = 3.517 kW)." if ip else ".") +
           f" Latent share ≈ {100*(mda*2501*(w1-w2))/max(q_kw,1e-9):.0f} %.")
    return q, ans, unit, 0.03, sol, dict(t1=t1, rh1=rh1, t2=t2, rh2=rh2, v_m3s=vflow)


@family("economizer_decision", ["T2", "T7"], 2)
def econ(rng, ip):
    toa = rng.uniform(12, 30); rh_oa = rng.uniform(0.2, 0.95); tra = rng.uniform(22, 25); rh_ra = rng.uniform(0.35, 0.55)
    h_oa = psy.GetMoistAirEnthalpy(toa, psy.GetHumRatioFromRelHum(toa, rh_oa, P_ATM)) / 1000
    h_ra = psy.GetMoistAirEnthalpy(tra, psy.GetHumRatioFromRelHum(tra, rh_ra, P_ATM)) / 1000
    use = h_oa < h_ra
    cv = (lambda c: c * 1.8 + 32) if ip else (lambda c: c)
    u = "°F" if ip else "°C"
    q = (f"Cooling mode, differential-enthalpy economizer. Outdoor air: {cv(toa):.1f} {u}, {rh_oa*100:.0f} % RH. Return air: "
         f"{cv(tra):.1f} {u}, {rh_ra*100:.0f} % RH. What is the outdoor-air enthalpy minus return-air enthalpy (kJ/kg), "
         f"and should the economizer be enabled?")
    ans = h_oa - h_ra
    sol = (f"h_oa = {h_oa:.1f} kJ/kg_da, h_ra = {h_ra:.1f} kJ/kg_da, difference = {ans:.1f} kJ/kg. "
           f"{'Outdoor air has lower enthalpy: enable the economizer (more outdoor air reduces coil load).' if use else 'Outdoor air has higher enthalpy: keep minimum outdoor air.'}"
           + (" Note the dry-bulb alone would suggest otherwise." if (toa < tra) != use else ""))
    return q, ans, "kJ/kg", 0.05, sol, dict(toa=toa, rh_oa=rh_oa, tra=tra, rh_ra=rh_ra)


# ----------------------------------------------------------------- hydronics / plant (T1, T7)
@family("chw_load_from_flow", ["T1", "T7"])
def chw_load(rng, ip):
    gpm = rng.uniform(200, 3000); dtf = rng.uniform(6, 16)
    tons = gpm * dtf / 24.0                       # 500*gpm*dT/12000
    if ip:
        q = (f"The chilled-water plant shows a flow of {gpm:,.0f} gpm, supply {44 + rng.uniform(-2,2):.1f} °F and a ΔT of {dtf:.1f} °F. "
             f"What is the cooling load in tons?")
        ans, unit = tons, "ton"
        sol = f"Q (Btu/h) = 500 × gpm × ΔT = 500 × {gpm:,.0f} × {dtf:.1f} = {500*gpm*dtf:,.0f} Btu/h; ÷ 12,000 = {tons:.1f} tons."
    else:
        lps = gpm * 0.0630902; dtk = dtf / 1.8
        kw = lps * 4.186 * dtk * 0.9997
        q = f"Chilled-water flow is {lps:.1f} L/s with a ΔT of {dtk:.2f} K. What is the cooling load (kW)?"
        ans, unit = kw, "kW"
        sol = f"Q = ṁ c_p ΔT ≈ {lps:.1f} kg/s × 4.186 kJ/kg·K × {dtk:.2f} K = {kw:.0f} kW."
    return q, ans, unit, 0.02, sol, dict(gpm=gpm, dt_f=dtf)


@family("chiller_kw_per_ton", ["T1", "T7"])
def kw_ton(rng, ip):
    tons = rng.uniform(150, 1500); kpt = rng.uniform(0.45, 0.95); kw = tons * kpt
    if ip:
        q = (f"A chiller is producing {tons:.0f} tons while drawing {kw:.0f} kW. What is its efficiency in kW/ton, and the COP?")
        ans, unit = kpt, "kW/ton"
        sol = f"kW/ton = {kw:.0f}/{tons:.0f} = {kpt:.3f}. COP = 3.517/(kW/ton) = {3.517/kpt:.2f}."
    else:
        qkw = tons * 3.517
        q = f"A chiller delivers {qkw:.0f} kW of cooling and draws {kw:.0f} kW electric. What is its COP?"
        ans, unit = qkw / kw, "-"
        sol = f"COP = Q_evap/P = {qkw:.0f}/{kw:.0f} = {ans:.2f} (equivalent to {kpt:.3f} kW/ton)."
    return q, ans, unit, 0.01, sol, dict(tons=tons, kw=kw)


@family("pump_affinity", ["T1", "T7"])
def pump_aff(rng, ip):
    n1 = 100.0; n2 = rng.uniform(50, 95); p1 = rng.uniform(10, 150); exp = 3
    p2 = p1 * (n2 / n1) ** exp
    kind = pick(rng, "pump", "fan")
    unit = "hp" if ip else "kW"
    p1d = p1 * (1.341 if ip else 1)
    q = (f"A {kind} draws {p1d:.1f} {unit} at full speed. The VFD is turned down to {n2:.0f} % speed. "
         f"Using the affinity laws (no static head), what power do you expect?")
    ans = p1d * (n2 / 100) ** 3
    sol = (f"P2 = P1 × (N2/N1)³ = {p1d:.1f} × ({n2/100:.2f})³ = {ans:.2f} {unit}. Flow scales with N ({n2:.0f} %), "
           f"head/pressure with N² ({(n2/100)**2*100:.0f} %). Real systems with static head or a fixed pressure setpoint save less.")
    return q, ans, unit, 0.01, sol, dict(p1=p1d, speed=n2)


@family("pump_power", ["T1"], 2)
def pump_power(rng, ip):
    if ip:
        gpm = rng.uniform(100, 3000); head_ft = rng.uniform(30, 150); eff = rng.uniform(0.55, 0.85); meff = rng.uniform(0.88, 0.96)
        bhp = gpm * head_ft / (3960 * eff); kw = bhp * 0.746 / meff
        q = (f"A pump moves {gpm:,.0f} gpm of water against {head_ft:.0f} ft of head. Pump efficiency is {eff*100:.0f} % and motor "
             f"efficiency {meff*100:.0f} %. What is the electrical input (kW)?")
        sol = f"Brake hp = gpm × H / (3960 × η_p) = {gpm:,.0f} × {head_ft:.0f} / (3960 × {eff:.2f}) = {bhp:.2f} hp. kW = bhp × 0.746 / η_m = {kw:.2f} kW."
        ans = kw
    else:
        lps = rng.uniform(5, 200); head_kpa = rng.uniform(80, 450); eff = rng.uniform(0.55, 0.85); meff = rng.uniform(0.88, 0.96)
        kw = lps / 1000 * head_kpa / eff / meff
        q = (f"A pump moves {lps:.1f} L/s against {head_kpa:.0f} kPa. Pump efficiency {eff*100:.0f} %, motor efficiency "
             f"{meff*100:.0f} %. What is the electrical input (kW)?")
        sol = f"Hydraulic power = Q × Δp = {lps/1000:.4f} m³/s × {head_kpa:.0f} kPa = {lps/1000*head_kpa:.2f} kW; ÷ η_p ÷ η_m = {kw:.2f} kW."
        ans = kw
    return q, ans, "kW", 0.02, sol, {}


@family("tower_range_approach", ["T1", "T5"])
def tower(rng, ip):
    twb = rng.uniform(15, 27); appr = rng.uniform(2, 7); rng_k = rng.uniform(4, 7)
    tcws = twb + appr; tcwr = tcws + rng_k
    cv = (lambda c: c * 1.8 + 32) if ip else (lambda c: c)
    dk = 1.8 if ip else 1
    u = "°F" if ip else "°C"
    ask = pick(rng, "approach", "range")
    q = (f"Cooling tower readings: entering (hot) water {cv(tcwr):.1f} {u}, leaving (cold) water {cv(tcws):.1f} {u}, "
         f"ambient wet bulb {cv(twb):.1f} {u}. What is the tower {ask} ({'°F' if ip else 'K'})?")
    ans = (appr if ask == "approach" else rng_k) * dk
    sol = (f"Range = hot − cold water = {cv(tcwr):.1f} − {cv(tcws):.1f} = {rng_k*dk:.1f}; approach = cold water − wet bulb = "
           f"{cv(tcws):.1f} − {cv(twb):.1f} = {appr*dk:.1f}. An approach rising over time at similar load suggests fouled fill, "
           "poor water distribution or fan problems.")
    return q, ans, "°F" if ip else "K", 0.02, sol, dict(twb=twb, appr=appr, range=rng_k)


@family("tower_water_balance", ["T1", "T7", "T13"], 2)
def tower_water(rng, ip):
    tons = rng.uniform(200, 2000); hours = rng.choice([1, 8, 24]); coc = rng.uniform(2.5, 7); drift_frac = 0.0002
    # evaporation ~ heat rejected / latent heat; heat rejected ~ 1.25 x cooling load
    q_rej_kw = tons * 3.517 * 1.25
    evap_kg_s = q_rej_kw / 2400.0
    evap = evap_kg_s * 3600 * hours / 1000   # m3
    blow = evap / (coc - 1)
    makeup = evap + blow
    if ip:
        gal = 264.172
        q = (f"A cooling tower rejects heat for a {tons:.0f}-ton chiller load (assume heat rejected = 1.25 × cooling load, latent heat "
             f"2,400 kJ/kg, drift negligible) for {hours} h at {coc:.1f} cycles of concentration. How many gallons of make-up water are needed?")
        ans, unit = makeup * gal, "gal"
    else:
        q = (f"A cooling tower rejects the heat of a {tons*3.517:.0f} kW cooling load (heat rejected = 1.25 × load, latent heat "
             f"2,400 kJ/kg, drift negligible) for {hours} h at {coc:.1f} cycles of concentration. Make-up water (m³)?")
        ans, unit = makeup, "m³"
    sol = (f"Heat rejected = {q_rej_kw:.0f} kW. Evaporation = {q_rej_kw:.0f}/2400 = {evap_kg_s:.3f} kg/s → {evap:.2f} m³ in {hours} h. "
           f"Blowdown = E/(CoC − 1) = {blow:.2f} m³. Make-up = E + B = {makeup:.2f} m³" + (f" = {ans:,.0f} gal." if ip else ".") +
           " Raising cycles (with proper water treatment) cuts blowdown; evaporation is set by the load.")
    return q, ans, unit, 0.02, sol, dict(tons=tons, hours=hours, coc=coc)


@family("boiler_fuel", ["T1", "T7"])
def boiler(rng, ip):
    load_mbh = rng.uniform(500, 8000); eff = rng.uniform(0.78, 0.95); hours = rng.choice([1, 10, 24])
    if ip:
        therms = load_mbh * 1000 * hours / eff / 100000
        q = (f"A boiler serves an average heating load of {load_mbh:,.0f} MBH for {hours} h at {eff*100:.0f} % efficiency. "
             f"How many therms of natural gas does it burn?")
        ans, unit = therms, "therm"
        sol = f"Input = {load_mbh:,.0f} × 1000 Btu/h × {hours} h / {eff:.2f} = {load_mbh*1000*hours/eff:,.0f} Btu; ÷ 100,000 Btu/therm = {therms:.1f} therms."
    else:
        kw = load_mbh * 0.293071; kwh_gas = kw * hours / eff; m3 = kwh_gas / 10.55
        q = (f"A boiler meets {kw:.0f} kW of heating for {hours} h at {eff*100:.0f} % efficiency. How many m³ of natural gas "
             f"(10.55 kWh/m³) are burned?")
        ans, unit = m3, "m³"
        sol = f"Fuel energy = {kw:.0f} × {hours} / {eff:.2f} = {kwh_gas:,.0f} kWh; ÷ 10.55 = {m3:.1f} m³."
    return q, ans, unit, 0.01, sol, {}


# ----------------------------------------------------------------- air side (T1, T6)
@family("sensible_load_airflow", ["T1", "T6"])
def sensible(rng, ip):
    if ip:
        load = rng.uniform(5000, 200000); dt = rng.uniform(15, 22)
        cfm = load / (1.08 * dt)
        q = f"A zone has a sensible cooling load of {load:,.0f} Btu/h. With a {dt:.0f} °F supply-to-room temperature difference, what airflow (cfm) is needed?"
        ans, unit = cfm, "cfm"
        sol = f"cfm = Q_s / (1.08 × ΔT) = {load:,.0f} / (1.08 × {dt:.0f}) = {cfm:,.0f} cfm."
    else:
        load = rng.uniform(1.5, 60); dt = rng.uniform(8, 12)
        v = load / (1.2 * 1.006 * dt)
        q = f"A zone has a sensible load of {load:.1f} kW. With a supply ΔT of {dt:.1f} K, what airflow (m³/s) is needed (ρ = 1.2 kg/m³, c_p = 1.006 kJ/kg·K)?"
        ans, unit = v, "m³/s"
        sol = f"V = Q/(ρ c_p ΔT) = {load:.1f}/(1.2 × 1.006 × {dt:.1f}) = {v:.3f} m³/s."
    return q, ans, unit, 0.01, sol, {}


@family("co2_ventilation", ["T6"], 2)
def co2(rng, ip):
    people = rng.randint(10, 300); gen_lps = 0.0052 * rng.uniform(0.9, 1.2); cin = rng.uniform(800, 1400); cout = rng.uniform(400, 450)
    v_lps = people * gen_lps * 1e6 / (cin - cout)      # L/s
    if ip:
        cfm = v_lps * 2.11888
        q = (f"A meeting room with {people} occupants reaches a steady CO₂ level of {cin:.0f} ppm; outdoor CO₂ is {cout:.0f} ppm. Each person "
             f"exhales {gen_lps*2.11888:.4f} cfm of CO₂. Estimate the outdoor-air flow actually reaching the room (cfm).")
        ans, unit = cfm, "cfm"
    else:
        q = (f"A room with {people} people sits at a steady {cin:.0f} ppm CO₂; outdoor CO₂ is {cout:.0f} ppm. Each person generates "
             f"{gen_lps:.4f} L/s of CO₂. Estimate the outdoor-air flow (L/s).")
        ans, unit = v_lps, "L/s"
    sol = (f"Steady-state mass balance: V_oa = N·G / (C_in − C_out) = {people} × {gen_lps:.4f} L/s / ({cin:.0f} − {cout:.0f})×10⁻⁶ "
           f"= {v_lps:,.0f} L/s" + (f" = {ans:,.0f} cfm." if ip else ".") + " Per person: "
           f"{v_lps/people:.1f} L/s. Only valid at steady state with well-mixed air.")
    return q, ans, unit, 0.02, sol, dict(people=people, cin=cin, cout=cout)


@family("envelope_conduction", ["T1", "T7"], 2)
def envelope(rng, ip):
    layers = [("gypsum board", 0.0127, 0.16), ("mineral wool insulation", rng.uniform(0.05, 0.15), 0.04),
              ("concrete block", 0.2, rng.uniform(0.6, 1.1)), ("brick", 0.1, 0.72)]
    k = rng.randint(2, 4); sel = layers[:k]
    rsi = 0.12 + 0.04 + sum(t / kk for _, t, kk in sel)
    u = 1 / rsi; area = rng.uniform(50, 800); dt = rng.uniform(10, 35)
    qw = u * area * dt
    desc = ", ".join(f"{n} {t*1000:.0f} mm (k = {kk:.2f} W/m·K)" for n, t, kk in sel)
    q = (f"A wall of {area:.0f} m² is built of {desc}. Surface films: inside 0.12, outside 0.04 m²·K/W. "
         f"With a {dt:.0f} K indoor-outdoor difference, what is the conduction heat loss (W)?")
    sol = (f"R = 0.12 + 0.04 + " + " + ".join(f"{t:.4f}/{kk:.2f}" for _, t, kk in sel) + f" = {rsi:.3f} m²·K/W; U = {u:.3f} W/m²·K. "
           f"Q = U·A·ΔT = {u:.3f} × {area:.0f} × {dt:.0f} = {qw:,.0f} W.")
    return q, qw, "W", 0.01, sol, {}


# ----------------------------------------------------------------- electrical (T1)
@family("three_phase_power", ["T1"])
def three_phase(rng, ip):
    v = pick(rng, 208, 230, 460, 480, 400, 575); i = rng.uniform(5, 300); pf = rng.uniform(0.75, 0.95)
    kw = math.sqrt(3) * v * i * pf / 1000
    q = f"A three-phase motor on a {v} V system draws {i:.1f} A per phase at a power factor of {pf:.2f}. What real power does it draw (kW)?"
    sol = f"P = √3 × V × I × PF = 1.732 × {v} × {i:.1f} × {pf:.2f} = {kw:.2f} kW (apparent power {kw/pf:.2f} kVA)."
    return q, kw, "kW", 0.01, sol, {}


@family("motor_upgrade_savings", ["T1", "T7", "T11"], 2)
def motor(rng, ip):
    hp = pick(rng, 5, 10, 15, 20, 25, 30, 40, 50, 75, 100); load = rng.uniform(0.5, 0.9); e1 = rng.uniform(0.85, 0.91)
    e2 = min(e1 + rng.uniform(0.02, 0.05), 0.97); hours = rng.randint(3000, 8760); price = rng.uniform(0.07, 0.2)
    kw_out = hp * 0.746 * load; sav = kw_out * (1 / e1 - 1 / e2) * hours * price
    q = (f"A {hp} hp motor runs at {load*100:.0f} % load for {hours:,} h/yr. Replacing it raises efficiency from {e1*100:.1f} % to "
         f"{e2*100:.1f} %. At ${price:.3f}/kWh, what are the annual savings ($)?")
    sol = (f"Shaft power = {hp} × 0.746 × {load:.2f} = {kw_out:.2f} kW. Input before = {kw_out/e1:.2f} kW, after = {kw_out/e2:.2f} kW. "
           f"Savings = {kw_out*(1/e1-1/e2):.3f} kW × {hours:,} h × ${price:.3f} = ${sav:,.0f}/yr.")
    return q, sav, "$", 0.01, sol, {}


# ----------------------------------------------------------------- energy management (T7, T11)
@family("utility_bill_demand", ["T7"], 2)
def bill(rng, ip):
    kwh = rng.uniform(50e3, 900e3); kw = kwh / (730 * rng.uniform(0.35, 0.8)); e_rate = rng.uniform(0.06, 0.15); d_rate = rng.uniform(8, 25)
    fixed = rng.uniform(20, 200)
    total = kwh * e_rate + kw * d_rate + fixed
    lf = kwh / (kw * 730)
    q = (f"A monthly electric bill shows {kwh:,.0f} kWh and a peak demand of {kw:,.0f} kW. Rates: energy ${e_rate:.4f}/kWh, demand "
         f"${d_rate:.2f}/kW, customer charge ${fixed:.2f}. What is the total bill ($), and what is the load factor?")
    sol = (f"Energy = {kwh:,.0f} × {e_rate:.4f} = ${kwh*e_rate:,.0f}; demand = {kw:,.0f} × {d_rate:.2f} = ${kw*d_rate:,.0f}; "
           f"total = ${total:,.0f}. Load factor = kWh/(kW × 730 h) = {lf:.2f}. Demand is {kw*d_rate/total*100:.0f} % of the bill: "
           "peak reduction (staggered starts, precooling, demand limiting) may pay more than energy savings.")
    return q, total, "$", 0.005, sol, dict(kwh=kwh, kw=kw)


@family("eui", ["T7", "T13"])
def eui(rng, ip):
    area_ft2 = rng.uniform(20e3, 800e3); kwh = area_ft2 * rng.uniform(6, 22); therms = area_ft2 * rng.uniform(0, 0.6)
    kbtu = kwh * 3.412 + therms * 100
    if ip:
        q = f"A {area_ft2:,.0f} ft² building used {kwh:,.0f} kWh of electricity and {therms:,.0f} therms of gas last year. What is its site EUI (kBtu/ft²·yr)?"
        ans, unit = kbtu / area_ft2, "kBtu/ft²"
        sol = f"Site energy = {kwh:,.0f} × 3.412 + {therms:,.0f} × 100 = {kbtu:,.0f} kBtu; EUI = {kbtu:,.0f}/{area_ft2:,.0f} = {ans:.1f} kBtu/ft²·yr."
    else:
        m2 = area_ft2 / 10.764; kwh_tot = kwh + therms * 29.307
        q = f"A {m2:,.0f} m² building used {kwh:,.0f} kWh of electricity and {therms*29.307:,.0f} kWh of gas last year. Site EUI (kWh/m²·yr)?"
        ans, unit = kwh_tot / m2, "kWh/m²"
        sol = f"EUI = ({kwh:,.0f} + {therms*29.307:,.0f}) / {m2:,.0f} = {ans:.1f} kWh/m²·yr."
    return q, ans, unit, 0.01, sol, {}


@family("simple_payback_npv", ["T7", "T11"], 2)
def payback(rng, ip):
    cost = rng.uniform(5e3, 500e3); sav = cost / rng.uniform(1.5, 12); years = rng.choice([10, 15, 20]); i = rng.uniform(0.03, 0.08)
    pv = sav * (1 - (1 + i) ** -years) / i; npv = pv - cost
    q = (f"An energy-efficiency project costs ${cost:,.0f} and saves ${sav:,.0f} per year for {years} years. At a {i*100:.1f} % discount rate, "
         f"what is its net present value ($)? Also give the simple payback.")
    sol = (f"Simple payback = {cost:,.0f}/{sav:,.0f} = {cost/sav:.1f} years. PV of savings = A × [1 − (1+i)^−n]/i = {sav:,.0f} × "
           f"{(1-(1+i)**-years)/i:.3f} = ${pv:,.0f}; NPV = ${npv:,.0f} ({'worth doing' if npv > 0 else 'not cost-effective at this rate'}).")
    return q, npv, "$", 0.01, sol, {}


@family("degree_day_baseline", ["T7"], 3)
def ddbase(rng, ip):
    """Fit a monthly HDD regression baseline (M&V) and predict a month."""
    base = rng.uniform(5000, 50000); slope = rng.uniform(5, 60)
    hdd = [rng.uniform(0, 800) for _ in range(12)]
    use = [base + slope * h + rng.gauss(0, base * 0.03) for h in hdd]
    n = 12; mx = sum(hdd) / n; my = sum(use) / n
    b = sum((x - mx) * (y - my) for x, y in zip(hdd, use)) / sum((x - mx) ** 2 for x in hdd); a = my - b * mx
    h_new = rng.uniform(100, 700); pred = a + b * h_new
    rows = "; ".join(f"{x:.0f} HDD → {y:,.0f} kWh" for x, y in zip(hdd, use))
    q = (f"Baseline year (monthly heating degree-days → electricity): {rows}. Fit a linear regression baseline "
         f"(kWh = a + b·HDD) and predict the baseline use for a reporting month with {h_new:.0f} HDD (kWh).")
    sol = (f"Least squares: mean HDD = {mx:.1f}, mean kWh = {my:,.0f}; b = Σ(x−x̄)(y−ȳ)/Σ(x−x̄)² = {b:.2f} kWh/HDD; a = {a:,.0f} kWh. "
           f"Predicted = {a:,.0f} + {b:.2f} × {h_new:.0f} = {pred:,.0f} kWh. Savings = predicted baseline − metered use (IPMVP Option C).")
    return q, pred, "kWh", 0.01, sol, dict(hdd=hdd, use=use, h_new=h_new)


@family("setback_savings", ["T7", "T2"], 2)
def setback(rng, ip):
    ua = rng.uniform(1, 20)            # kW/K
    hours = rng.randint(8, 14); dt_set = rng.uniform(2, 6); eff = rng.uniform(0.8, 0.95); days = rng.randint(100, 180)
    kwh = ua * dt_set * hours * days / eff * 0.7     # 0.7 accounts for imperfect setback (recovery, mass)
    q = (f"A building has an overall heat-loss coefficient of {ua:.1f} kW/K. You set the heating back by {dt_set:.1f} K for {hours} h each "
         f"night over {days} heating days. Assume 70 % of the ideal reduction is realised (thermal mass, morning recovery) and a {eff*100:.0f} % efficient boiler. "
         f"Estimate the fuel saved (kWh).")
    sol = (f"Ideal reduction = UA × ΔT × hours × days = {ua:.1f} × {dt_set:.1f} × {hours} × {days} = {ua*dt_set*hours*days:,.0f} kWh of heat; "
           f"× 0.7 / {eff:.2f} = {kwh:,.0f} kWh of fuel.")
    return q, kwh, "kWh", 0.01, sol, {}


# ----------------------------------------------------------------- controls (T2)
@family("reset_schedule", ["T2"])
def reset(rng, ip):
    oa_lo, oa_hi = rng.uniform(-15, 0), rng.uniform(10, 20); sp_hi, sp_lo = rng.uniform(70, 85), rng.uniform(40, 55)
    oa = rng.uniform(oa_lo - 5, oa_hi + 5)
    frac = min(max((oa - oa_lo) / (oa_hi - oa_lo), 0), 1); sp = sp_hi + frac * (sp_lo - sp_hi)
    cv = (lambda c: c * 1.8 + 32) if ip else (lambda c: c)
    u = "°F" if ip else "°C"
    q = (f"Hot-water supply reset: {cv(sp_hi):.1f} {u} at outdoor {cv(oa_lo):.1f} {u} and below, {cv(sp_lo):.1f} {u} at outdoor "
         f"{cv(oa_hi):.1f} {u} and above, linear in between. What setpoint should the BAS command at an outdoor temperature of {cv(oa):.1f} {u}?")
    ans = cv(sp)
    sol = (f"Fraction along the reset = ({cv(oa):.1f} − {cv(oa_lo):.1f})/({cv(oa_hi):.1f} − {cv(oa_lo):.1f}) clipped to [0, 1] = {frac:.3f}. "
           f"Setpoint = {cv(sp_hi):.1f} + {frac:.3f} × ({cv(sp_lo):.1f} − {cv(sp_hi):.1f}) = {ans:.1f} {u}.")
    return q, ans, u, 0.01, sol, {}


@family("p_control_output", ["T2"], 2)
def pctl(rng, ip):
    sp = rng.uniform(12, 14); pv = sp + rng.uniform(-3, 3); band = rng.uniform(2, 6); bias = 50.0
    out = min(max(bias + (pv - sp) / band * 100, 0), 100)
    q = (f"A chilled-water valve on a cooling coil uses proportional control on discharge-air temperature: setpoint {sp:.1f} °C, "
         f"proportional band {band:.1f} K (0-100 % over the band), 50 % output at zero error, direct acting. The discharge air reads "
         f"{pv:.1f} °C. What valve command (%) does the controller output?")
    sol = (f"Error = PV − SP = {pv-sp:+.2f} K. Output = 50 + (error/band)×100 = 50 + ({pv-sp:+.2f}/{band:.1f})×100 = "
           f"{bias + (pv-sp)/band*100:.1f} %, clipped to [0, 100] → {out:.1f} %. A P-only loop leaves an offset; integral action removes it.")
    return q, out, "%", 0.01, sol, {}


# ----------------------------------------------------------------- refrigerant (T1, T5)
@family("superheat_subcool", ["T1", "T5"], 2)
def superheat(rng, ip):
    import CoolProp.CoolProp as CP
    ref = pick(rng, "R410A", "R134a", "R32")
    p_suc = CP.PropsSI("P", "T", 273.15 + rng.uniform(2, 10), "Q", 1, ref)
    t_sat = CP.PropsSI("T", "P", p_suc, "Q", 1, ref) - 273.15
    t_line = t_sat + rng.uniform(1, 20)
    sh = t_line - t_sat
    if ip:
        psig = p_suc / 6894.76 - 14.696
        q = (f"On a {ref} system the suction pressure is {psig:.1f} psig and the suction-line temperature at the evaporator outlet is "
             f"{t_line*1.8+32:.1f} °F. What is the superheat (°F)?")
        ans, unit = sh * 1.8, "°F"
    else:
        q = (f"On a {ref} system the suction pressure is {p_suc/1000:.0f} kPa (absolute) and the suction-line temperature is {t_line:.1f} °C. "
             f"What is the superheat (K)?")
        ans, unit = sh, "K"
    sol = (f"Saturation temperature at the suction pressure ({ref}, dew point): {t_sat:.1f} °C. Superheat = line temperature − saturation = "
           f"{t_line:.1f} − {t_sat:.1f} = {sh:.1f} K" + (f" = {ans:.1f} °F." if ip else ".") +
           (" High superheat suggests undercharge or a starving metering device." if sh > 12 else
            " Very low superheat risks liquid floodback to the compressor." if sh < 3 else " Within a typical range."))
    return q, ans, unit, 0.04, sol, dict(ref=ref)


def make(n, seed=0):
    rng = random.Random(seed)
    names = list(FAMILIES)
    for k in range(n):
        name = names[k % len(names)]
        f, tax, diff = FAMILIES[name]
        ip = rng.random() < 0.5
        q, ans, unit, tol, sol, inputs = f(rng, ip)
        yield dict(id=f"calc/{name}/{k:06d}", family=name, taxonomy=tax, units="IP" if ip else "SI", difficulty=diff,
                   question=q, answer=float(ans), unit=unit, tol_rel=tol, solution=sol + f" Answer: {ans:.4g} {unit}.",
                   inputs={a: (round(b, 4) if isinstance(b, float) else b) for a, b in inputs.items()},
                   license="CC-BY-4.0", tier="A", data_origin="generated")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20000); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="data/chief/gen/calc.jsonl")
    a = ap.parse_args()
    import os
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        for rec in make(a.n, a.seed):
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"{a.n} problems, {len(FAMILIES)} families -> {a.out}")


if __name__ == "__main__":
    main()
