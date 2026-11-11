# swdocs collection report (2026-11-11)

2,476 records, 25.5 M chars (~6.4 M tokens, chars/4). Script `chief/collect/swdocs.py` (~30 s; `--clone`, `--only`).
Text: data/chief/text/swdocs.jsonl; manifest: data/chief/raw/swdocs/manifest.jsonl (licence quote per record).
pandoc via pypandoc_binary (3.9); equations kept as LaTeX; records capped ~150k chars.

Tiers: A 2,289 records (6.18 M tok) · A-SA BAC0 (LGPL-3, 0.03 M) · B 168 Modelica records that paraphrase ASHRAE G36 (0.17 M).

| Source | Version | Tokens |
|---|---|---|
| EnergyPlus Engineering Reference | v26.2.0 | 1.07 M |
| EnergyPlus I/O Reference | v26.2.0 | 2.11 M |
| Other EnergyPlus guides (EMS, Plant, Tips & Tricks, Essentials, Aux Programs) | v26.2.0 | 0.68 M |
| Modelica Buildings (tier A) | v14.0.0 | 1.02 M |
| Brick | v1.5.0 | 0.15 M |
| Haystack defs / Xeto | v4.0.0 / 3732ac5 | 0.30 M |
| RealEstateCore | v4.1.0 | 0.01 M |
| BuildingSync | v2.7.0 | 0.15 M |
| VOLTTRON + PNNL apps | v9.3.0 / 68aedb2 | 0.35 M |
| BOPTEST | v0.9.0 | 0.14 M |
| BACpypes / BACpypes3 / BAC0 | | 0.08 M |
| open-fdd | v5.0.8 | 0.19 M |
| sbsim | 7f3d004 | 0.01 M |

Excluded: OpenStudio user docs (no LICENSE), GPL bacnet-stack / Wireshark wiki (small, overlap), Modelica Obsolete and
revision logs, REC generated docs, Xeto sys libs, changelogs, autodoc stubs, notebook outputs.
Caveats: BACpypes3 has no LICENSE file (pyproject "MIT", classifier "BSD") - ask the maintainer; BOPTEST notebooks
duplicate each other (dedupe before training); Brick v1.5 has no typical-points data.
