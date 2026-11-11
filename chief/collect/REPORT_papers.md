# CHIEF collector report: open-access research papers (`papers`)

*2026-11-11. Collector: `chief/collect/papers.py` (stages `harvest`, `score`, `fetch`, `extract`, `stats`);
runner: `chief/collect/run_papers.sh`. Numbers below come from `data/chief/raw/papers/stats_batch1.json`
(first batch). `stats.json` is rewritten by the full run.*

## 1. Status

| Item | Value |
|---|---|
| First batch: top 3,000 ranked papers | **done**. 1,982 clean texts, 97.0 M chars, **≈24.3 M tokens** (chars/4) |
| Full run (all 16,000 selected) | **running in background** (started 06:28 UTC; stage 1 takes about 2.5-3 h at 0.65 s/paper) |
| Full-run command | `cd chief/collect && WAIT_UNTIL=$(date -d "2026-11-12 00:20 UTC" +%s) nohup bash run_papers.sh > data/chief/raw/papers/run_full.out 2>&1 &` |
| Logs | `data/chief/raw/papers/run_full.out`, `data/chief/raw/papers/log/papers.log` |
| Stage 2 (in the same runner) | Waits for the keyless OpenAlex budget to reset (00:20 UTC), runs the 20 gap-filling searches, then re-scores, fetches and extracts again. Every stage is resumable. |
| Expected final size | 16k selected x ~83% with an allowed route ≈ **12.5-13.5k texts**, roughly 600 M chars ≈ **150 M tokens**. The inventory estimate (60-90 M) assumed shorter papers. The median paper here is about 45k chars, tables included. |

Outputs:
- Text: `data/chief/text/papers.jsonl`. One record per paper: `{id, title, doi, url, license, tier, venue, publisher, year, authors (first 10), text, n_chars, taxonomy, relevance{score, rank, primary_topic, top_terms}, route, license_evidence, attribution}`. Records are ordered by relevance rank. The first-batch snapshot is kept at `data/chief/raw/papers/text_batch1_top3000.jsonl`.
- Candidates, for reproducible selection: `data/chief/raw/papers/candidates/candidates.parquet` and `.jsonl.gz`. There is one row for each of the 56,076 harvested works, with all metadata: abstract, keywords, topic, venue, licence (+ source location), all OA locations, FWCI/citations, per-area hit scores, flags, `score`, `eligible`, `rank`, `selected`. To change the threshold, edit `SELECT_TOP` (or filter on `rank`/`score`) and re-run `score` + `fetch` + `extract`.
- Raw: the OpenAlex pages (`raw/papers/openalex/*.jsonl.gz` + paging state), the downloaded originals (`raw/papers/files/<OpenAlexID>.{xml,pdf,html}`), `manifest.jsonl` (common.Record with licence evidence) and `failures.jsonl` (every route tried, with the reason it failed).

## 2. Selection

**Harvest.** OpenAlex works API with filter `best_oa_location.license:cc-by|cc-by-sa|public-domain|cc0, language:en, type:article|review|preprint`. Requests carry no API key and no e-mail address, only the generic CHIEF User-Agent.

Unauthenticated OpenAlex now has a shared budget of $0.10/day per IP, with search queries costing 10x as much as filter queries. Cursor paging needs a key. Because of this:
- (a) the bulk harvest uses cheap filter-only queries on 10 core OpenAlex topics, split by year so each query stays under the 10k basic-paging cap;
- (b) the boolean title/abstract searches cover what lies *outside* those topics (`primary_topic.id:!T...` for each core topic). They are capped at 4 relevance-ranked pages (800 works) each and run after the budget resets.

The script also accepts `OPENALEX_API_KEY` (a free key, $1/day) if the PI wants the searches run with deeper caps.

**Core topics (harvested completely; 56,076 works):**

| Topic | Name |
|---|---|
| T10121 | Building Energy and Comfort Optimization |
| T13263 | Building energy efficiency and sustainability |
| T11002 | Indoor Air Quality and Microbial Exposure |
| T10876 | Fault Detection and Control Systems |
| T11529 | Refrigeration and Air Conditioning Technologies |
| T10990 | Infection Control and Ventilation |
| T12256 | Facilities and Workplace Management |
| T11954 | Energy Efficiency and Management |
| T11225 | Geothermal Energy Systems and Applications |
| T12105 | Hygrothermal properties of building materials |

