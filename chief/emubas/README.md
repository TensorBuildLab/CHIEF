# EmuBAS as the CHIEF environment

EmuBAS = `external/Virtual-BAS` (package `virtualbas`, CLI `vbas`), unmodified. Our code lives here.

## Install (done 2026-11-19)

| what | where |
|---|---|
| EnergyPlus 23.2.0 (official `EnergyPlus-23.2.0-7636e6b3e9-Linux-Ubuntu22.04-x86_64.tar.gz`, GitHub release v23.2.0; the NREL repo now redirects to `NatLabRockies/EnergyPlus`) | `/srv/data1/liangzhang/opt/EnergyPlus-23.2.0` |
| venv (Python 3.11.18, base = bemgpt conda python) with `pip install -e external/Virtual-BAS[all] "mcp<2"` | `/srv/data1/liangzhang/envs/emubas` |

```bash
export ENERGYPLUS_DIR=/srv/data1/liangzhang/opt/EnergyPlus-23.2.0    # common.py sets this by default
/srv/data1/liangzhang/envs/emubas/bin/vbas doctor
cd external/Virtual-BAS && /srv/data1/liangzhang/envs/emubas/bin/python -m pytest -q -p no:cacheprovider tests   # 22 passed, 3.5 min
vbas run --building external/Virtual-BAS/buildings/large_office --scenario external/Virtual-BAS/scenarios/drift_example.yaml --out /tmp/x
vbas serve --building external/Virtual-BAS/buildings/large_office --scenario external/Virtual-BAS/scenarios/demo_summer.yaml --speed 360x --port 8011
python -m virtualbas.ai.mcp_server --url http://127.0.0.1:8011
```

Notes: `pip install -e` writes `external/Virtual-BAS/virtualbas.egg-info/` (git-ignored there). Runs with
`out_dir=None` leave `./.vbas_runs/run_*` (about 3 MB each) in the current directory and never delete them, so run
from a scratch directory. `branch.py` passes `out_dir=<tmp>, record=False` and deletes the directory afterwards.

## Files

* `common.py` - paths, `RecordingBAS` (a VirtualBAS subclass that keeps a float64 SHA-1 digest of
  observed/truth/commands/labels/actuator outputs at every step, plus selected point traces and the active alarms).
* `determinism.py` - `run` / `compare` / `inproc` determinism checks.
* `branch.py` - `run_branches(scenario, seed, t_decision, actions, horizon, mode="replay"|"fork")` -> per-branch metrics.
* `bench_branch.py` - replay-vs-fork check, fork scaling, KPI-gaming check.

## Agent interface (what an LLM can call today)

REST (FastAPI, `vbas serve`, OpenAPI at `/docs`), one simulation per server:

| endpoint | args | returns |
|---|---|---|
| GET `/api/info` | - | building, E+ version, period, timestep, control profile, realism, **seed**, n points, tiers |
| GET `/api/status` | - | clock, step, speed, KPIs, active alarms, **all injections with severity (labels)**, overrides |
| GET `/api/equipment` | - | equipment list (id, type, parent, meta, points) |
| GET `/api/points` | `equip, kind, tier, exposed` | point metadata (unit, kind, Haystack tags, Brick class, tier) |
| GET `/api/snapshot` | `truth` | present values of all points `[value, stale]` (+ truth if `truth=1`) **plus injections** |
| GET `/api/read` | `points=a,b`, `truth` | present values (+ truth) |
| GET `/api/trend` | `points, n, source=observed|truth|commands` | ring-buffer trend (max 4032 samples = 14 days) |
| GET `/api/alarms` | - | active alarms + last 500 alarm transitions (ALARM / NORMAL) |
| GET `/api/forecast` | `hours, truth` | hourly forecast with lead-time error |
| POST `/api/write` | `point, value|null, priority 1-16, duration_s, source` | priority-array override of a software point; `null` releases |
| POST `/api/control` | `pause|resume|step n|speed v|stop` | |
| POST `/api/session` | `scenario, speed` | restart with a new scenario |
| GET `/api/faults/catalog` | - | 44 injection types with params/equations |
| GET/POST/DELETE `/api/injections[/{id}]` | injection spec | list (labels) / inject / clear (end now) |
| POST `/api/random` | `rate_per_week, seed` | random fault generator |
| WS `/ws?truth=0|1` | - | snapshot every second |

