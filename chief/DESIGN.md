# CHIEF: an open corpus and small model for building operations (working name)

The name comes from the building's *chief engineer*, the person who runs the plant, knows every system and
decides what to fix first. The goal is a model that knows and reasons like one. It is small enough to run on a
BAS server or a normal laptop, with no cloud and no API keys.

Deliverables: (1) the corpus (main contribution, reusable with any model), (2) a held-out benchmark,
(3) fine-tuned small models, (4) journal paper, (5) GitHub + Hugging Face release.

## Why the corpus is the novelty
- No open, license-clean corpus covers *building operations* end to end: energy management, equipment, building
  physics, controls, maintenance, IAQ, safety and data reasoning. Existing building-LLM work uses small private
  Q&A sets or scraped text with unclear rights (see sources/05).
- The corpus is organised by a **competency framework**: the job-task analyses of real occupations (facility
  manager, building operator, energy manager, commissioning professional, auditor). This allows us to
  measure coverage ("what fraction of a building operator's job tasks does the corpus teach?") and test each
  competency.
- Every record carries provenance and license, so others can filter, rebuild or extend it.

## Layers
| Layer | Content | Source of truth | Use |
|---|---|---|---|
| L1 Knowledge text | Curated documents: federal O&M manuals, DOE handbooks, national-lab guides, open textbooks, Wikipedia/Stack Exchange subsets, software/standard docs | Licensed source text | Continued pretraining |
| L2 Grounded instructions | Q&A, explanations, procedures, checklists generated from L1 passages by an open-weight teacher, with citations to the passage | L1 passage + verification pass | Supervised fine-tuning |
| L3 Calculations | Programmatically generated engineering problems: psychrometrics, heat transfer, fan/pump laws, chiller/boiler efficiency, loads, utility bills, M&V regression, water use | Exact answers from code (PsychroLib, CoolProp, own solvers) | SFT + RL with verifiable rewards |
| L4 Data reasoning | Trend windows, alarms and meter data from real datasets (LBNL FDD, RP-1312, BTS, BDG2 ...) and Virtual-BAS / DC-Gym: diagnose, triage, explain, estimate | Dataset labels / simulator ground truth | SFT + RL |
| L5 Agentic operation | Multi-step tool use in Virtual-BAS: read points, check trends, change setpoints, write work orders | Simulator outcome (comfort, energy, fault cleared) | RL |
| L6 Benchmark (held out) | Exam-style knowledge by competency, calculations, scenario judgement, data diagnosis, agent tasks; canary string | Code / labels / expert review | Evaluation only |

## Rules
- Public release contains only redistributable material (public domain, CC0, CC BY, CC BY-SA, permissive
  software docs). NC/ND sources go into a separate research-only manifest (URLs + scripts, no text).
- Copyrighted standards (ASHRAE, ICC codes) are not copied. Concepts are taught from public-domain material
  that covers the same physics and practice, and their policy is recorded in sources/05.
- The teacher for generated data is an open-weight model run locally (licenses allow training on outputs).
  Closed-API outputs are not used for training data.
- The benchmark is decontaminated against the corpus (n-gram and embedding checks) and carries a canary GUID.

## Status
- [x] Source inventory: 245 sources (sources/01-06), synthesis and licence tiers in SOURCES.md
- [x] Competency taxonomy T1-T14 (draft, SOURCES.md)
- [x] Download + extraction pipeline: 6 collectors, cleaning (relevance filter, exact + MinHash dedup):
      217.2 M tokens (papers 154 M, Stack Exchange 35 M, Wikipedia 12 M, federal 7.5 M, software docs 6.4 M, OER 2.2 M)
- [x] L3 calculations: 26 families, 50k problems (chief/gen/calc.py)
- [~] L2 grounded Q&A: DeepSeek-V4-Flash teacher (chief/serve/teacher.sh), 83.5k passages running from 2026-11-16
      (~28 h, ~3.6 items/passage, evidence-quote check + relevance >= 2)
- [x] L2 faithfulness judge (chief/gen/judge.py). Pilot audit, 720 items: supported 87.8 %, minor correct
      addition 9.9 %, unsupported 1.1 %, wrong 1.1 % (mostly misread PDF tables); 11 % of questions not fully
      self-contained. Plan: judge all items after generation, keep supported + minor_addition.
- [ ] Generators for L4-L5
- [ ] Benchmark v0
- [ ] Baselines: small open models (1.5-8B) vs frontier, CPU inference cost
