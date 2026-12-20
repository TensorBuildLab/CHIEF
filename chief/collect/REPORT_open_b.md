# Phase B collection report: new openly licensed sources (started 2026-12-04, in progress; updated 2026-12-05)

Plan: `chief/CORPUS_V2_PLAN.md` section 3.2. Collectors: `chief/collect/open_b.py` (documents),
`kuphaldt_qa.py` (questions with answers), `skillscommons.py` (course materials, long crawl).
Same crawling rules as Phase A: identified crawler, robots.txt obeyed, rate limits, no browser impersonation,
TLS verification on.

## Collected so far

| Source | Licence | Documents | Tokens (M) | Evidence |
|---|---|---|---|---|
| UK Health and Safety Executive, HSG guides and L-series codes of practice | Open Government Licence v3.0 | 76 | 2.46 | HSE copyright page; statement inside 34 documents, the rest point to that page |
| GOV.UK property and facilities-management standards, school building bulletins | Open Government Licence v3.0 | 12 | 0.33 | GOV.UK terms; statement inside 8 documents |
| New South Wales Government energy guides (HVAC optimisation, compressed air, refrigeration, lighting, metering, batteries) | CC BY 4.0 | 20 | 0.37 | site copyright page |
| Kuphaldt, Modular Electronics Learning (ModEL) modules | CC BY 4.0 | 78 | 2.28 | project index page; statement inside 77 modules |
| Cleynen, Engineering Thermodynamics (2025 international edition) | CC BY-SA 4.0 | 1 | 0.16 | book site and statement inside the book |
| International Energy Agency reports on buildings, heat pumps, efficiency, demand flexibility, district energy (2022-2026) | CC BY 4.0 | 20 | 0.80 | statement inside every kept report; IEA notice for CC-licensed content |
| Australian Government HVAC factsheets (air handling units, chillers, boilers, building management systems, commissioning and tuning, coil cleaning, thermal storage, metering and others) | CC BY 4.0 | 18 | 0.05 | energy.gov.au copyright page, read in a browser; files from the Internet Archive |
| OSHA Technical Manual chapters (indoor air quality, ventilation, heat stress, noise, pressure vessels, sampling, respiratory protection and others) | US Government work | 14 | 0.28 | Department of Labor copyright page, read in a browser; pages from the Internet Archive |
| **Subtotal** (`data/chief/text/open_b.jsonl`) | | **239** | **6.7** | 238 tier A, 1 tier A-SA |
| LibreTexts Workforce books (`open_b_libretexts.jsonl`, section below) | CC BY, CC BY-SA | 5 | 0.25 | licence tag on every page |
| SkillsCommons course materials (`open_b_skillscommons.jsonl`, section below) | CC BY | 172 | 0.99 | repository item record; statement inside files of 87 items |
| **Knowledge text total, Phase B** | | **416** | **7.96** | 413 tier A, 3 tier A-SA |
| Kuphaldt, Socratic Electronics worksheets (`data/chief/qa/kuphaldt_socratic.jsonl`) | CC BY 3.0 US | 3,839 questions | 0.96 | index page and each question file |
| NRC Generic Fundamentals Examination question banks, BWR and PWR (`data/chief/qa/nrc_gfe.jsonl`) | US Government work, no restrictions (NRC site disclaimer) | 2,961 unique multiple-choice questions | | NRC site disclaimer |