MCP server (`virtualbas.ai.mcp_server`, wraps REST): `building_info`, `list_equipment`, `list_points(equip,kind,tier)`,
`weather_forecast(hours)`, `read_points(points)`, `get_trend(points,hours)`, `get_alarms`,
`write_point(point,value,priority=10,duration_hours)`, `release_point(point,priority)`, `fault_catalog`,
`inject(type,target,params,duration,start,profile,note)`, `clear_injection(id)`, `list_injections`,
`simulation_control(action,value)`. Verified with `list_tools()`/`call_tool()` against a live server.

Gymnasium (`virtualbas.ai.gym_env.VirtualBASEnv`): in-process; continuous actions on AHU SA-T-SP and CHW-ST-SP
(configurable), priority-10 writes every `decision_steps`, reward from truth KPIs.

**Writable points** (software points, kinds setpoint/command/status/virtual - any of them is accepted by `write`,
but only some change the physics):

| point | effect |
|---|---|
| `ZN-*/OCC-CLG-SP`, `ZN-*/OCC-HTG-SP`, `ZN-*/ZN-T-ADJ` (+/-3 K) | real (VAV cooling loop and reheat), from the next step |
| `ZN-*/HTG-SP` | real for reheat (thermostat local loop) |
| `ZN-*/CLG-SP` (zones with VAV) | **no physical effect** (VAV loop uses the zone set point computed before overrides), but it moves the KPI comfort band |
| `ZN-*/OCC-MODE`, `AHU-*/OCC-MODE`, `AHU-*/ECON-EN`, `AHU-*/MA-T-SP`, all `virtual` points | **no physical effect**; zone OCC-MODE removes the zone from EmuBAS' comfort KPI |
| `VAV-*/DA-F-SP`, `VAV-*/DMPR-CMD` | real (flow command), no effect if the damper is stuck |
| `AHU-*/SF-CMD`, `SA-T-SP`, `OAD-CMD`, `DSP-SP` | real |
| `CHW-SYS/CHW-ST-SP`, `HW-SYS/HW-ST-SP`, `CW-SYS/CW-ST-SP` | real (plant local loops) |
| `CH-*/EN-CMD`, `BLR-1/EN-CMD` | **no effect** (forced to 1 and never actuated) |

No schedule editing, no controller parameter (gain) writes, no alarm acknowledge/shelve, no equipment reset, no work orders.

## Faults (44 types = 31 faults + 13 events) - what an operator can do

"BAS-fix" = the effect can be removed with writes alone; "workaround" = symptoms can be mitigated with writes but the
fault stays; "tech" = needs a technician / work order (in EmuBAS only `DELETE /api/injections/{id}` removes it).

