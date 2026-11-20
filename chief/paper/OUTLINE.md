# Paper outline (draft v0, 2026-11-20)

Working title: **CHIEF: an open, licence-clean corpus, benchmark and emulator-grounded training recipe for small
building-operations language models**

Target: Energy and Buildings / Applied Energy / Advanced Engineering Informatics (full paper). Optional companion
data descriptor (Scientific Data) for the corpus alone.

## Claims (each needs a table or figure)
1. No open, licence-clean, competency-mapped building-operations corpus exists (review: 63/66 prior studies
   research-only data). -> Table 1 (prior work), Section 2.
2. We release one: L1-L4 (+L5 environment), 245 audited sources, licence tiers, provenance per record,
   mapped to 14 operator competencies. -> Table 2 (sources/tiers/tokens), Fig. 1 (pipeline), Fig. 2 (coverage
   heatmap: competencies x layers).
3. Generated data is faithful: judge audit on all 264k L2 items; agreement with per-item judge 98 %; human expert
   audit on a sample. -> Table 3.
4. A held-out benchmark (knowledge MCQ + open, calculations iid/ood-family, FDD diagnosis, EmuBAS agent
   episodes), decontaminated at document level + 13-gram passage overlap, with canary. -> Table 4.
5. EmuBAS as an examiner: counterfactual branching (deterministic replay + fork, ~2 s/branch) gives outcome-based
   rewards that separate good/bad/gamed behaviour. -> Fig. 3 (branch demo), Table 5 (baselines/adversarial).
6. Small models (1.5-8B) trained with corpus SFT + RL with verifiable rewards approach frontier models on knowledge
   and match/exceed them on emulated operation, running locally on CPU. -> Table 6 (main results), Fig. 4
   (performance vs model size / cost), Table 7 (ablation: CPT, SFT, +RL, per layer).
7. Limits: simulated operation, licence-driven gaps (ASHRAE excluded), English only, no physical tasks,
   human-in-the-loop required.

## Sections
1. Introduction - operator shortage, BAS edge constraints, why frontier labs won't build this (data, licence,
   deployment), contributions.
2. Related work - building LLMs (private Q&A, RAG), domain corpora (law, medicine, chemistry), FDD datasets,
   BAS emulators, RLVR.
3. Competency framework - T1-T14, crosswalk to O*NET (CC BY) and job-task analyses (labels only).
4. Corpus - sourcing and licence audit; collection; cleaning (relevance, exact + MinHash dedup); L2 generation and
   verification; L3 generators; L4 FDD tasks; statistics.
5. Benchmark - split, decontamination, formats and scoring, expert review.
6. EmuBAS environment - tool profile without labels, episodes and triggers, branching, reward components,
   anti-gaming checks.
7. Models and training - base models, CPT/SFT, rejection-sampled reasoning traces, GRPO, compute budget.
8. Results - main table, per-competency, calc iid vs ood, agent episodes, CPU inference cost.
9. Discussion - what transfers, failure analysis, licence lessons, path to field validation.
10. Release - HF datasets (tier A/A-SA shards, tier-B manifest), code, model cards, canary.

## Numbers so far
- Corpus L1: 217.2 M tokens after cleaning (papers 154 M, Stack Exchange 35 M, Wikipedia 12 M, federal 7.5 M,
  software docs 6.4 M, OER 2.2 M)
- L2: 83,542 passages -> 263,976 items (fact 146.7k, why 78.9k, judgement 15.8k, scenario 13.2k, procedure 9.3k);
  judge pilot 87.8 % supported, 9.9 % minor addition, 1.1 % unsupported, 1.1 % wrong
- L3: 50k problems, 26 families; test 2,600 (2,200 iid, 400 from 4 held-out families)
- L4: 11,040 train / 1,233 test FDD tasks, 14 systems (77 % of train simulated). Faulted test runs never appear
  in train (fixed a time-split leak that removed 1,314 train tasks; leak inflated a probe classifier 50 -> 62 %).
  Field RTUs appear only in test.
- L4 solvability: gradient-boosted classifier on prompt-visible window statistics, test MCQ accuracy 50.5 %
  (chance ~16 %); +hidden fault-free-reference deviations 57.7 % -> labels are recoverable from the prompt.
  Teacher (thinking) on completed samples ~41 % (probe running).
- Held-out: 712 documents, 7,215 candidate items; 126/2,124 passages excluded (>=30 % 13-gram overlap)
- Knowledge benchmark v1: 1,404 MCQ (831 fact, 573 why; all 14 competencies) + 363 open rubric items. Pipeline:
  convert -> passage-verified -> generality screen -> length-balanced distractors (overgenerate, select in code so
  key length rank is uniform) -> re-verified. Surface-cue baselines: longest 26.4 %, shortest 23.3 %,
  question-overlap 20.2 %, most-similar-option 31.3 % (chance 25 %). Before balancing: longest = key in 94 %.
- EmuBAS: same-seed runs bit-identical; fork branch 1.4-2.7 s; replay 60-110 s

## Open items needing the PI
- Expert review: 2-3 operators / FM faculty to grade ~300 benchmark items and ~50 agent episodes.
- Field validation: read-only BAS trend + alarm access for one campus building.
- Permission emails (SOURCES.md), Stack Exchange release policy, Elsevier key.