NRC questions (`nrc_gfe.py`): the four files (Word and PDF for each bank) were downloaded by the PI on 2026-12-04
because nrc.gov refuses the project crawler. The Word files are parsed; the PDFs give the topic names and a
cross-check. BWR 2,149 and PWR 2,142 questions parsed; 1,330 appear in both banks and are kept once.
2,950 of 2,961 are complete (stem, four options, answer key). Every question ID in the PDFs was found except
B3771, and every answer key that could be compared matches the PDF (4,291 compared). 444 questions refer to a
drawing (the drawings are in the Word files and are not yet extracted) and 529 contain a table, whose cells are
joined with " | ". 1,671 questions are on topics shared with building plant (sensors and detectors 275, pumps 231,
motors and generators 144, breakers and relays 128, fluid statics and dynamics 128, steam 123, heat exchangers
and condensers 120, controllers and positioners 117, valves 116, heat transfer 85, demineralizers 80,
thermodynamics 124); 1,279 of those are complete and need no drawing. The other 1,290 are reactor physics and
are flagged `building_relevant: false`. Incomplete records: B5201, B7772, B3419, B1425, B7626, B667, B5334,
B590, P3808, P25, P1429. The questions are framed for nuclear plants (some name reactor systems), which a
building-operations benchmark has to take into account.

ModEL modules (added 2026-12-05): the index lists 205 PDF files. 78 topical modules are kept by file name
(electricity for maintenance, AC and polyphase circuits, transformers, motors, starters, variable-frequency
drives, breakers, overcurrent protection, relays and ladder logic, PLCs, sensors, measurement, process control,
closed-loop and PID control, serial, Ethernet and Modbus networks, digital security). 91 modules are out
(electronics design, radio, digital design, utility line protection, circuit simulation, programming languages)
and 36 files are course paperwork, a software manual or schematics. Every module repeats the same chapters on
teaching method, tools, the licence text and version history, and some hold frame-by-frame animations: these
chapters are cut by the PDF outline before extraction (2,888 of 10,635 pages), and 200 lines that still occur
word for word in ten or more modules are removed afterwards (2.56 M of 11.69 M characters). The modules contain
questions without answers, so they count as knowledge text, not as question-and-answer material.

IEA reports (added 2026-12-05): the site's sitemap lists 1,535 report pages. 74 pass a title screen (buildings,
heat pumps, heating and cooling, district energy, demand flexibility, energy management, efficiency market
reports, appliances, lighting, motors); country studies, transport, gas, grids and one-page milestone notes are
out. 66 of the 74 pages list a PDF. Every page states CC BY 4.0 in its structured data, including reports from
2009 to 2021 whose PDFs carry no such statement, so the page is not trusted on its own: a report is kept only
if the PDF itself states CC BY 4.0 and contains no non-commercial statement. 20 reports pass (all 2022 or
later); 44 are excluded for lack of a statement or, in one case (Key Questions on Energy and AI), because an
annex is CC BY-NC-SA; one file is in Chinese and one has no text. The IEA notice adds conditions that the
corpus card has to carry: credit in the IEA's format, third-party components and photographs are not licensed,
and a derived work must state that it is not endorsed by the IEA. These are policy and market reports: they
serve the energy-programme and refrigerant-transition topics, not day-to-day operation.

Internet Archive route (added 2026-12-05): energy.gov.au and osha.gov allow crawlers in robots.txt (read in a
browser) but their servers reset or refuse every non-browser client. The live sites were not requested; the
latest capture of each file held by the Internet Archive was taken instead, as for the VA documents in Phase A.
Australia: 18 PDF factsheets of the HVAC High Efficiency Systems Strategy, captures of 2019 to 2025. They are
short (2 to 4 pages). The file named "guide best practice" is a two-page factsheet about the Guide to Best
Practice Maintenance and Operation of HVAC Systems for Energy Efficiency; the full guide is not on that page and
is still to be located. OSHA Technical Manual: 23 chapters archived (captures of 2026), 14 kept by chapter
title; out: oil wells, petroleum refining, ethanol processing, robots, lasers, composites, demolition,
excavation, lead in construction. The manual's Legionnaires' disease chapter is not among the archived
addresses.

Cleynen: one 338-page textbook with solved problems. The author states that the English edition is translated
from his French original; the book does not say how the translation was made. The 96 problems with solutions
are in the text and are not yet split out as question records. robots.txt of the site states
`Content-Signal: ai-train=yes`.