**Gap-filling searches** (`title_and_abstract.search`, excluding the core topics; stage 2, <=800 best matches each):

| Job | Query |
|---|---|
| s_datacenter | `("data center" OR "data centre" OR "data centers" OR "data centres") AND (cooling OR "thermal management" OR PUE OR "power usage effectiveness" OR chiller OR "air management" OR "free cooling" OR "liquid cooling")` |
| s_demand_response | `(building OR buildings OR HVAC) AND ("demand response" OR "demand flexibility" OR "energy flexibility" OR "grid-interactive" OR "load shifting" OR "peak shaving" OR "load flexibility")` |
| s_bas | `"building automation" OR "building management system" OR "building energy management" OR BACnet OR "Brick schema" OR "Project Haystack" OR ("semantic metadata" AND building) OR "building control system"` |
| s_equipment | `(chiller OR "cooling tower" OR boiler OR "air handling unit" OR "air-handling unit" OR "variable air volume" OR "rooftop unit" OR "fan coil" OR "terminal unit") AND (building OR HVAC OR plant OR control OR operation OR fault)` |
| s_maintenance | `("predictive maintenance" OR "facility management" OR "facilities management" OR "maintenance management" OR CMMS OR "condition monitoring" OR "work order") AND (building OR buildings OR HVAC OR facility)` |
| s_mv_audit | `("measurement and verification" OR "energy audit" OR "energy benchmarking" OR IPMVP OR "baseline model" OR "energy savings estimation" OR "energy performance gap") AND (building OR buildings)` |
| s_commissioning | `(commissioning OR "retro-commissioning" OR "continuous commissioning" OR "recommissioning" OR "ongoing commissioning") AND (building OR buildings OR HVAC)` |
| s_mpc_rl | `("model predictive control" OR "reinforcement learning" OR "optimal control" OR "supervisory control") AND (HVAC OR "building" OR "buildings" OR chiller OR "heat pump")` |
| s_heat_pump | `"heat pump" AND (building OR buildings OR residential OR operation OR control OR defrost OR performance OR retrofit)` |
| s_tes_district | `("thermal energy storage" OR "ice storage" OR "chilled water storage" OR "district heating" OR "district cooling") AND (building OR buildings)` |
| s_digital_twin | `("digital twin" OR "building information modeling" OR BIM OR IoT OR "smart building") AND (operation OR maintenance OR "facility management" OR HVAC OR "energy management")` |
| s_refrigeration | `(refrigerant OR "refrigeration system" OR "vapor compression" OR "vapour compression" OR supermarket) AND (leak OR fault OR operation OR control OR charge OR efficiency)` |
| s_ventilation_iaq | `(ventilation OR "indoor air quality" OR "indoor environmental quality" OR CO2 OR "air change rate" OR filtration) AND (building OR buildings OR school OR office OR hospital)` |
| s_comfort | `"thermal comfort" OR "occupant comfort" OR "occupant behavior" OR "occupant behaviour" OR "occupancy detection"` |
| s_fdd | `("fault detection" OR "fault diagnosis" OR "anomaly detection" OR FDD) AND (HVAC OR building OR buildings OR chiller OR "air handling" OR "heat pump" OR "energy consumption")` |
| s_load_forecast | `("load forecasting" OR "energy consumption prediction" OR "energy prediction" OR "electricity consumption") AND (building OR buildings)` |
| s_lighting_envelope | `("lighting control" OR daylighting OR "building envelope" OR "air tightness" OR airtightness OR infiltration OR "thermal bridge") AND (building OR buildings) AND (energy OR retrofit OR performance)` |
| s_water_plumbing | `("domestic hot water" OR Legionella OR "water heater" OR "water distribution" OR plumbing OR pump) AND (building OR buildings)` |
| s_electrical_safety | `("fire safety" OR "emergency power" OR "power quality" OR "electrical safety" OR "backup generator" OR resilience OR "power outage") AND (building OR buildings OR hospital OR "data center")` |
| s_decarb | `("net zero" OR "net-zero" OR decarbonization OR decarbonisation OR electrification OR "embodied carbon" OR "deep retrofit" OR "energy retrofit") AND (building OR buildings)` |

