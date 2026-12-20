# Phase A collection report: public-domain US federal sources (2026-12-03/04)

Collector: `chief/collect/federal_a.py` (group `federal_a`, kept apart from the v1 `federal` group).
Plan it implements: `chief/CORPUS_V2_PLAN.md`, section 3.1.

## Result

2,270 documents, 65.7 M tokens (characters / 4), after the licence review of 2026-12-04
(`LICENCE_REVIEW_federal_a.md`): 1,881 documents and 48.8 M tokens in tier A, 389 documents and 16.9 M tokens in
tier B. The per-group table is in the licence review. The v1 `federal` group was 201 documents and 7.5 M tokens;
58 files identical to v1 documents were dropped as duplicates, 12 non-federal documents (Green Seal standards, one
Smithsonian document) and 10 non-English files were removed. Pages carrying a third-party copyright flag were
dropped and are listed in each record's notes. Raw files: 11 GB in `data/chief/raw/federal_a/`; text:
`data/chief/text/federal_a.jsonl`.

## Listing routes and screening

| Source | How documents were listed | Listed | Kept | Downloaded |
|---|---|---|---|---|
| WBDG | `www.wbdg.org/api/documents` (78 pages of 50); files from `/api/documents/media/<id>/file` | 3,771 | 1,223 | 1,218 |
| NIST | OpenAlex works with DOI prefix 10.6028 and 36 title/abstract searches; PDF through the DOI | 1,371 | 752 | 746 |
| VA TIL | Internet Archive CDX index of `cfm.va.gov/til/*` PDFs; file requested from the VA server, archive copy if gone | 1,942 | 143 | 143 |
| FEMP | breadth-first crawl of `energy.gov/femp` (450 pages), every linked PDF | 507 | 104 | 102 |
| FEMA | paged publication list of the Building Science library | 255 | 27 | 27 |
| CDC/NIOSH | section crawls: Legionella control, ventilation, mold, heat stress, noise, linked NIOSH documents | 148 | 139 | 137 |
| eCFR | fixed list of parts and subparts through the eCFR versioner API | 53 | 53 | 51 |
| Fixed list | GSA P100 and core standards, CDC environmental infection control guideline, two NIOSH guides | 5 | 5 | 5 |

Every listed document has `screen = keep` or `out:<reason>` in `raw/federal_a/catalog/<source>.jsonl`, and the raw
listing is kept in `raw/federal_a/api/`, so a screening rule can be changed and the catalogue rebuilt offline
(`python federal_a.py catalog <source>`). Main rules:
- WBDG: libraries of drawings, templates and space lists out; guide specifications kept for the divisions an
  operator deals with (01, 07, 08, 11, 13, 14, 21-28, 33, 40-48), retired sections out; UFC kept by series
  (O&M, roofing, water, mechanical, electrical, fire, control-system cybersecurity) or a building-systems title,
  then facility types such as airfields, piers and housing removed; bulletins and guidance letters kept only on a
  building-systems title; seismic and residential FEMA provisions out.
- NIST: journal articles, circulars and reference-data series out (they matched on words such as "meter");
  items before 1970 out; title must name a building system or operations topic.
- VA: design manuals, commissioning and inspection manuals, alerts, studies, sustainability and telecom
  standards kept; drawings, space and equipment lists, specification change summaries out.
- FEMP: meeting slides (often by non-federal speakers), publicity and fleet documents out.
- FEMA: kept only when the title is about existing facilities, utilities or building systems.

Screening is by title and series, written by one person and not yet reviewed. Residual off-topic material is
expected (for example UFC titles that mention "control" in another sense) and is left to the cleaning step.

## Effect on the topic audit

Same 148-topic keyword audit as on 2026-12-03 (`chief/audit/topic_audit.py`), authoritative text only:
v1 federal + open textbooks + O*NET, then with Phase A added. Results:
`chief/audit/topic_audit_2026-12-04_after_phaseA.json` and `..._no_nist.json`.

| Topics (of 148) | v1 | v1 + Phase A | v1 + Phase A without NIST |
|---|---|---|---|
| under 10k authoritative tokens | 26 | 1 | 3 |
| under 25k | 49 | 4 | 11 |
| under 50k | 71 | 13 | 22 |
| under 100k | 97 | 31 | 43 |
| fewer than 5 documents | 28 | 1 | 3 |
| fewer than 10 documents | 57 | 2 | 8 |
| meet the proposed target (100k tokens, 10 documents) | 50 | 117 | 105 |