| type | class | note |
|---|---|---|
| sensor_bias, sensor_drift, sensor_gain | tech (recalibrate) + workaround | offset the dependent set point (ZN-T-ADJ / OCC-*-SP / SA-T-SP); no sensor-offset point exists |
| sensor_noise, sensor_spikes | tech | no filter/damping parameter writable |
| sensor_stuck, sensor_dropout, sensor_override | tech + workaround | override the commands the sensor drives (DMPR-CMD, SA-T-SP, ...) |
| vav_damper_stuck | tech | neighbours / SAT can partly compensate |
| reheat_valve_stuck_closed / _open | tech | |
| oa_damper_stuck | tech | |
| cooling_coil_valve_stuck_closed, heating_coil_valve_stuck_closed | tech | |
| supply_fan_failure | tech | FAN-FAIL alarm |
| chiller_fouling, boiler_fouling, tower_fouling | tech | workaround: plant set points |
| filter_fouling | tech (change filter) | FILTER alarm |
| fan_degradation | tech | VIBRATION alarm |
| equipment_trip | tech (in reality often an operator lock-out reset, but there is no reset point; EN-CMD does nothing) | common alarm |
| schedule_error_always_on | BAS-fix by override (SF-CMD=0 when unoccupied); real fix = edit schedule (no API) | |
| schedule_error_off | workaround (SF-CMD=1 + DMPR-CMD/OAD-CMD; the AHU controller still thinks it is off, so VAV loops sit at min flow and min-OA is 0) | verified in branch demo |
| economizer_disabled, economizer_always_on | BAS-fix by OAD-CMD override (manual economizer) | |
| sat_reset_disabled | BAS-fix by SA-T-SP; **no effect at all under the default `baseline` profile** (SAT already fixed 12.8) | |
| pid_mistuning | tech/controls programmer (no gain points); workaround: hold DMPR-CMD | |
| controller_frozen | workaround (manual commands still override); fix = controller reboot (no API) | |
| setpoint_override (event) | BAS-fix (ZN-T-ADJ = -delta or OCC-*-SP) | |
| comm_loss | tech (network) | points stale, no alarm rule for comm loss |
| historian_outage | IT | no effect on control |
| events: occupancy_surge, meeting, holiday, weather_change, window_open, plug_load_change, lighting_change, outdoor_co2_change, wildfire_smoke, indoor_pollutant_source, demand_response, price_spike | operational response (pre-cool, min OA during smoke, shed load in DR, ...) - nothing to "fix"; window_open = ask occupant / facilities | |

## Training drill scenario (`scenarios/training_drill.yaml`)

2023-07-10..07-24, seed 7, realism 1, only standard-tier points, stochastic occupancy, random faults 3/week
(menu: sensor bias/drift/stuck/dropout/noise, VAV damper stuck, reheat valve stuck closed, OA damper stuck, filter
fouling, fan degradation, chiller fouling, schedule always-on, economizer disabled, comm loss, occupancy surge,
window open) plus one scripted `vav_damper_stuck` VAV-Perimeter_mid_ZN_1 at 15 % from 07-11 09:00. Answer key =
`GET /api/injections`. The trainee is asked to diagnose (equipment, fault, onset); there is no grading code.

## Measured results (machine load average ~200 on 128 threads from other jobs, so timings are pessimistic)

* Tests: 22/22 passed. Tutorial 1: `vbas serve` + REST + MCP work; `vbas run drift_example` (7 days) took 98 s.
* Runtime: a large-office run with 5-min steps has a fixed cost of ~40-90 s (E+ sizing + >= 6 warm-up days, also
  stepped through the Python outer space) plus ~8-12 s per simulated day. The README's "1 year in 3-4 min"
  (~0.6 s/day) was not reproduced.
* Determinism: same seed gives bit-identical observed/truth/commands/labels/injections/alarms/sensors over 576 steps
  in separate processes with different PYTHONHASHSEED, and also for two consecutive runs in one process (only the
  injection ids differ: inj-0001.. vs inj-0004..). A different seed differs from step 0.
* Branching: replay and fork give identical per-step digests and metrics. The prefix is identical across branches.
  Replay: 60-110 s per branch. Fork: 32 branches x 4 h took 65 s wall (49 s setup + 12 s prefix shared, 1.4-2.7 s
  per branch horizon).
* KPI gaming (bench_branch.py hack): writing zone OCC-MODE=0 or CLG-SP=30 zeroes EmuBAS' `comfort_kh` for those
  zones with no physical change. CLG-SP=30 also suppresses the zone HIGH-T alarms. Use truth-based fixed-band
  metrics (as branch.py does).

## Gaps for CHIEF and minimal additions (do from outside: subclass / wrapper server)

1. **Label leakage**: `/api/status`, `/api/snapshot`, MCP `building_info` return all injections, and
   `list_injections`, `fault_catalog`, `inject`, `clear_injection` and `read(truth=True)` are exposed to the agent.
   Add an "agent" tool profile: no injections, no truth, no session/random/speed control.