**Relevance score** (local and deterministic; `score_work()`). The 14 taxonomy-area regex lexicons (`TERMS`) are matched against the title (x3), keywords (x1.5) and abstract (x1, sublinear). Each area has a weight that favours operations, e.g. commissioning 3.5, FDD 3.0, BAS/controls, operations and maintenance 2.5, and sustainability 1.0. On top of that:
- +1 for each area that is strongly hit (diversity);
- x0.3 if there is no building/HVAC context word;
- -4 for each off-domain term, up to 3 (urban heat island, seismic, concrete, livestock, vehicle cabins, clinical, bearings/gearboxes, nanofluids ...);
- a primary-topic bonus;
- x0.5 without an abstract;
- +1.5*log1p(FWCI), capped;
- +1 for reviews;
- x1.1 for a whitelist of good venues.

The `taxonomy` field holds the areas whose hit score is >=3 (up to 4).

**Exclusions:**
- duplicates (DOI or normalised title; the published version is kept);
- no abstract, or no building context;
- low-value publishers or venues (7,999 works): Trans Tech (Applied Mechanics and Materials, Advanced Materials Research), SCIRP, Horizon Research, Science Publishing Group, CCSE, WJAETS/GSC-type journals, IJRASET/IRJET/IJERT, and the preprint/repository mirrors Zenodo, Figshare, Research Square, Preprints.org, SSRN, Authorea and Qeios. These mirrors mostly duplicate other records or were never peer reviewed.

Conference series (E3S, IOP, JPCS, MATEC, AIP, Engineering Proceedings ...) are kept only when their score is in the top quartile of eligible works: 214 candidates, 25 selected. Very few IOP EES/MSE or E3S papers appear under these topics and filters, because OpenAlex types most of them outside `type:article`. Licence for each record: the publisher (primary) location's licence when it is open, otherwise `best_oa_location.license`. DOAJ sometimes labels MDPI papers cc-by-sa while the publisher says cc-by.

**Counts:**

| | n |
|---|---|
| Harvested (unique works) | 56,076 (cc-by 51,790 / cc-by-sa 2,985 / public-domain 1,301) |
| Duplicates | 542 |
| Eligible after filters | 31,508 |
| **Selected (top 16,000; score >= 16.8)** | **16,000** (cc-by 15,190 / cc-by-sa 651 / PD 159) |

`SELECT_TOP` is 16k rather than 14k because about 17% of selected papers have no allowed full-text route (section 3). That leaves about 13k texts.

Top selected venues: Energies 2,078; Buildings 1,487; Sustainability 1,265; Energy and Buildings 673; Applied Sciences 427; Building and Environment 410; IJERPH 225; Sensors 181; J. Building Engineering 175; Atmosphere 175; Indoor Air 156; Applied Energy 145; Energy Reports 120; Frontiers in Built Environment 115; Energy 108; IEEE Access 106; Applied Thermal Engineering 106; PLoS ONE 102; Scientific Reports 100; arXiv 70; Int. J. Refrigeration 55; Building Simulation 53; BSERT 50.

By publisher: MDPI 6,450; Elsevier 2,743; (repositories / no host) 1,783; Springer 480; T&F 298; Wiley 285; Frontiers 269; Hindawi 179; IEEE 165; SAGE 147; Nature 113; PLOS 110.

Taxonomy areas among the selected papers, as multi-label counts: T7 7,917; T6 6,600; T1 6,568; T14 3,330; T13 2,600; T2 1,879; T11 1,265; T5 1,153; T4 1,009; T12 985; T9 892; T3 646; T8 627; T10 247. Commissioning and daily operations are thin in the literature; this is expected, and they need the federal and other groups.

## 3. Full text and licence verification

