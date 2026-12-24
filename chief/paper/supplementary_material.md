---
title: "Supplementary material"
subtitle: "A provenance-tracked knowledge base of human-written text for building operations: acquisition method, licence evidence and evaluation"
---

**Supplementary Table S1.** Material identified and not collected, with the reason.

| Material | Reason | What would unblock it |
|---|---|---|
| ASHRAE standards, handbooks and guidelines; model codes; manufacturers' manuals; commercial training courses | copyright | not requested |
| Army Corps of Engineers ERDC/CERL technical reports (about 20 M tokens estimated) | robots.txt disallows AI crawlers by name | agreement of the library |
| ENERGY STAR buildings guidance | robots.txt disallows the collecting agent for the whole site | agreement of the programme |
| BCcampus open textbooks, including the BC Trades Access Common Core | robots.txt carries a no-AI-training signal; content is CC BY | agreement of BCcampus |
| OSHA publications; Army Corps engineer manuals; Air Force 32-series manuals | host refuses the project crawler | manual download by the authors |
| DTIC Distribution A reports | site under maintenance at collection time | later collection |
| Pressbooks open-textbook networks: eleven relevant CC BY books | hosts refuse the crawler; the export path is disallowed for robots | manual download of the six books that offer a PDF |
| National-laboratory guides (building re-tuning, commissioning, data-centre operation); Federal Energy Management Program guides written by laboratories; OSTI reports (about 100 M tokens estimated) | contractor authorship | permission letters |
| NHS England technical memoranda; World Bank repository; European Commission JRC repository | hosts answer the crawler with a challenge or a refusal | manual check |
| Natural Resources Canada; Singapore BCA; Hong Kong EMSD; IEA EBC annex reports; New Zealand EECA; UNEP U4E | terms require permission | permission |
| WHO; BC plumbing apprenticeship blocks; CREATE and BEST Center curricula; TU Delft and OpenLearn courses | non-commercial licences | not usable in the open tier |
| FDNY Certificate of Fitness study guides | all rights reserved | permission |
| OAPEN open-access books (42,938 catalogue records screened) | 32 English titles name a building system, almost all research monographs | set aside |
| An open textbook on boiler operation, power engineering or refrigeration service | none was found | |

**Supplementary Table S2.** Screening rules by source.

| Source | Kept | Left out |
|---|---|---|
| Whole Building Design Guide catalogue | guide specifications of the divisions an operator deals with (01, 07, 08, 11, 13, 14, 21 to 28, 33, 40 to 48); criteria by series (operation and maintenance, roofing, water, mechanical, electrical, fire, control-system cybersecurity) or a building-systems title; bulletins and guidance letters with a building-systems title | drawings, templates, space lists; retired specification sections; facility types such as airfields, piers and housing; seismic and residential provisions |
| NIST publications | title names a building system or operations topic; 1970 or later | journal articles, circulars, reference-data series |
| Veterans Affairs technical library | design manuals, commissioning and inspection manuals, alerts, studies, sustainability and telecommunication standards | drawings, space and equipment lists, specification change summaries |
| Federal Energy Management Program | guides and technical documents | meeting slides, publicity, fleet documents |
| FEMA building science library | titles about existing facilities, utilities or building systems | other titles |
| UK Health and Safety Executive | Legionella, pressure systems, gas, electricity, switchgear, asbestos, confined spaces, lifting, noise, lighting, ventilation, hazardous substances, isolation of plant, permits to work | offshore, mines, quarries, docks, diving, explosives, agriculture, single industries, priced publications |
| International Energy Agency | buildings, heat pumps, heating and cooling, district energy, demand flexibility, energy management, efficiency market reports, appliances, lighting, motors; and the PDF itself states CC BY 4.0 with no non-commercial clause | country studies, transport, gas, grids; reports whose PDF carries no statement |
| Modular Electronics Learning | electricity for maintenance, AC and polyphase circuits, transformers, motors, starters, drives, breakers, protection, relays and ladder logic, programmable controllers, sensors, measurement, process control, industrial networks | electronics design, radio, digital design, utility line protection, circuit simulation, programming; course paperwork |
| OSHA Technical Manual | indoor air quality, ventilation, heat stress, noise, pressure vessels, sampling, respiratory protection and related chapters | oil wells, petroleum refining, ethanol processing, robots, lasers, composites, demolition, excavation, lead in construction |
| LibreTexts Workforce | pages tagged CC BY, CC BY-SA or public domain | books whose first three pages carry a non-commercial tag; platform pages, title pages, indexes, glossaries |
| SkillsCommons, item level | CC BY; topic words in the title or subject; course content types | programme paperwork; other fields (nursing, information technology, aviation, machining, welding, diesel, robotics, hazardous-waste operations); quizzes, tests, videos, graphics; items issued in 2023 or later (set aside) |

**Supplementary Table S3.** Decisions on the 5,568 files inside SkillsCommons items that passed the item screen.