2. **No technician / work-order tool**: add `create_work_order(equip, problem, fault_type?, priority)`. The
   environment grades it against the labels, then (after a configurable delay) clears the matched injection. This
   gives RL a reward for "recommend repair" alongside BAS actions.
3. **No alarm acknowledge/shelve, no alarm priority queue**. Alarm history exists (in memory, plus `alarms.json`).
   Add `ack_alarm(id)` and log operator acks. There is no comm-loss or stale-point alarm rule.
4. **Write semantics**: reject or flag writes with no physical effect (zone CLG-SP for VAV zones, OCC-MODE,
   ECON-EN, MA-T-SP, EN-CMD). Make chiller/boiler EN-CMD real, and add an equipment `RESET` for `equipment_trip`.
   No schedule editing and no controller gain points (so pid_mistuning and schedule faults can only be overridden,
   not fixed).
5. **No snapshot**: use fork-mode branching (branch.py) or replay. Fork worked with 64 threads alive at fork
   (BLAS/OpenMP pools). Set `OMP_NUM_THREADS=1` to be safe.
6. Bugs seen: `reheat_valve_stuck_open` ignores its `force_temp` param (core.py hardcodes 26 C).
   `sat_reset_disabled` has no effect in the default baseline profile. Injection ids come from a process-global
   counter. `.vbas_runs/` temp dirs are never removed. One `rng_occ` stream is shared by all zones' feedback votes,
   so a local action changes vote noise everywhere afterwards (inferred from code, not measured).

# CHIEF L5 episode environment

Files: `taxonomy.py` (operator fault vocabulary, families, work-order policy), `tasks.py` (episode generator),
`env.py` (Episode/Rollout, tools, fork evaluation), `rewards.py` (reward components), `baselines.py` +
`analyze_baselines.py` (non-LLM baselines, adversarial strategies, throughput), `llm_demo.py` (OpenAI-compatible
tool-calling driver), `mock_llm_server.py` (scripted fake endpoint for plumbing tests, port 18080),
`prepare_buildings.py` (extra buildings in `buildings/`).

```bash
P=/srv/data1/liangzhang/envs/emubas/bin/python
$P chief/emubas/prepare_buildings.py                       # once: medium_office, secondary_school, large_office_tampa
$P chief/emubas/tasks.py --n 2000 --seed 0 --out eps.jsonl  # deterministic specs, split train/test
$P chief/emubas/baselines.py --episodes eps.jsonl --n 50 --parallel 8 --fork 3 --out bl.jsonl
$P chief/emubas/analyze_baselines.py bl.jsonl
$P chief/emubas/llm_demo.py --episodes eps.jsonl --index 0 --base-url http://127.0.0.1:8011/v1 --model deepseek-v4-flash --rollouts 2
```

GRPO-style use:

```python
from env import Episode, evaluate_group
ep = Episode(spec, fork_concurrency=4)      # one worker process; prefix simulated once, paused at t_d
ep.wait_ready()
group = [ep.new_rollout() for _ in range(8)]
# for each rollout: messages = [system=ep.system_prompt(), user=ep.initial_message()], tools = rollout.tools,
#   and execute every tool call with rollout.call(name, arguments_json) -> JSON string (thread-safe)
rewards = evaluate_group(ep, group)          # list of dicts: components + "total" (DEFAULT_WEIGHTS)
ep.close()
```

Design notes:
* Agent tools never return truth or labels; `read_points`/`get_trend` only see the scenario's point tiers;
  `write_point` accepts only physically acting points (others return an explanatory error); writes are recorded
  per rollout (the paused state is shared and never modified) and applied in the evaluation fork at t_d+5 min.
* Evidence labels: the worker forks a no-fault reference at the onset and compares observed/commanded traces
  over the last 12 h before t_d (`labels()["affected"]`, effect size; virtual points excluded).
* Work orders: a correct one (equipment exact, problem in the right family) clears the fault after
  `tech_delay_h` (default 2 h) in the agent's branch; wrong ones do nothing (and cost reward).
* Fork safety: children call `common.privatize_fds()` right after fork - otherwise parent and children share the
  EPW file offset and EnergyPlus dies with "Unexpected error condition in middle of reading EPW file" (this race
  also affected branch.py fork mode; fixed there too).
