# Research direction: simulation-grounded foundation models for building operations

Date: 2026-11-10. Sources: five literature scans (time-series FMs, HVAC control, physics surrogates, LLM gaps in AEC,
strategic landscape) plus throughput measurements on this machine. Claims marked (unverified) came from secondary sources.

## 1. The answer in one paragraph

Frontier LLM labs will keep getting better at **text, code and documents** (writing IDFs, reading standards, CDL code,
ontology Q&A). They will not train on **closed-loop physical behaviour of buildings**: BAS telemetry, control actions,
faults, plant energy-water trade-offs. That data is not on the internet, and producing it takes a building simulator plus
domain knowledge. The durable asset for the lab is therefore a **simulation data engine** and the **numerical foundation
models and benchmarks** built on it, which frontier agents then *call as tools*. This positions the lab as complementary
to Claude/GPT instead of competing with them (the trap BEMGPT fell into).

## 2. Evidence (short)

| Area | Status (Nov 2026) | Verdict |
|---|---|---|
| Univariate building load forecasting FMs | BuildingsBench (NREL), Chronos-2/TimesFM nearly at ceiling; gains marginal | **Avoid** (saturated) |
| LLM writes EnergyPlus / Modelica CDL / Brick from names | Frontier agents already strong (Sonnet 4: 83–100% on CDL; in-context Brick mapping) | **Avoid** |
| Generic PDE FMs, data-hall CFD twins | Walrus, PhysicsX ($300M), NVIDIA DSX, Cadence | **Avoid** head-on |
| Pretrained model over **multivariate BAS point data** (FDD, virtual sensing) | **None found.** FDD still per-dataset; point sets differ across buildings | **Open** |
| **Generalist HVAC control** across buildings | Building2Building (Mila, 2026): multi-building policies *lose* to specialists; scaling never tested. NeurIPS 2026 Smart Buildings competition "Foundation Models" (final 2027-01-15) | **Open, timely** |
| **Whole-building simulation surrogate** across arbitrary buildings | No general one; NREL still runs full EnergyPlus | **Open** |
| **Data-center plant energy-water** models/control | Only 3 of 64 RL cooling studies report WUE (unverified review); no open energy-water-carbon model; AZ water caps (Chandler, Marana) | **Open, fits CAREER** |
| LLM reasoning on raw BAS time series | Poor; best from summary statistics; no BAS time-series LLM | Open but secondary |

Funding signals: DOE Genesis Mission challenge "Reimagining Construction and Operation of Buildings" (incl. faulty
controls / O&M); ASHRAE/PNNL/NEMA AI Data Center Energy Performance Framework (June 2026, covers water); NAIRR. Building
efficiency (BTO/GEB) money is weaker; data-center energy-water is the safest buildings-adjacent topic.
Note: ASHRAE prohibits feeding its publications to AI tools, so don't build corpora on them.

## 3. Measured on this machine (the moat is real)

- Annual EnergyPlus 22.2 small office: 3.6 s; medium office: 5.3 s. 64 small offices in parallel: 5 s.
- **Closed-loop** (Python callback reads a sensor and writes a setpoint every timestep): 3.1 s per building-year.
- So ~50k–100k closed-loop building-years per **hour** on 128 threads, CPU only. Agents had guessed 20–50x slower.
  Ten million labelled building-years is about a week of CPU time; GPUs stay free for training.

## 4. Recommended program (one engine, three model papers, one benchmark)

```
            ┌──────────────────────────────────────────────────────────────┐
  Phase 0   │ HVAC-Gym data engine (CPU): ComStock-style sampler × HVAC     │
            │ topologies × climates × control policies × injected faults → │
            │ closed-loop trajectories + BAS-style point names + Brick graph│
            └───────────────┬──────────────────────────────────────────────┘
                            │
  Phase 1   ┌───────────────▼──────────────────────────────────────────────┐
  flagship  │ BAS-FM: point-agnostic, Brick/topology-conditioned,          │
            │ action-conditioned dynamics model (50–300M params).          │
            │ One masked objective → forecasting, virtual sensing, FDD,    │
            │ what-if (world model)                                        │
            └───┬───────────────────────┬───────────────────────┬──────────┘
                │                       │                       │
  Phase 2  Generalist control      Data-center plant       Benchmark + agent
           policy (offline RL /    energy-water-carbon     tool: "Claude + BAS-FM
           in-context) + first     model & control, hot-   vs Claude alone" on FDD,
           scaling study; enter    arid climates (CAREER)  what-if, control tasks
           NeurIPS competition
```

Why this ranking:

| Idea | Impact | Durability vs big tech | Feasible on 3×H100 | Novelty |
|---|---|---|---|---|
| HVAC-Gym data engine + fault/control benchmark | 8 | 9 | 10 | 7 |
| **BAS-FM** (Brick-conditioned dynamics FM) | 9 | 8 | 8 | 8 |
| Generalist control policy + scaling law | 8 | 8 | 8 | 7 |
| Data-center energy-water plant FM + control | 8 | 9 | 8 | 8 |
| Whole-building simulation surrogate (BEM-FM) | 9 | 8 | 7 | 8 |
| LLM (7–14B, GRPO) infers 223P/Brick from names **and trends** | 8 | 7 | 8 | 8 |
| HVAC/MEP drawing VLM | 7 | 5 | 7 | 7 |
| GRPO small LLM as supervisory controller | 6 | 5 | 8 | 6 |

Compute budget (estimates): data engine ~1–2 CPU-weeks; BAS-FM pretraining ~1–2k H100-hours (2–4 weeks on 3 GPUs,
DDP is fine without NVLink at this size); control and data-center follow-ons ~0.5–1.5k H100-hours each.

## 5. Risks and mitigations

- **Sim-to-real gap.** Mitigate with real held-out data: LBNL FDD lab/field sets, Google SBCS (11 buildings × 6 yrs),
  Mortar, BTS, and ideally UA campus BAS / a data-center partner. This is the main thing to secure early.
- **Scale may not help control** (B2B's result). That is itself a publishable finding; the dynamics FM still stands.
- **Competition:** Google Smart Buildings, Mila (Bacon, Berkes), Phaidra (closed), NREL. All small or closed; an open
  engine + model + benchmark is defensible.

## 6. Plan

1. Week 1–2: data engine v0 (small/medium office, VAV + RTU, 5 climates, 4 policy families, 10 fault types,
   Brick graphs, obfuscated point names). Validate and store as Parquet/Zarr.
2. Week 3–6: BAS-FM v0 training (GPUs needed), baselines (Chronos-2, per-building models), held-out buildings.
3. Week 6–10: control and data-center tracks; NeurIPS competition entry (final 2027-01-15).
