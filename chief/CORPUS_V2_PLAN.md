# CHIEF corpus v2: gap audit and source-expansion plan

Written 2026-12-03. It follows the direction the PI set that day: a far more comprehensive corpus that covers every
aspect of building operations, built only from reliable human-written sources (no AI- or teacher-generated
knowledge), and published as its own paper with the discovery and collection method.

Current state of the corpus: `CORPUS_CARD.md`. Audit code and raw results: `audit/`.

---

## Part 1. Gap audit of corpus v1

### 1.1 Method
Three measurements, all reproducible from files in this repository.

1. **Inventory against collection.** Each entry of `sources/01`-`03` (`.json`) was matched to the collected
   records by source id, and the inventory's size estimate compared with the tokens actually collected.
2. **Competency by source authority.** Every passage of federal manuals and open textbooks carries competency
   tags (T1-T14) from the earlier Q&A step. The tags are used here only as a measuring tool. Passage tokens are
   split equally over a passage's competencies. Research papers, Wikipedia and Stack Exchange were only sampled in
   that step (40k, 10k and 20k passages), so their columns are lower bounds; the authoritative columns are complete.
3. **Topic audit.** 148 detailed operations topics, each with a search pattern (`audit/topic_audit.py`), were
   counted over all 196,712 passages. A passage counts for a topic when the pattern matches at least twice.

Source authority grades used throughout:

| Grade | Meaning | In v1 |
|---|---|---|
| G1 | Government and public-body manuals, standards, regulations, official guidance | federal group, 7.5 M tokens |
| G2 | Textbooks, training curricula and course material by named educators or institutions | open textbooks, 2.2 M |
| G3 | Official documentation of software, schemas and protocols | 6.4 M |
| G4 | Peer-reviewed research papers | 154.4 M |
| G5 | Community content (Wikipedia, Stack Exchange) | 46.7 M |

"Authoritative" below means G1 + G2.

### 1.2 Finding: most inventoried public-domain material was never collected

| Inventory file | Licence class | Sources | Estimated size | Sources collected | Collected |
|---|---|---|---|---|---|
| 01 federal manuals | public domain | 24 | 89 M | 13 | 7.0 M |
| 01 federal manuals | restricted or unclear | 10 | 122 M | 3 | 0.5 M |
| 02 labs and research | open licence | 6 | 61 M | (papers collected through OpenAlex instead) | |
| 02 labs and research | restricted or unclear | 30 | 759 M | 0 | 0 |
| 03 textbooks and reference | open licence | 14 | 12 M | 4 | 1.8 M |
| 03 textbooks and reference | restricted or unclear | 15 | 14 M | 2 | 0.4 M |

The estimates are the inventory's own and were not verified. Largest public-domain federal sources still
uncollected or barely collected:

| Source | Estimated | Collected |
|---|---|---|
| Army Corps ERDC/CERL reports through DTIC | 20 M | 0 |
| VA Technical Information Library | 12.5 M | 0 |
| DoD Unified Facilities Guide Specifications | 10 M | 0 |
| DoD UFC, current series | 8.5 M | 1.06 M |
| NIST building and controls publications | 7.5 M | 0.11 M |
| FEMA building science library | 4 M | 0 |
| CDC/NIOSH building water and air guidance | 4 M | 0.02 M |
| Navy criteria manuals and MIL-HDBKs | 2 M | 0 |
| USACE bulletins and TSEWG | 1.5 M | 0 |
| OSHA Technical Manual and guidance | 1.2 M | 0 |
| Air Force civil-engineering manuals | 1 M | 0 |
| GSA P100, criteria and SFTool | 1.8 M | 0 |
| NIH Design Requirements Manual | 0.5 M | 0 |

### 1.3 Finding: authoritative text per competency is small everywhere

Tokens of source text per competency, in millions.