Routes, tried in this order; each host gets >=1 s between requests (arXiv 3 s):

1. **arXiv** (only when the CC-licensed best OA copy *is* arXiv): `arxiv.org/html/<id>` (LaTeXML), otherwise the PDF.
2. **MDPI JATS XML** from `pub.mdpi-res.com/<journal>/<stem>/article_deploy/<stem>.xml`. `www.mdpi.com` returns HTTP 403 to our User-Agent, robots.txt included. The CDN serves an empty robots.txt and the official XML.
3. **Europe PMC** `fullTextXML` (by PMCID, or by DOI lookup with `OPEN_ACCESS:Y AND HAS_FT:Y`).
4. **Elsevier Article API**, only if `ELSEVIER_API_KEY` is set (not used in this run).
5. **Springer/Nature article HTML** (`link.springer.com/article/...`, `nature.com/articles/...`). Springer's robots.txt starts with `Disallow: /` and then allows `/article/`, so the collector implements RFC 9309 longest-match itself; Python's `robotparser` gets this case wrong.
6. **OA PDFs**: OpenAlex `pdf_url`s of openly licensed locations, plus repository copies of the published version when the publisher licence is open.
7. The **landing page's `citation_pdf_url`**.

The collector honours robots.txt everywhere, including after redirects. It counts hosts that answer 401/403 and does not retry them under another identity. It does not log in anywhere and has no paywall workaround.

**Licence evidence** (recorded in each `license_evidence` field). The OpenAlex licence field and its source location are combined with the statement found in the document itself:
- the JATS `<license>` element;
- creativecommons.org links or "Creative Commons Attribution" text on the first, second and last PDF pages;
- the landing-page licence link.

A document that states NC or ND is rejected as a `license_conflict` (10 in the first batch). When the document states CC BY-SA, the record moves to tier A-SA. Tiers: cc-by/cc0/PD -> **A**, cc-by-sa -> **A-SA**.

First batch (top 3,000 ranked):

| Route | Fetched | Texts kept | Chars |
|---|---|---|---|
| mdpi_xml | 1,446 | 1,444 | 71.0 M |
| oa_pdf (publisher/repository PDF) | 513 | ~470 | 21.7 M |
| landing_meta_pdf | 51 | ~45 | 1.9 M |
| springer_html | 35 | 21 | 1.2 M |
| arxiv_html / arxiv_pdf | 12 / 10 | 12 / 10 | 0.54 M / 0.51 M |
| europepmc_xml | 8 | 8 | 0.21 M |
| **Total** | **2,075** | **1,982** | **97.0 M chars ≈ 24.3 M tokens** |

Licence statement found in the fetched document: CC BY 1,851; CC BY-SA 20; none found 204. For those 204, only the OpenAlex label is recorded; they can be re-checked or dropped later. Texts by tier: A 1,947; A-SA 35.

**Failures (first batch, 809 papers).**
- **Elsevier: 611 (75% of failures).** The papers are CC BY, but `sciencedirect.com` and `linkinghub` return 403 to automated clients. Without a key, the Elsevier API returns only metadata (it does confirm `openaccessUserLicense = CC BY 4.0`). These are some of the best papers: Energy and Buildings, Building and Environment, Applied Energy. **Action for the PI: register a free Elsevier API key at dev.elsevier.com and set `ELSEVIER_API_KEY`.** The fetcher then pulls the full-text XML of OA articles, and the extractor already handles it. Re-run `fetch` + `extract` after removing the Elsevier rows from `failures.jsonl`.
- Hindawi 28; T&F 13; eScholarship 9 (robots/403); SAGE 8; others.

Last reasons: no Europe PMC copy 575; HTTP 403 116; no `citation_pdf_url` 32; robots disallow 32; not a PDF 11; 404 8; licence conflict (NC) 7. IOP Science disallows robots on articles and PDFs, so any IOP papers are skipped.

## 4. Extraction and cleaning