The NIST column matters because NIST reports are research reports by a government laboratory, closer in kind to
papers than to operating manuals.

Topics still under the target with Phase A (tokens / documents): low delta-T 0 / 0; gas and chemical releases
14k / 10; point naming and semantic models 24k / 10; EV charging 25k / 12; start-up and shutdown procedures
26k / 18; operator training 31k / 19; root cause analysis 34k / 19; renewable energy procurement 34k / 13; tenant
and occupant relations 37k / 10; pandemic operation 37k / 23; setpoint resets 39k / 17; operator rounds and logs
46k / 16; building performance standards 50k / 9; staffing and workload 51k / 24; space management 58k / 37; VRF
systems 61k / 21; common HVAC faults 63k / 38; advanced control and machine learning 66k / 16; data quality
66k / 32; capital planning and renewal 67k / 26; occupant comfort complaints 70k / 32; chiller plant optimisation
78k / 42; demand controlled ventilation 85k / 21; alarm management 86k / 23; energy information systems 86k / 14;
IoT and wireless sensing 87k / 16; water chemistry testing 95k / 38; confined spaces 97k / 30; combined heat and
power 97k / 50.

Limits: the audit counts a passage for a topic when the keyword pattern matches twice, so it measures mentions,
not depth or quality; all Phase A text is counted as authoritative whatever its licence tier; much of the new
text is design criteria and specifications, which state requirements for systems more than how to run them.

## Not collected, and why

| Host | What was wanted | Reason |
|---|---|---|
| osha.gov | OSHA Technical Manual and publications | HTTP 403 to the project crawler, including robots.txt |
| static.e-publishing.af.mil | Air Force 32-series manuals | HTTP 403 to the project crawler |
| www.publications.usace.army.mil | USACE engineer manuals | HTTP 403 to the project crawler |
| erdc-library.erdc.dren.mil | ERDC/CERL technical reports (about 20 M tokens estimated) | robots.txt disallows AI crawlers by name and offline downloaders; not crawled |
| apps.dtic.mil | DTIC Distribution A reports | site under maintenance |
| www.energystar.gov | ENERGY STAR buildings guidance | robots.txt disallows ClaudeBot for the whole site; the collection is run by a Claude agent |
| sftool.gov | GSA Sustainable Facilities Tool | retired; content moved to a NIBS guide under copyright |
| vatilms.va.gov | VA TIL index | JavaScript application whose data routes need an application key |

The crawler identifies itself, obeys robots.txt and waits at least 1.2 s between requests to a host. No browser
impersonation was used. OSHA rules are covered through the eCFR; OSHA's guidance documents are not.

## Known problems and next steps
1. **Licence review done on 2026-12-04** (see `LICENCE_REVIEW_federal_a.md`); it is an evidence record, not a
   legal opinion, and 389 documents remain in tier B.
2. **VA files:** 79 of 143 came from the Internet Archive because the VA server no longer serves them; some are
   superseded editions. Dates in the record are the archive capture year.
3. **NIST search was capped:** OpenAlex refused paging past the first 200 results without an API key for four
   searches (building energy, building controls, building information, metering). An OpenAlex key lifts this.
4. **FEMP crawl was capped at 450 pages** and spent many of them on meeting pages; a wider crawl with the slide
   filter applied during discovery would find more guides.
5. **Titles:** VA, FEMA, FEMP and CDC PDF titles are file names or the linking page's title; refine from the PDF.
6. **Failed files:** 5 WBDG files return HTTP 500 at the server; 6 NIST DOIs and 2 CDC files did not resolve;
   41 CFR parts 102-76 and 102-80 no longer exist; 25 files had under 500 characters of text.
7. **NIOSH health hazard evaluation reports** (building air-quality investigations) sit behind a search form at
   `www2a.cdc.gov/hhe/search.asp` and were not collected.
8. Not yet run on this group: the cleaning and near-duplicate step (`process/clean.py`), second scan for
   attributed ASHRAE/NFPA tables, authority grade field.

## Reproduce
```
python chief/collect/federal_a.py run wbdg,ecfr,fema,va,fixed,cdc,nist,femp
python chief/collect/federal_a.py extract --workers 40
python chief/collect/federal_a.py stats
```
Logs of this run: `runs/federal_a_*.log`; every failure and skip: `data/chief/raw/federal_a/status.jsonl`.