| Competency | G1 | G2 | Authoritative | Documents | G3 | G4 (sample) | G5 (sample) |
|---|---|---|---|---|---|---|---|
| T1 building systems | 0.96 | 0.39 | 1.36 | 402 | 1.37 | 4.69 | 4.13 |
| T2 controls and BAS | 0.35 | 0.48 | 0.83 | 405 | 1.57 | 3.30 | 1.94 |
| T3 daily operations | 0.55 | 0.14 | 0.69 | 296 | 0.14 | 1.18 | 1.62 |
| T4 maintenance management | 0.88 | 0.06 | 0.94 | 242 | 0.03 | 0.97 | 0.80 |
| T5 troubleshooting and FDD | 1.21 | 0.46 | 1.67 | 475 | 0.66 | 3.68 | 5.33 |
| T6 IEQ and comfort | 0.14 | 0.03 | 0.17 | 126 | 0.18 | 6.84 | 0.78 |
| T7 energy management and M&V | 0.48 | 0.27 | 0.75 | 291 | 0.72 | 10.98 | 2.80 |
| T8 safety and compliance | 1.11 | 0.13 | 1.24 | 306 | 0.03 | 1.11 | 2.34 |
| T9 emergency and resilience | 0.24 | 0.02 | 0.26 | 134 | 0.01 | 0.49 | 0.37 |
| T10 commissioning | 0.35 | 0.03 | 0.38 | 159 | 0.30 | 1.35 | 0.32 |
| T11 planning and budget | 0.48 | 0.02 | 0.50 | 175 | 0.05 | 2.95 | 0.80 |
| T12 people and tenants | 0.11 | 0.01 | 0.12 | 93 | 0.00 | 0.85 | 0.11 |
| T13 sustainability | 0.10 | 0.01 | 0.12 | 78 | 0.06 | 5.09 | 0.91 |
| T14 data and digital tools | 0.17 | 0.09 | 0.26 | 207 | 0.97 | 7.84 | 0.32 |

"Documents" counts federal documents plus textbook sections. For scale: one 300-page manual is roughly 0.15 M
tokens. Six competencies have less authoritative text than two such manuals.

### 1.4 Finding: a third of detailed topics are close to empty

Of 148 topics:

| Authoritative text for the topic | Topics |
|---|---|
| under 10k tokens (about 25 pages) | 26 |
| under 25k tokens (about 60 pages) | 49 |
| under 50k tokens | 71 |
| under 100k tokens | 97 |
| fewer than 5 authoritative documents | 28 |
| fewer than 10 authoritative documents | 57 |

Topics under 25k authoritative tokens, by competency:

| Competency | Thin topics |
|---|---|
| T1 systems (9 of 38) | fan coils and unit ventilators, VRF, thermal storage, smoke control and dampers, lab and kitchen exhaust, data-centre cooling, healthcare and cleanroom spaces, EV charging, combined heat and power |
| T2 controls (5 of 16) | setpoint resets, demand-controlled ventilation, scheduling and optimal start, alarm management, point naming and semantic models |
| T3 daily operations (3 of 8) | operator rounds and logs, start-up and shutdown procedures, filters |
| T4 maintenance (0 of 9) | none; best-covered competency |
| T5 troubleshooting (3 of 7) | root-cause analysis, common HVAC faults, low delta-T |
| T6 IEQ (1 of 9) | thermal comfort |
| T7 energy (5 of 12) | demand response, metering and submetering, energy information systems, chiller-plant optimisation, energy management programmes |
| T8 safety (2 of 10) | fall protection, hot work and fire safety |
| T9 emergency (4 of 8) | emergency plans, freeze and extreme weather, gas and chemical releases, pandemic operation |
| T10 commissioning (1 of 6) | operator training |
| T11 planning (4 of 7) | capital planning, operating budgets, staffing, space management |
| T12 people (2 of 6) | tenant relations, service requests and help desk |
| T13 sustainability (5 of 6) | decarbonisation, greenhouse-gas accounting, low-GWP refrigerants, renewable procurement, building performance standards |
| T14 data and digital (5 of 6) | analytics and dashboards, digital twins and BIM, IoT sensing, data quality, advanced control |