Kuphaldt questions: each record is the author's question, answer and teaching notes with TeX layout removed;
nothing is rewritten. 1,160 are usable as text with an answer; 2,656 refer to a figure (the figures are in the
archive as EPS files and are not yet converted); 399 have no substantive answer. They cover DC and AC circuits,
motors, transformers, PLCs and instrumentation, and include electronics topics that a building-operations
screen will later remove.

HSE screening: 162 files listed, 77 kept by title (Legionella, pressure systems, gas, electricity, switchgear,
asbestos, confined spaces, lifting, noise, lighting, ventilation, COSHH, isolation of plant, permit to work),
85 out (offshore, mines, quarries, docks, diving, explosives, agriculture, single industries, or no free PDF).
A UK Crown copyright line is treated as the licence statement, not as a third-party flag; 61 pages crediting
other owners were dropped.

## Effect on the topic audit (2026-12-05)
The audit of `chief/audit/topic_audit.py` was rerun on v1 authoritative passages, the Phase A text after the
licence review, and the Phase B text of `open_b.jsonl` (LibreTexts and SkillsCommons not yet included); result in
`chief/audit/topic_audit_2026-12-05_after_phaseB.json`. Topics meeting the proposed target (100k tokens from at
least 10 documents): 50 in v1, 117 after Phase A, 121 of 148 now. Newly met: water chemistry testing, energy
audits, confined spaces, IoT and wireless sensing. Topics under 25k tokens: 49, 4, 3. The 27 topics still under
target are operations practice (start-up and shutdown, operator rounds and logs, setpoint resets, alarm
management, chiller plant optimisation, low delta-T, common HVAC faults, root cause analysis), management
(tenant relations, staffing, space management, capital planning, operator training) and newer subjects (VRF,
EV charging, building performance standards, point naming, advanced control). Phase B sources added little to
these: they are the topics whose reference texts are ASHRAE, manufacturer, IFMA and BOMA material or
national-laboratory guides that need permission (Phase C).

Rerun on 2026-12-07 with the Australian factsheets, the OSHA Technical Manual chapters, LibreTexts and
SkillsCommons added (`chief/audit/topic_audit_2026-12-07_after_phaseB_all.json`): 122 of 148 topics meet the
target (newly met: demand controlled ventilation); topics under 25k tokens stay at 3. The additions deepen
topics that were already covered: troubleshooting guidance (+111k tokens, 29 more documents), actuators,
valves and dampers (+93k), PPE and hazard communication (+93k), electrical testing (+60k), lockout/tagout
(+52k, 21 more documents), transformers (+52k), electric motors (+48k), refrigeration (+41k). The 26 topics
still under target are the same operations-practice, management and newer subjects as before; the lowest are
low delta-T (0), gas and chemical releases (20k), point naming and semantic models (24k), start-up and shutdown
procedures (28k), operator training (34k), setpoint resets (40k) and operator rounds and logs (46k). Open
course materials do not reach them either.

## LibreTexts Workforce library (`libretexts.py`): done 2026-12-05
workforce.libretexts.org answers the project crawler; robots.txt allows content pages with a 5-second delay.
15 books and courses were chosen from its sitemap of 14,543 addresses (979 pages, read once each). The licence
is read from each page's own tags; only CC BY, CC BY-SA and public-domain pages are kept, and a book whose first
three pages carry a non-commercial tag is not read further. Platform pages (InfoPage, title page, licensing,
index, glossary), acknowledgements and chapter listing pages are removed. No kept book mentions the use of
generative AI, and the samples read are ordinary instructor prose; none states how it was written.