| File decision | Files |
|---|---|
| too short (under 1,500 characters of text) | 1,650 |
| paperwork, test or answer key, by file name | 1,610 |
| fewer than 8 building-plant terms per 1,000 words | 350 |
| PDF from a package without a sign that the grantee wrote it | 249 |
| same text as another kept file (hash, 60% of long lines, or 60% of 8-word shingles) | 216 |
| third-party text: encyclopaedia print or five or more encyclopaedia citations, page with three or more encyclopaedia links, blog or web article, share-alike statement in a CC BY item | 159 |
| copyright notice naming a third party, in the text, slide master, or page header or footer | 148 |
| no running text | 116 |
| paperwork by content | 98 |
| list of learning objectives | 90 |
| spreadsheet | 71 |
| federal publication attached to the item | 42 |
| document properties name a publisher, vendor or agency | 32 |
| personal document | 9 |
| kept | 728 |

**Supplementary Table S4.** Licence review of the second federal collection, by group (documents; tokens in millions).

| Group | Documents | Tokens | Tier A documents | Tier A tokens | Tier B documents |
|---|---|---|---|---|---|
| NIST reports | 739 | 28.36 | 579 | 21.26 | 160 |
| Defence guide specifications | 389 | 7.70 | 389 | 7.70 | 0 |
| Defence criteria | 141 | 5.41 | 141 | 5.41 | 0 |
| Other agencies in the design guide catalogue | 79 | 4.85 | 67 | 3.74 | 12 |
| Navy manuals | 75 | 3.64 | 67 | 2.98 | 8 |
| Veterans Affairs technical library | 134 | 2.40 | 112 | 1.26 | 22 |
| FEMA and Homeland Security in the catalogue | 29 | 2.37 | 7 | 0.45 | 22 |
| Laws, Environmental Protection Agency, other | 36 | 1.96 | 24 | 0.73 | 12 |
| Federal regulations | 50 | 1.85 | 50 | 1.85 | 0 |
| Federal Energy Management Program guides | 102 | 1.67 | 0 | 0.00 | 102 |
| FEMA library | 27 | 1.23 | 13 | 0.08 | 14 |
| General Services Administration criteria | 23 | 1.22 | 14 | 0.93 | 9 |
| Air Force and Air National Guard | 46 | 1.03 | 27 | 0.45 | 19 |
| Army Corps bulletins | 191 | 0.54 | 182 | 0.51 | 9 |
| NASA guide specifications | 50 | 0.51 | 50 | 0.51 | 0 |
| CDC and NIOSH | 107 | 0.42 | 107 | 0.42 | 0 |
| Defense Health Agency | 50 | 0.29 | 50 | 0.29 | 0 |
| General Services Administration core standards | 2 | 0.23 | 2 | 0.23 | 0 |
| Total | 2,270 | 65.7 | 1,881 | 48.8 | 389 |

**Supplementary Table S5.** The 26 topics under the coverage target (100,000 tokens from at least ten documents) in the audit of 7 December 2026.

| Topic | Tokens (thousand) | Documents |
|---|---|---|
| low delta-T | 0 | 0 |
| gas and chemical releases | 20 | 15 |
| point naming and semantic models | 24 | 10 |
| start-up and shutdown procedures | 28 | 20 |
| operator training | 34 | 22 |
| tenant and occupant relations | 37 | 10 |
| renewable energy procurement | 38 | 16 |
| setpoint resets | 40 | 18 |
| electric vehicle charging | 42 | 17 |
| operator rounds and logs | 46 | 16 |
| building performance standards | 50 | 9 |
| space management | 56 | 35 |
| root cause analysis | 61 | 29 |
| variable refrigerant flow systems | 61 | 21 |
| advanced control and machine learning | 66 | 16 |
| capital planning and renewal | 66 | 25 |
| common HVAC faults | 68 | 41 |
| staffing and workload | 68 | 33 |
| data quality | 77 | 35 |
| occupant comfort complaints | 77 | 38 |
| pandemic operation | 77 | 32 |
| chiller plant optimisation | 81 | 44 |
| alarm management | 86 | 23 |
| energy information systems | 88 | 15 |
| scheduling and optimal start | 100 | 35 |
| combined heat and power | 100 | 52 |

The last two round to 100 and are just under the target.

**Supplementary Text S6.** Prompts of the retrieval experiment.

System message, closed book: "You answer multiple-choice questions from an operator examination on plant
components, fluid flow, heat transfer and thermodynamics. Exactly one option is correct."

System message, with retrieval: the same, followed by "Reference passages are given before the question. They were
found by keyword search and may or may not be relevant; use them when they help."

User message, closed book: the question, the four options labelled A to D, and "Think it through, then finish with
a final line exactly of the form 'Answer: <letter>'."

User message, with retrieval: "Reference passages:", the five passages, each headed by its number and document
title, then "Question:" and the closed-book message.

The answer is the letter after the last "Answer:" in the output. An output without such a line counts as wrong.