Best covered (over 300k tokens): boilers, lubrication and alignment, transformers, codes and inspections,
switchgear, combustion, valves and dampers, commissioning process, water treatment, electrical testing, steam.
This is the profile of the military plant manuals the federal group is built on: strong on heavy plant and
electrical maintenance, weak on modern controls, energy analytics, tenant-facing work and sustainability.

For 33 topics research papers hold more than 50 times the authoritative text (thermal comfort 855x, digital twins
1,837x, machine-learning control 11,085x). On those topics the model would learn what researchers study, not what
an operator does.

### 1.5 Limits of this audit
- Patterns measure mention, not depth or correctness. A topic can be mentioned often and still lack a procedure.
- Competency tags come from an AI pass; they are a ruler here, not content.
- The 148-topic list was written for this audit. It should be reconciled with the job-task analyses in
  `sources/05` and reviewed by an operator before it is used in the paper.

---

## Part 2. Design of corpus v2

### 2.1 Rules
1. Every knowledge record is human-written and traceable to a named publisher, with the licence evidence stored.
2. Nothing written by a language model enters the corpus: no generated Q&A, no generated explanations, no
   generated benchmark questions. Models may be used as tools to measure or sort (tagging, deduplication checks),
   and each such use is declared.
3. Every record carries an authority grade (G1-G5) next to its licence tier.
4. Coverage is reported per topic against a published checklist, including the topics that open sources cannot fill.

### 2.2 Components

| Component | Content | Status |
|---|---|---|
| K. Knowledge text | G1-G3 documents as the core; G4 limited to review and applied O&M papers | to be rebuilt and expanded |
| Q. Human-written questions with answers | Review questions, self-tests and exam banks from training manuals and courses | new |
| C. Calculations | Program-generated problems with code-verified answers (current L3) | keep |
| D. Labelled operational data | Fault datasets with documented labels (current L4 data) | keep, task text from templates only |
| B. Benchmark | Held-out human-written questions from Q, calculations, fault data; expert-reviewed | to be rebuilt |
| R. Research-only register | Sources that cannot be redistributed: URL, licence, build script, no text | extend |

Moved out of the corpus and into the separate model study: the 249k generated Q&A items, the reasoning traces,
the teacher's emulator episodes and the AI-converted knowledge benchmark.

### 2.3 Recommended decisions on existing material
- **Wikipedia and Stack Exchange (G5):** leave out of the core release; keep as a clearly labelled optional shard.
- **Research papers (G4):** keep, but they should not dominate. Select review articles and applied operations
  studies, and report the corpus with and without them.
- **Non-commercial sources:** research-only register, never the open release.

---

## Part 3. Source expansion

Status words: **seen** = licence or reuse statement read on the publisher's page on 2026-12-03;
**check** = promising, statement not yet read; **risk** = a problem was found.

### 3.1 Phase A: finish what is already inventoried and public domain
The sources in the table of section 1.2, about 80 M tokens by the inventory's estimate. No new legal work is
needed beyond the per-document evidence rule already in use. Practical notes from the 2026-12-03 check:
- WBDG was rebuilt; listing now goes through `wbdg.org/api/sitemap/documents.xml` (3,812 documents). The old Army
  index pages are gone, which explains several "not found" manuals in the v1 report.
- DTIC public search and `apps.dtic.mil` were down for maintenance that day; retry before designing the route.
- Many `.mil` and `.gov` hosts refuse plain scripted requests but serve a normal browser.

**Status 2026-12-04: first pass done.** 2,346 documents, 67.1 M tokens collected (`collect/federal_a.py`,
report in `collect/REPORT_federal_a.md`). Topics meeting the proposed target rose from 50 to 117 of 148 (105
without NIST research reports). After the licence review of 2026-12-04 (`collect/LICENCE_REVIEW_federal_a.md`):
2,270 documents, 65.7 M tokens, of which 48.8 M tier A. Not reachable with the project crawler: OSHA, Air Force publishing, USACE
publications, DTIC (down); left alone because their robots.txt excludes AI crawlers: ERDC library, ENERGY STAR.
SFTool has been retired.

