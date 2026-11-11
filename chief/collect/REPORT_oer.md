# OER + O*NET collection report (2026-11-11)

Collector `chief/collect/oer.py` (`--only lii,lec,uh,hvac,simlabs,openstax,onet,tierb`). All tier A, CC BY 4.0, licence
checked at the source (quotes in data/chief/raw/oer/manifest.jsonl).

| Source | Records | Est. tokens | Version / pin |
|---|---|---|---|
| Kuphaldt, Lessons In Industrial Instrumentation | 295 sections | 1.12 M | LaTeX v2.32 |
| Kuphaldt, Lessons In Electric Circuits DC/AC/Digital (now CC BY 4.0, not DSL) | 31 ch. | 0.39 M | ibiblio 2023 |
| OpenStax University Physics / College Physics (thermo, fluids, E&M chapters) | 140 modules | 0.56 M | `db44eb99`, `f98d7a79` (before the 2026-03-19 NC switch) |
| UH Maui, Building Maintenance & Construction | 37 | 69 k | Pressbooks EPUB 2018 |
| Lee, Basic HVAC (LibreTexts CC BY mirror) | 36 | 16 k | |
| Sim Labs | 6 | 8 k | |
| O*NET 31.0, 8 occupations (tasks, DWAs, knowledge, skills, tech, work context) | 8 | 27 k | Aug 2026 |
| **Total** | 553 | ~2.2 M | |

Outputs: data/chief/text/oer.jsonl, onet.jsonl; chief/taxonomy/onet_tasks.json (181 tasks -> T1-T14, 40 uncertain;
T6/T9/T10 nearly absent in O*NET); chief/collect/manifest_oer_tierB.json (12 NC URLs, no text).
Gaps: BC Trades Common Core not collected (403, licence unverified); Basic HVAC self-test pages empty (H5P);
Kuphaldt Socratic worksheets (548 MB, CC BY) and Bar-Meir (GFDL) not yet collected; taxonomy tags are keyword
guesses to refine.
