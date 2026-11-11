# CHIEF corpus: source plan (synthesis of sources/01-06, 2026-11-11)

Detailed per-source tables, license evidence and download routes: `sources/0*_*.md` and `.json` (245 entries).

## License tiers
| Tier | Rule | Release |
|---|---|---|
| A | Public domain (US federal employee works, "distribution unlimited"), CC0, CC BY, permissive software docs (BSD/MIT/Apache/AFL) | Text in the public corpus |
| A-SA | CC BY-SA (Wikipedia, Stack Exchange, BDG2), GFDL, GPL docs | Public, but in separate share-alike shards |
| B | NC/ND licences, "no cost" or contractor-authored lab reports without a licence, free-to-read proceedings | Research-only: URL manifest + build scripts, no text. Ask publishers for permission |
| C | ASHRAE (standards, Handbook, AEDGs, Guideline 36 text: ASHRAE forbids entering its content into AI tools), ICC codes, trade-press sites, manufacturer manuals, NIBS/WBDG articles | Excluded |

## Knowledge text (L1), estimated after curation
| Source group | Tier | Tokens | Notes |
|---|---|---|---|
| DoD UFC / UFM / UFGS, Army TM 5-6xx, NAVFAC MO manuals | A | 30-40 M (federal total incl. below) | "Approved for public release"; strip copyrighted excerpts marked at point of use. legacy.wbdg.org indexes |
| NIST (APAR, FDD, NZERTF), EPA IAQ (BAQ, I-BEAM, Tools for Schools), ENERGY STAR, eCFR (OSHA, refrigerant Sec. 608), CDC Legionella, EIA CBECS docs | A | (in the above) | NIST: foreign rights reserved, note in licence |
| DOE Fundamentals Handbooks (thermo, heat transfer, fluids, mechanical, electrical, I&C) | A (verify) | 3-5 M | DOE-authored standards |
| CC BY research papers (OpenAlex filter: 30.7k CC BY building-operations works; MDPI, Elsevier OA, arXiv) | A | 60-90 M | Quality filter; drop low-quality conference series |
| EnergyPlus docs (repo LaTeX), Modelica Buildings, Brick, Haystack, RealEstateCore, BuildingSync, VOLTTRON, BOPTEST, BACpypes | A | 15-20 M | Filter docstrings paraphrasing Guideline 36 |
| Open textbooks: Kuphaldt *Lessons in Industrial Instrumentation*, *Basic HVAC* (Lee), UH *Building Maintenance & Construction*, OpenStax physics pinned before the 2026-03-19 NC switch | A | 4-6 M | |
| O*NET 31.0 task/knowledge statements (8 occupations) | A | <1 M | Taxonomy + task text |
| Wikipedia (6-10k articles from 35 seed categories) | A-SA | ~12 M | Use dump category tables |
| Stack Exchange (DIY hvac/electrical/plumbing, Physics thermo, EE motors, Engineering: ~75k questions) | A-SA | ~60 M | Community CC BY-SA mirror; official dump terms now forbid LLM training: disclose in paper |
| **Public total** | | **~180-230 M** | |
| OSTI DOE Building Technologies reports (5,582 full-text), PNNL Re-tuning, FEMP O&M Best Practices Guide, LBNL (NC), NLR (ex-NREL) | B | ~100 M | Ask PNNL/LBNL/DOE for a corpus licence; per-PDF rights check |
| ICEBO/ESL (Texas A&M), Purdue Herrick, IBPSA, ACEEE proceedings; MIT OCW, LibreTexts NC books | B | 50+ M | Permission requests |

## Operational data (L4 grounding)
| Dataset | Tier | Use |
|---|---|---|
| LBNL FDD datasets (7 systems, 257 labelled states, incl. RP-1312 lab AHU) | A (CC BY) | Fault diagnosis tasks |
| BTS / Brick-by-Brick (3 real buildings, >10k Brick points) | A (CC BY) | Point tagging, trend reasoning (pickles: convert in a sandbox) |
| LBNL Building 59, NIST NZERTF / heat-pump faults | A | Trend reasoning, FDD |
| DC DGS HVAC work orders, equipment condition ratings | A (verify) | Work-order NLP, maintenance planning |
| NYC LL87 audits, Boston BERDO, DC benchmarking, CBECS | A | Energy management, audit reasoning |
| Google Smart Buildings (6 years real telemetry), Mortar (~90 buildings), ORNL VAV faults | B (licence unclear) | Derived tasks only until maintainers confirm |
| EmuBAS (Virtual-BAS) and DC-Gym simulations | A (own, MIT) | Alarm logs, commissioning issues, agentic tasks: the gaps no public data covers |

Every task carries `data_origin` = simulated / lab / field.

## Competency taxonomy (T1-T14)
Original wording, crosswalked to DOE/NIBS job task analyses (labels only), O*NET (CC BY), IFMA, BOC, CEM, ASHRAE
certification outlines. Full mapping in sources/05.
T1 building systems · T2 controls & BAS · T3 daily operations & rounds · T4 maintenance management ·
T5 troubleshooting & FDD · T6 IEQ & comfort · T7 energy management, utility analysis & M&V · T8 safety & compliance ·
T9 emergency & resilience · T10 commissioning & retro-commissioning · T11 planning, budgeting & capital renewal ·
T12 people, communication & tenant relations · T13 sustainability & decarbonisation · T14 data & digital tools.

## Novelty claim (from the prior-work survey, sources/05)
Existing building-LLM work is narrow (one site, ~80 questions), unreleased, or design-focused (AEC knowledge,
industrial assets); a 2026 review found 63 of 66 studies research-only. No open, licence-clean,
competency-mapped building-operations corpus with a benchmark exists.

## Actions needing the PI
1. Permission requests (the most operator-relevant text is in tier B): PNNL (Re-tuning), LBNL (OpenBuildingControl
   spec, FDD docs, eScholarship), DOE/FEMP (O&M guide), Texas A&M ESL (ICEBO), Purdue (Herrick), Google (Smart
   Buildings data licence), Mortar maintainers.
2. Decide the Stack Exchange policy (CC BY-SA licence vs. new download terms).