| Book | Page tags | Result | Tokens |
|---|---|---|---|
| Workplace Safety for US Workers: A Practical Guide (Mosley) | CC BY 4.0 (117 pages) | kept, tier A | 129 k |
| Water 140: Water Distribution Operator I (Alvord) | CC BY, version not stated (15) | kept, tier A | 52 k |
| Water 141: Water Distribution Operator II (Alvord) | CC BY, version not stated (14) | kept, tier A | 37 k |
| Troubleshooting Motors and Controls (Dickson-Self) | CC BY-SA 4.0 (29) | kept, tier A-SA | 21 k |
| Basic Blueprint Reading (Costin) | CC BY 4.0 (11) | kept, tier A | 11 k |
| Electrical Fundamentals Competency (BC Industry Training Authority) | CC BY (77) | **held** | 30 k |
| Fundamentals: Drawings and Specifications (BC Industry Training Authority) | CC BY 4.0 (39) | **held** | 16 k |
| Trigonometry and Single Phase AC Generation for Electricians (Flinn) | CC BY 4.0 (19) | **held** | 7 k |
| Building Maintenance and Construction (Rutherford) | CC BY 4.0 | not written: already in corpus v1 | |
| MET 256 Fundamentals of Instruments and Electricity (Gentry) | CC BY 39, GNU FDL 132 | not written: repeats Electrical Fundamentals (95%) and Kuphaldt's Lessons in Electric Circuits (in v1) | |
| Workplace Safety for US Workers: Workbook | CC BY 4.0 (8) | not written: one quiz page without answers | |
| Hydraulics and Electrical Control of Hydraulic Systems (Pytel) | CC BY-NC | excluded | |
| Introduction to Residential HVAC Level 1 (Coalinga College) | CC BY-NC | excluded | |
| Health and Safety in Canadian Workplaces (Foster and Barnetson) | CC BY-NC-SA | excluded | |
| Water 135: Water Quality | no licence tag on any page | excluded | |

Kept: 5 books, 0.25 M tokens, in `data/chief/text/open_b_libretexts.jsonl` (one record per book).

**Held for the PI's decision** (3 books, 54 k tokens, in `data/chief/text/open_b_libretexts_held.jsonl`, read by
nothing): these were first published on BCcampus Pressbooks, whose robots.txt carries `ai-train=no`. The CC BY
licence permits the use and the LibreTexts copy is openly readable, but taking them from a second host goes
against the first publisher's stated wish, so they are not in the corpus unless the PI decides otherwise (or
BCcampus agrees, Phase C). Separately, figure captions in Electrical Fundamentals say "CC BY-NC-SA; BC Industry
Training Authority" while the page tags say CC BY; figures are not collected, but the mismatch should be
settled against the original book before the text is used.

Troubleshooting Motors and Controls reuses parts of Kuphaldt's Lessons in Electric Circuits (12% of its long
lines are in corpus v1); the near-duplicate step will handle these. Basic HVAC (Lee) is already in corpus v1.

## SkillsCommons (`skillscommons.py`): done 2026-12-07
SkillsCommons holds the course materials that community colleges produced under the US Department of Labor's
TAACCCT grants (2011 to 2018), which had to be released under CC BY. Result: **172 items, 0.99 M tokens** in
`data/chief/text/open_b_skillscommons.jsonl` (one record per item; 171 tier A, 1 tier A-SA; issued 2009 to 2018
and one in 2022; 61 colleges or consortia). Decisions per item and per file are in
`raw/open_b/skillscommons/build_decisions.jsonl`; log `runs/open_b_skillscommons.log`.

| Subject (by item title) | Items | Tokens |
|---|---|---|
| Electricity, motors and motor controls | 36 | 278 k |
| HVAC, refrigeration and heating | 24 | 194 k |
| PLCs, instrumentation and process control | 42 | 162 k |
| Fluid power, pumps and compressors | 20 | 141 k |
| Building science, energy and building automation | 21 | 111 k |
| Maintenance and safety | 14 | 96 k |
| Other | 15 | 28 k |

The text is teaching material: slide text, lesson notes, lab instructions and course pages. It is more
fragmentary than a textbook and should be graded below the agency guides for authority.

