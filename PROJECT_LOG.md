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