### 3.2 Phase B: new sources verified on 2026-12-03

**Status 2026-12-07: collection done for the reachable sources** (`collect/open_b.py`, `libretexts.py`,
`skillscommons.py`; report in `collect/REPORT_open_b.md`). Knowledge text: 416 documents, 7.96 M tokens (UK HSE, GOV.UK, NSW guides, Kuphaldt ModEL modules, Cleynen thermodynamics, 20 IEA
reports, 18 Australian HVAC factsheets and 14 OSHA Technical Manual chapters from Internet Archive copies, 5
LibreTexts Workforce books, 172 SkillsCommons course-material items of 0.99 M tokens kept from 16,174 after
screens for paperwork, topic and third-party files). Questions with answers: 3,839 Kuphaldt and 2,961 NRC. Set
aside: 30 SkillsCommons items issued in 2023 or later. Held for a PI decision: 3 BC trade books (first publisher signals no AI training). Not reachable with the
project crawler: Pressbooks networks, JRC repository, World Bank repository, NHS England; left alone because of
its robots.txt: BCcampus. OAPEN swept and found thin.

**United States government**

| Source | What it adds | Volume seen | Reuse status |
|---|---|---|---|
| NRC Generic Fundamentals Examination banks | Multiple-choice questions with answers on valves, sensors, controllers, pumps, motors, heat exchangers, breakers, thermodynamics | PWR 1,412 pages, BWR 1,398 pages | seen: not subject to copyright, no restrictions on use |
| DOE technical standards and handbooks | Facility maintenance management, conduct of operations, electrical safety, air cleaning, fire protection; archived good-practice guides on lockout/tagout, logkeeping, maintenance planning, post-maintenance testing, calibration | 151 current + 435 archived entries; relevant subset to select | check: no statement on the list pages |
| OSHA Technical Manual and publications | Indoor air quality, ventilation, noise, heat stress, pressure vessels; lockout/tagout booklets | 1,222 publications | seen: Department of Labor material may be reproduced without permission |
| NIOSH and CDC guidance | Filtration and air cleaning, Legionella toolkit | per-publication pages | seen: may be freely used or reproduced |
| USACE Engineer Manuals | Legionellosis in building water systems, lubricants, pumping-station equipment, safety | about 150 manuals, a handful relevant | check: cover statements not read |
| USACE Public Works Technical Bulletins | Boiler, cooling and industrial water treatment | 137 bulletins, few relevant | check |
| NIST SP 800-82 r3 | Security of control systems | 1 guide | seen: may be distributed or copied |
| FEMA building science publications | Emergency power, flood, wind, resilience | 391 items, list downloadable as CSV | check |
| GSA Commissioning Guide (2020) | Commissioning process for federal buildings | 1 guide | check |
| Bureau of Reclamation FIST manuals | Mechanical and electrical maintenance, maintenance scheduling, commissioning | 61 volumes | risk: disclaimer says internal use; one volume reprints a copyrighted table |
| Navy NAVEDTRA training courses (e.g. Utilitiesman) | Boilers, steam, refrigeration, air conditioning, water treatment, with review questions | Utilitiesman Basic part 1 is 600 pages | risk: marked public release, but the same page says it contains copyrighted material; no official index found |
| EPA WaterSense at Work | Water efficiency for mechanical systems | 42 section PDFs | risk: wording limits use to non-commercial purposes |

**Outside the United States**