**Step 1, item pages (2026-12-05 to 12-07, about 49 hours).** 16,174 items listed in the sitemap, each item
page read once. robots.txt asks for 10 seconds between requests and disallows the search and metadata API, so
there is no faster route. For items that pass the first screen the repository's plain-text rendition of each
file was downloaded (1,493 files). A second pass with two tries per request recovered 19 of 83 items that had
returned server errors; 64 stayed unreadable.

| First screen (during the crawl) | Items |
|---|---|
| programme paperwork, by item type (syllabus, outreach, grant management, planning, reports) | 7,320 |
| topic outside building systems and maintenance trades | 6,452 |
| licence not CC BY, or none stated | 890 |
| page not readable | 64 |
| kept | 1,448 |

**Step 2, stricter item screen** (`build`). Reading the first-pass text showed that the first screen was too
wide. Of the 1,448: topic words not in the title or subject 398; title names another field (nursing, IT,
aviation, machining, welding, diesel, robotics, hazardous-waste operations and others) 182; type without
knowledge text (quiz, test, video, graphic) 118; paperwork by title 57; already in corpus v1 1; **set aside 30
items issued in 2023 or later**, because they are not grant products of 2011 to 2018 and do not state how they
were written. 662 items pass.

**Step 3, course packages** (`packages`, `packtext`). The text renditions alone gave 76 items and 0.18 M
tokens, because the lessons are filed as zip and Common Cartridge packages. For the 188 passing items whose
title names building plant, electricity, controls or maintenance, the packages under 150 MB were downloaded
from the bitstream path that robots.txt allows: 244 of 245 files, 4.9 GB (one failed; 36 larger files, video
collections, were not requested). Packages are read in memory and never unpacked to disk: Word, PowerPoint, PDF,
HTML and Blackboard page files, with limits on member size and compression ratio and one level of nested
archive. 5,434 files inside the packages have text. Not read: images, scripts, audio and Flash files, 136
legacy `.doc` and 116 `.ppt` files (no converter is installed), and files under 800 characters.

