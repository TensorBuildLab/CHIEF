# Project log: open-model-exploration

## 2026-11-10: direction chosen, DC-Gym v0 data engine built

**Decision (with the PI):** data-center cooling first; the PI allows stopping the local LLM servers for training
(but Ambient_AI_3 experiments were using them on 2026-11-10, so check before stopping); public data only for real-world
tests for now. Rationale: `RESEARCH_DIRECTION.md`.

### DC-Gym v0 (`dcgym/`)
- Physics: the lab's 1 MW water-cooled data center (EnergyPlus-HeatRejection-Water `build_datacenter_idf.py`, copied
  as `dcgym/dcgen.py`; original repo untouched). 2 halls (CRAH: CHW coil + VAV fan), 3 VSD centrifugal chillers
  (N+1), variable-primary CHW, multi-cell Merkel tower, CW pump.
- Design sampling (`design.py`): base/modern plant, IT density 500-2000 W/m2, supply air 17-24 C, CHW 7-12 (base)
  or 12-16 C (modern), approach 3.2-6.0 K (auto-widened by +0.7 K if tower UA sizing fails), 2-4 cells,
  CoC 2.5-8, drift, fan/pump heads, UPS efficiency, recirculation.
- Climates: 251 TMYx/TMY3 sites (all 34 Arizona stations, US international airports, global data-center markets),
  frozen in `data/climates_v0.json` with a site-level split 199 train / 21 val / 31 test; Tucson forced to test.
- IT load traces (`traces.py`): enterprise, AI training (job plateaus, checkpoint dips), AI inference, ramp-up,
  mixed; hall 2 partly correlated with hall 1.
- Supervisory policies (`policies.py`), switched every 1-8 weeks: fixed, random-hold (system-ID excitation),
  G36-style trim & respond on hottest ITE inlet, wet-bulb + approach, noisy expert. Actions: CHW supply,
  CRAH supply air, CW supply setpoints.
- Faults (onset/duration random, 0-2 per year, labelled per step): chiller fouling, tower fouling, CHW/CW/supply-air
  sensor offsets (measured value carries the offset), chiller trip, CRAH fan degradation, CHW pump stuck,
  IT recirculation increase.
- Output: one Parquet per data-center-year, 10-min steps (52,560 rows), 64 BAS points + actions + labels, and
  JSON with design, Brick classes, topology, KPIs.

### Verification
- Setpoint tracking: CHW/SAT/CW commanded = node setpoint exactly; CW supply follows setpoint (mean |error| 0.01-0.05 K).
- `scripts/validate_faults.py` paired runs (Phoenix, same design and policy, fault days 190-197): every fault changes
  the physics in the expected direction (e.g. chiller fouling +37 kW, tower fouling +1.75 K CW and +12 kW tower fan,
  chiller trip -> standby chiller takes over, CW sensor offset +4 kW per chiller while the faulty sensor reads normal).
- EnergyPlus quirks found and worked around:
  - `FaultModel:Fouling:CoolingTower` and `FaultModel:TemperatureSensorOffset:CondenserSupplyWater` have no effect on
    the Merkel tower. Emulated at run time (UA wet-bulb curve x reduction factor; CW setpoint shifted by -offset).
  - Plant component On/Off Supervisory actuator ignored for the chiller; the CHW branch actuator works.
  - EMS node-setpoint actuator on the CW supply node is ignored by the tower; replaced the wet-bulb reset SPM with a
    scheduled SPM driven from Python (same reset logic).
  - `list_available_api_data_csv` crashes in E+ 22.2 (malloc); use the EMS .edd dictionary.
- Throughput: ~9,500 closed-loop data-center-years per hour on 90 workers (13 s each).
- KPI ranges (398 train episodes): PUE 1.19-1.36, WUE 1.3-3.2 L/kWh (median 1.84), max ITE inlet 25.5-29.8 C.

### BAS-FM v0 (`basfm/`)
- `data.py`: pack to float32 .npy (kW, L/s), per-point-type normalisation, window sampler.
- `model.py`: channel x patch tokens, alternating time / channel attention, Brick/equipment/unit/role embeddings,
  permuted instance ids, 19M params at d=384, 8 layers.
- `train.py`: masked reconstruction with three tasks (forecast next 24 h given drivers, virtual sensing of whole
  points, random-gap imputation); 0-40 % of plant points dropped per sample.
- `evaluate.py`: held-out-climate forecast vs persistence, yesterday, LightGBM (current drivers), LightGBM + origin
  offset.

### Environment
- `/srv/data1/liangzhang/envs/basfm`: venv on top of the bemgpt env (+ lightgbm). The bemgpt env is unchanged.

## 2026-11-10 (later): v0 data done, v0 training, physics check, DC-Gym v1

- v0 generated: val 1000 / test 2000 / train 20000 data-center-years (2 bad), 105 min for train at ~11,400/h.
  Packed: 282 GB float32. What-if set: 60 test-climate designs x 8 constant settings (480 runs).
- BAS-FM v0 training on GPU1 (shares the GPU with the LLM servers used by Ambient_AI_3; GPU "3" is a 4 GB T400,
  not usable). 60k steps x 32 windows, 0.23 s/step. Val forecast nMAE 0.048 at step 2k.
- **Physics check with the what-if set found v0 gets the main data-center trade-off wrong.** Mean over 60 designs,
  "cold" (CHW -1.5, air -2 K) was cheapest and warmer air cost +10 %:
  1. Zone (return) setpoint was a fixed design value, so warmer supply air -> smaller CRAH dT -> +22 % airflow.
  2. Server airflow / CPU power curves had no inlet-temperature term (server fans never ramp).
  3. The modern plant's ASHRAE 90.1 Set S curve is nearly flat in CHW at 13-16 C (-0.8 %/K); base plant -4 %/K.
     Kept (published curve; plant diversity the model must infer from history).
- **DC-Gym v1** (`--version 1`, v0 reproducible): return setpoint = supply-air setpoint + design rack dT each step;
  server airflow and CPU power f += b (T_inlet - T0)^2 above T0 ~ U(20, 25) C, +20-60 % airflow and +2-6 % CPU
  at 32 C; server fan share U(0.04, 0.10). 12-design check: warmer air now saves pumps/chillers while server fans
  give part back; best setting is design-dependent (spread ~1-3 % of cooling + server-fan power). Full v1
  generation running (`runs/gen_v1.sh`).
- New evals: `whatif_eval.py` (rank 8 settings by next-day energy/water; Spearman, top-1, regret),
  `tasks_eval.py vs` (zero-shot virtual meters with whole meter families missing, incl. a 20-point minimal BAS) and
  `tasks_eval.py fdd` (frozen-encoder probe vs LightGBM on window stats). Smoke results show the LightGBM
  baselines are strong wherever a physical identity links visible points to the target; water meters and the
  minimal BAS are the hard cases.