| Source | What it adds | Volume seen | Reuse status |
|---|---|---|---|
| UK Health and Safety Executive | Legionella (L8, HSG274), pressure systems, gas, electricity at work, ventilation, asbestos | 93 HSG guides, 53 codes of practice | seen: Open Government Licence v3.0 |
| GOV.UK | Facilities-management standards FMS 001/002, GovS 004 property standard, school ventilation bulletin BB101 | a few documents each | seen: Open Government Licence v3.0 |
| NHS England Health Technical Memoranda | Healthcare ventilation, water, electrical services | large series | seen for older issues; 2021 and later carry no notice: check each |
| New South Wales government | HVAC optimisation guide (118 pages), compressed air, industrial refrigeration, metering, lighting | at least 10 guides | seen: CC BY 4.0 |
| European Commission and JRC | Technical reports on building energy | repository search | seen: CC BY 4.0 for EU-owned content; check each PDF |
| International Energy Agency | Energy efficiency, heat pumps, cooling, buildings reports | per report | seen: most reports CC BY 4.0 |
| World Bank and Asian Development Bank | Building energy management reports | per record | seen: only items individually marked CC BY |
| Australian federal HVAC factsheets | Chillers, boilers, air handlers, commissioning and tuning, coil cleaning | at least 7 pages | check: sites timed out |

**Textbooks and training curricula**

| Source | What it adds | Volume seen | Reuse status |
|---|---|---|---|
| SkillsCommons (US Department of Labor grant materials) | Community-college courses: HVAC/R, boilers, motor controls, industrial and facilities maintenance, building automation, energy management | 16,174 items; keyword hits include HVAC 536, refrigeration 440, PLC 330, industrial maintenance 357, boiler 127 (overlapping, and about a third are programme paperwork) | seen: CC BY 4.0 site-wide, confirmed on 99 of 100 sampled items; working API |
| Kuphaldt Socratic worksheets and ModEL modules | Questions with answers on electricity, motor control, transformers, PLCs, sensors, measurement and control | 253 worksheets, about 220 modules | seen: CC BY 3.0 US and CC BY 4.0 |
| BC Trades Access Common Core | Safety, tools, electrical fundamentals, with self-tests and answer keys | Lines A-E | seen: CC BY 4.0 |
| Pressbooks networks (BCIT, NSCC, OpenWA, Open Oregon, Sask Polytech) | Motor control, PLCs, sensors, troubleshooting motors, basic electricity | about 10 relevant books | seen: CC BY 4.0 or CC BY-SA 4.0 per book; every network has a listing API |
| Cleynen, Engineering Thermodynamics | 96 problems with solutions | 1 book | seen: CC BY-SA |
| Open-access book directories (DOAB, OAPEN) | Research-level volumes on HVAC and building energy | to be swept from the metadata dump | check per title; many are non-commercial |

### 3.3 Ruled out or research-only
- **Canada (NRCan, PSPC):** commercial redistribution needs written permission. The earlier assumption that the
  open government licence applies was wrong.
- **Singapore BCA, Hong Kong EMSD, IEA EBC annex reports, New Zealand EECA, UNEP U4E:** reproduction prohibited
  or permission required.
- **WHO:** non-commercial share-alike only.
- **FDNY Certificate of Fitness study guides:** all rights reserved.
- **BC plumbing apprenticeship blocks, CREATE and BEST Center curricula, TU Delft and OpenLearn courses:**
  non-commercial.
- **No open textbook on boiler operation, power engineering or refrigeration service was found anywhere.** This
  is a real hole; the nearest open substitutes are the Navy training courses (risk) and SkillsCommons courses.

### 3.4 Phase C: permissions and the research-only register
Still the most operator-relevant unresolved material, unchanged from `SOURCES.md`: PNNL Re-tuning, FEMP guides
by contractors, LBNL commissioning and data-centre resources, OSTI national-lab reports (about 100 M tokens
estimated), ICEBO proceedings. These need letters from the PI. ASHRAE, manufacturer and code text stays
excluded; the register lists them by URL so the gap is documented.

### 3.5 Which gaps the new sources address