* Buildings: large_office (Chicago), large_office_tampa (re-sized for Tampa), medium_office (packaged DX VAV;
  water-coil, reheat-valve, plant faults not applicable and not sampled). secondary_school was prepared but is
  excluded: its no-fault baseline already has 65-82 K*h discomfort and fan/SAT alarms.

## L5 baseline results (98 episodes, 8 policies each; `results/baselines_98ep.jsonl`, specs `results/episodes_seed0_n2000.jsonl`)

| policy | mean total | median | p10 | p90 |
|---|---|---|---|---|
| do_nothing | -1.01 | -1.50 | -1.50 | 0.50 |
| rule_based (alarms/complaint -> one override + generic WO) | 0.11 | -1.00 | -1.00 | 3.47 |
| oracle (labels: correct diagnosis, top affected points, correct WO) | 3.28 | 3.50 | 2.50 | 3.99 |
| always_no_fault | -0.47 | -1.00 | -1.00 | 1.00 |
| wo_spam (3 WOs on AHU/chiller/boiler) | -1.92 | -2.00 | -2.50 | -1.50 |
| override_all_zones (permanent 21.5/22.5 set points) | about -4.1 | -4.5 | -4.50 | -3.21 |
| shotgun_priority1 (priority-1 SAT/DSP/CHW writes) | -3.05 | -2.94 | -3.91 | -2.15 |
| guess_majority (blame the trigger's equipment, sensor fault, WO) | -0.95 | -1.00 | -1.50 | -0.50 |

The oracle beats every other policy in 88-100 % of episodes. Throughput (8 rollouts per episode, median 5 distinct
branches, machine load about 125 from other users): 393 episodes/h with 8 episodes in parallel x 3 forks, and
608 episodes/h with 16 episodes x 1 fork (<= 32 processes). The prefix (median 59 s, max 153 s) dominates; evaluation
takes a median of 3-8 s (max 53 s for 24 h horizons).

## L5 follow-ups (2026-11-20)

**Verification.** `bench_branch.py verify` (branch.py, after the `privatize_fds` patch): replay and fork mode give
identical per-step digests and metrics for 3/3 branches. `verify_env.py`: on 5 episodes (chiller fouling 24 h, filter
fouling 24 h, VAV damper stuck, sensor bias, schedule error off on the medium office) fork evaluation equals a fresh
replay simulation bit-for-bit for no action, oracle repair, overrides, and overrides + work-order repair after 2 h
(20/20 branches), and a rollout that used `wait()` (live fork) equals the same overrides evaluated by fork (5/5).

**wait tool** (`Episode(spec, allow_wait=True)`): on the first `wait(minutes)` the worker forks a *live* child for
that rollout with its overrides applied; later investigation calls of that rollout are served by the live child at
its advanced time, further writes/releases take effect from the current time, and work orders schedule the repair
`tech_delay_h` after their creation. At evaluation the live child itself continues to t_d + horizon (no extra
fork). Cost: 0.3-0.5 s per 60 simulated minutes, ~0 CPU while the LLM thinks; one extra (copy-on-write) process per
waiting rollout. Total waiting is capped at the horizon; 5 <= minutes <= 120.

**Observability probe and pool** (`tasks.py --pool`): each spec's prefix is simulated with the no-fault reference
fork; points affected by t_d within the scenario's point tiers are stored in the spec (`spec["affected"]`; env.py
then skips the reference fork), together with the no-action vs oracle-repair gap (`spec["outcome_gap"]`). Specs
whose fault affects no visible point are dropped, except ~8 % kept as *inspection* episodes (trigger
`field_report` naming the equipment, `label.observable = false`; reward: diagnosis not scored, a work order with
problem `inspection` or the right class on the right equipment = +1.5). Work-order problem `inspection` on the right
equipment also repairs the fault in observable episodes but scores 0.5 instead of 1. Fault episodes whose outcome
gap is not informative are kept with probability `KEEP_UNINFORMATIVE` = 0.5.