**Step 4, file rules.** The item's CC BY statement covers what the grantee wrote, and a package also holds
what the instructor collected from others. Sampling the first build (2.26 M tokens) found vendor manuals
(Eaton, Suntec, Omron, Allen-Bradley), a trade-school tutorial, OSHA, EPA and DOE booklets (some stamped with
the college's licence footer), Wikipedia prints and course pages built from Wikipedia text, a blog post, a
HowStuffWorks article, a commercial trainer's decks, and textbook-publisher slide decks whose copyright line
sits in the slide master, not on the slides. Rules, applied to every file of a passing item (5,568 files):

| File decision | Files |
|---|---|
| too short (under 1,500 characters of text) | 1,650 |
| paperwork, test or answer key, by file name | 1,610 |
| fewer than 8 building-plant terms per 1,000 words | 350 |
| PDF from a package without a sign that the grantee wrote it | 249 |
| same text as another kept file (hash, 60% of long lines, or 60% of 8-word shingles) | 216 |
| third-party text: Wikipedia print or five or more Wikipedia citations, page with three or more Wikipedia links, blog or web article, ShareAlike statement in a CC BY item | 159 |
| copyright notice naming a third party, in the text, slide master, or Word header or footer | 148 |
| no running text | 116 |
| paperwork by content | 98 |
| list of learning objectives | 90 |
| spreadsheet | 71 |
| federal publication attached to the item (OSHA, EPA or DOE named at the head of the file) | 42 |
| document properties name a publisher, vendor or agency | 32 |
| personal document (resume) | 9 |
| **kept** | **728** |

A PDF from a package is kept only with one of these signs: a CC BY or Department of Labor grant statement in
the file; an export from Word, PowerPoint or LaTeX whose file name carries the course number; or such an export
by the same named author as another file of the course that has one of the first two signs. Signs on the 728
kept files: licence or grant statement in the file 290; editable office file or course page without a
statement 280; repository text rendition 88; office export named with the course number 56; office export by
the course author 14. E-mail addresses and telephone numbers are removed from kept text, as are navigation
lines of exported course pages and 109 lines that occur in five or more files (equal-opportunity and
disability statements, grant disclaimers). Licence evidence per record: 87 items have a CC BY statement inside
a kept file, 85 rely on the repository's item record.

**Limits the paper should state.**
- The 368 files kept without a statement in the file (office files, course pages and repository renditions)
  rest on the grantee's declaration for the item. Text pasted into them from another source without a notice
  cannot be detected. Two random samples of kept files (22 and 16) were read while the rules were made: the
  first found course pages copied from Wikipedia, the second found no third-party text. The last rule (five
  or more Wikipedia citations) was added after that, and no fresh sample has been read since.
- Some instructor slides follow a named textbook chapter by chapter (for example AEC 221). The words are the
  instructor's; the structure is the book's.
- The federal booklets left out here are public-domain works that belong with the federal sources under their
  own publisher. OSHA and DOE refuse the project crawler, so they are still not collected.
- Quizzes and tests with answer keys inside the packages were left out of the knowledge text; they are a
  possible source of question records and have not been processed.
- None of the kept items mentions generative AI; all but one predate 2019.

- Disclosure: before the full robots.txt had been read, four test requests were made to the disallowed search
  API on 2026-12-04. No data from them is used.
- The server omits its intermediate TLS certificate. It was fetched from the certificate authority and verified
  against the trusted roots (`raw/open_b/certs/`); verification was not switched off.


## Not collected, and why

| Source | Reason | What would unblock it |
|---|---|---|
| BC Trades Access Common Core and other BCcampus Pressbooks | robots.txt: `Content-Signal: ai-train=no` and named AI crawlers disallowed (content itself is CC BY) | ask BCcampus, or use a copy from another host |
| DOE technical standards | list pages are script-driven; no listing route found yet | find the data route or list by number |
| OSHA publications, USACE engineer manuals and bulletins | hosts refuse the project crawler | as in Phase A |
| NHS England technical memoranda | robots request returned an empty challenge response | check in a browser |
| Pressbooks networks (Atlantic OER/NSCC, OpenWA, Saskatchewan OER, eCampusOntario, WisTech) | every host answers the project crawler with 403. robots.txt, read in a browser, allows book pages but disallows the export path (`/*/open/`) for all robots. Of eleven relevant CC BY books, six offer a PDF export (An Electrician's Guide to Basic Electricity, Fire Safety for Trades, Personal Safety, Basic Electricity for Technology Programs, Multimeters 101, Blueprint Reading) and five are web-only (Basic HVAC, Basic Motor Control, Working With PLCs, Industrial Automation Sensors and Motors, Rick's Measurement for Mechatronics Notes) | the PI saves the six PDFs in a browser; copies of some books on LibreTexts are collected by the crawler (below); the web-only books need the publisher's agreement |
| OAPEN and DOAB open-access books | OAPEN's search API refuses outside addresses; its public catalogue export (42,938 records) was screened instead: 32 English books have a building-systems word in the title, almost all research monographs, and most records carry no licence field | not worth collecting for operator knowledge; revisit only if research-level text is wanted |
| World Bank Open Knowledge Repository | the server closes the connection to the project crawler | check in a browser |
| European Commission JRC publications repository | the site's firewall rejects the project crawler ("Request Rejected") | use the EU Publications Office or OpenAlex listing instead |

## Not yet attempted
Asian Development Bank reports (robots.txt allows the crawler; development-bank policy reports, low relevance
to operation), extraction of the Cleynen solved problems as question records, FEMP and the risk-flagged US
sources (Navy courses, Reclamation FIST,
EPA WaterSense), which wait for the PI's decision.