- **JATS** (MDPI, PMC): title, abstract, keywords, nested `sec` headings (`##`/`###`), paragraphs, lists and display formulas (MathML flattened to tokens, or TeX when present). Figure captions and table captions are kept; tables with <=40 rows are kept as `a | b | c` rows. Nomenclature and appendices are kept. Dropped: `back` matter (references, acknowledgements, author contributions, funding, COI, data availability), affiliations, and graphics.
- **PDF** (PyMuPDF): text blocks only (image blocks dropped), with dehyphenation. Running headers and footers are removed when they recur in the top/bottom 8% of the page on >=30% of pages. Numbered or standard section titles become `##` headings. The text is cut at the last References/Bibliography heading. Any trailing block of reference-like paragraphs is also cut, since two-column layouts interleave them. Dropped: lines with e-mail addresses or ORCIDs, licence, copyright and received/accepted boilerplate, acknowledgement and funding paragraphs, and documents over 80 pages (proceedings volumes).
- **arXiv LaTeXML / Springer HTML**: section headings, paragraphs and captions. Bibliography, acknowledgements, declarations and rights sections are dropped.
- Records under 3,000 chars or with less than 55% letters are rejected (first batch: 16 too short, 3 over 80 pages, 1 garbled).
- Whitespace is normalised.
- Every record carries an `attribution` string (authors, year, title, venue, DOI, licence), as CC BY requires.

Checks on the first batch: no reference headings survive; 3 texts contain an e-mail address; no image data. About 60 PDF texts still contain an acknowledgement sentence; that filter was tightened after the batch and applies in the full run. Known residue: PDFs from some small journals repeat the title or have bilingual (e.g. Ukrainian or Portuguese) title blocks. These are a small share; a later dedup or language-ID pass can catch them.

## 5. Samples (first batch, truncated)

**MDPI JATS**: `papers/W4410000394`, Prince, Yoon, Kumar (2025), *Systems*, doi:10.3390/systems13050330, CC BY 4.0, taxonomy T5/T1/T14:
```
# Fault Detection and Diagnosis in Air-Handling Unit (AHU) Using Improved Hybrid 1D Convolutional Neural Network
## Abstract
The air-handling unit (AHU) is an essential component of heating, ventila...
## 1. Introduction
The building industry accounts for over 33% of the global final energy consumption [1]. In both commercial and
residential buildings, heating, ventilation, and air-conditioning (HVAC) systems constitute the highest proportion
of energy consumption, surpassing other systems, such as refrigeration, water heating, and lighting [2]. ...
```

**Springer HTML**: `papers/W3164116692`, *Energy Informatics* (2021), doi:10.1186/s42162-020-00136-2, CC BY 4.0:
```
# BuildCOM: automated auditing and continuous commissioning of next generation building management systems
## Introduction
... A building management system (BMS) is generally defined as the 'Brain' of the building (Evchina & Lastra, 2018).
Building management systems aid in improving occupant comfort and productivity and, enhance the operational
efficiency of building energy generation and supply systems. A BMS is an integrated building automation and energy
management system. ...
```

**OA PDF**: `papers/W7204807974`, Nguyen Duc Thanh, Dinh Anh Tuan Tran (2026), *J. Engineering and Sustainable Development*, doi:10.31272/jeasd.3917, CC BY 4.0:
```
## 1. Introduction
abnormal operation are often detected only after a serious incident has occurred [5]. Gradual performance
degradation or undetected faults will reduce system reliability and increase energy consumption, maintenance costs,
and equipment wear [6]. ... In large urban areas, the rapid growth if high-rise buildings and commercial centers have
increased electricity demand during building operation. HVAC systems typically account for 40-60% ...
```

## 6. Open items

1. **Elsevier API key**: recovers about 2.3k high-quality CC BY papers (≈17% of the selection).
2. Optional **OpenAlex API key** (`OPENALEX_API_KEY`): allows deeper searches and cursor paging. The keyless budget is shared with every other process on this IP.
3. About 10% of fetched documents have no licence statement inside the document; only the OpenAlex label vouches for them. Decide whether to keep them in tier A or spot-check them.
4. PDF text quality varies by publisher. A dedup or quality-classifier pass at corpus build time is advisable, especially for small open-access journals that pass the publisher filter.