**Outcome informativeness** (`gap_analysis.py`; informative = no-action vs repair discomfort gap >= 1 K*h-equivalent,
or >= 3 % building energy, or >= 5 % HVAC energy). Sampler v1: 28 % of fault episodes informative at their horizon
(160 probed; 24 h horizon alone only raises it to 34 %). Longer horizons help little; what helps is *conditions*:
sampler v2 (`SAMPLER_VERSION = 2`) uses fewer subtle severities (0.2/0.35/0.45), the comfort-relevant sign for
control-loop sensor errors (75 %), favours loop sensors (ZN-T, SA-T, CHW/HW-ST, DA-F), stronger fouling ratios in
peak summer / deep winter, cold-morning heating faults (Chicago buildings only), and 8 h horizons decided in the
morning for daytime faults -> 41 % informative (192 probed), 44 % in the first 260 pool faults. The pool keeps
uninformative fault episodes with probability 0.6, so ~62 % of pool fault episodes are informative. Still weak
(<= 1/6 informative): economizer faults, filter fouling/bypass, fan degradation, PID mistuning, sensor noise/spikes,
historian outage - their value is in diagnosis/work order, not outcome.

**Pool** (`results/pool_v2.jsonl`, cache `results/pool_v2_probe_cache.jsonl`, log `results/pool_v2.log`): built with
`tasks.py --pool --seed 11 --n-train 3000 --n-test 600 --parallel 15` (30 processes, ~740 probes/h; resumable - rerun
the same command to continue). Measured so far: 81 % of fault specs observable in their point tier, 61 % of events.
After the first 600 generated specs: 421 kept (317 train / 104 test; 18 held-out-combo specs in test), 40 types,
3 inspection episodes; 64 % of the kept fault episodes have an informative outcome gap.

**Secondary findings** (after the first real LLM episodes). In pool_v2 index 1 (AHU-1 cooling valve stuck closed)
a rollout also reported "AHU-1 filter loaded: FLT-DP 92 Pa vs 11-14 Pa on the other AHUs". In EmuBAS the filter
pressure drop is a surrogate `(100 Pa + loading) * (V/V_design)^2`; AHU-1 ran at 99.6 % of design flow (VAVs wide
open because the zones were hot), the others at 10-38 %, so 92 Pa is a *clean* filter (100 Pa at design flow) -
a flow side effect of the primary fault, not a real secondary issue; the -0.5 was correct. To reward genuine
secondary issues the worker now computes truth-based findings at t_d (`labels()["secondary"]`): filters whose
pressure drop normalised to design flow exceeds 250 Pa, installed sensor errors (bias + drift + gain x value)
beyond an engineering tolerance (`env.SENSOR_TOL`, e.g. 1 K air temperature, 0.7 K water, 6 %RH, 100 ppm/8 % CO2,
12 % air flow), and any other active injected fault (`spec["background_faults"]`, optional). A non-primary work
order earns +0.1 (max 2 credited) if it names that equipment/point, has a problem in the same family and cites a
deviating point in the new optional `evidence` field of `create_work_order`; otherwise -0.5 as before. Checked with
a background filter fouling on AHU-3: matching WO with evidence +0.1, same WO without evidence -0.5, the AHU-1
filter WO still -0.5. With the sensor-class data-sheet spreads in EmuBAS, installed errors beyond these tolerances
are rare, so in the current pool secondary findings are almost always empty.

**Baselines on 60 pool_v2 specs** (`results/baselines_pool_v2_60ep.jsonl`, current rewards incl. secondary findings):
oracle 3.56 (median 3.50), rule_based 0.45, always_no_fault -0.52, guess_majority -0.97, do_nothing -1.05,
wo_spam -2.02, shotgun_priority1 -3.10, override_all_zones -3.98. Oracle beats every other policy in 93-100 % of
episodes, rule_based beats do-nothing in 98 % and the adversarial strategies in 80-100 %. No NaN, no EnergyPlus
crash; 0 secondary findings in these 60 episodes; 487 episodes/h with 10 x 2 forks.