| Thin area (section 1.4) | Sources expected to help | Still open after expansion |
|---|---|---|
| Controls sequences, resets, alarm management | SkillsCommons automation courses, GSA commissioning guide, NIST publications, VA library | Likely yes: the reference text is ASHRAE Guideline 36 |
| Operator rounds, logs, start-up and shutdown | DOE conduct-of-operations and good-practice guides, Navy training courses | |
| Emergency response, freeze, power loss | FEMA, CISA resilient power guide, DOE standards, HSE | |
| Water hygiene, air cleaning | HSE, CDC/NIOSH, USACE Legionellosis manual, NHS memoranda | |
| Energy metering, programmes, demand response | FEMP guides, NSW guides, IEA, ENERGY STAR, JRC | Chiller-plant optimisation remains thin |
| Planning, budgeting, staffing, tenant relations | GOV.UK facilities-management standards, GSA, VA | Likely yes: this knowledge lives in IFMA and BOMA material |
| Sustainability, refrigerant transition, performance standards | IEA, JRC, EPA, state energy offices | Depends on per-document licences |
| Healthcare, laboratories, data centres | NHS memoranda, VA library, NIH manual, LBNL data-centre guides (permission) | |
| Human-written questions with answers | NRC banks, Kuphaldt, BC trades, SkillsCommons assessments, Cleynen | Building-specific exam questions remain scarce |

---

## Part 4. Method for the corpus paper

The paper needs a discovery and selection protocol that another group could repeat. Proposed:

1. **Scope definition.** The competency framework (T1-T14) and the topic checklist, reconciled with the public
   job-task analyses and reviewed by practitioners.
2. **Systematic discovery.** Four routes, each logged with date, query and hit counts:
   publisher registries (government publication indexes, standards lists);
   open-education repositories through their APIs (SkillsCommons, Pressbooks networks, OAPEN metadata);
   citation chasing from documents already collected (manuals cite other manuals);
   targeted search for each thin topic of section 1.4.
3. **Screening.** Inclusion criteria: human-authored, identifiable publisher, operations relevance, English.
   Exclusion reasons recorded per source. Report a flow diagram: identified, screened, licence-cleared, collected,
   retained after cleaning.
4. **Licence evidence.** The reuse statement is read at the source and stored with URL and date. Site-wide
   statements and per-document statements are distinguished; embedded third-party material is removed and counted.
5. **Authority grading.** G1-G5 assigned by publisher type under written rules.
6. **Extraction and cleaning.** Text extraction with page-level quality checks, table handling, OCR where needed,
   exact and near-duplicate removal, with loss counts at every step.
7. **Coverage measurement.** The audit of Part 1 rerun on the new corpus: tokens and documents per topic and
   grade, before and after.
8. **Human verification.** Practitioner review of a random sample for extraction quality and relevance, and of the
   whole benchmark.
9. **Release.** Open shards by licence, the research-only register, the audit code, a datasheet.

### Acceptance targets (proposed)
- Every topic has at least 100k authoritative tokens from at least 10 documents, or is listed as an open-licence
  gap with the sources that would fill it.
- Authoritative text (G1 + G2) is at least half of the core knowledge text, against 4.5 % now.
- At least 10,000 human-written questions with answers, with their source and licence.
- Zero model-written records in any released component.

---

## Part 5. Order of work

1. Phase A collection: rebuild the WBDG listing, then the uncollected public-domain federal sources.
2. Component Q first wave: NRC banks, Kuphaldt worksheets and modules, BC trades self-tests.
3. Phase B collection: SkillsCommons (filtered to course content), HSE, DOE standards, OSHA, NSW, GOV.UK.
4. Rerun the audit; choose targeted searches for the topics still thin.
5. Reconcile the topic checklist with the job-task analyses; practitioner review.
6. Rebuild the benchmark from held-out human-written questions.
7. Datasheet, flow diagram and paper draft.

### Needs the PI
- Permission letters for Phase C sources.
- A decision on the "risk" sources: Navy training courses, Reclamation FIST manuals, EPA WaterSense.
- Two or three practitioners for the checklist and benchmark review.
- Agreement on the recommended decisions in section 2.3.
