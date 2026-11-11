# 06 — Public real / experimental operational datasets for a facility-operator LM

Surveyed 2026-11-11. 44 entries (incl. one explicit GAP entry). Machine-readable version: `06_operational_data.json`.
Licenses marked "verified" were read from the record itself (OpenEI page, figshare API, GitHub LICENSE file, data.gov harvest). Anything else is flagged "verify". No large files downloaded.

## Summary

- **Best licensed real/experimental BAS trend sources:** LBNL FDD datasets (CC BY 4.0; labeled faults, mostly simulated, plus RTU field data and AHU lab data that includes RP-1312), BTS/Brick-by-Brick (CC BY 4.0 verified via figshare API; 3 real buildings, >10k Brick-tagged points), LBNL Building 59 (CC BY 4.0; 300+ points, RTU+VAV, 3 yrs), ORNL FRP VAV faults (real test building, field-imposed faults; verify license), and Google Smart Buildings (6 yrs of real office telemetry with setpoint actions. Code is Apache-2.0. The paper says the data is "Creative Commons", but the variant is unconfirmed, so confirm before re-hosting raw data).
- **Large but license-unclear:** Mortar (90 buildings, 35.5 GB, HF mirror without license field). It is very high value; get written permission from G. Fierro.
- **Meters/utility:** BDG2 is **CC BY-SA 4.0** (verified LICENSE), and ShareAlike propagates to derived tasks, so keep it in a separate split. GEPIII Kaggle is superseded by BDG2. Smart* is CC BY 4.0. Pecan Street is **not redistributable**. ecobee DYD full set is under a data-use agreement; only the OEDI 1,000-home subset may be open.
- **Work orders/maintenance text (the scarcest category):** DC DGS publishes real **DCPS HVAC work orders since 2020** plus HVAC condition ratings, the strongest public CMMS-like source found (confirm license, likely DC CC BY 4.0). Other sources: Louisville PM work orders, NYC 311 heat complaints, MaintNet (third-party sources), and FAA SDR (public domain aviation analogue).
- **Audits/benchmarking:** NYC LL87 audit data (2019-2024, DOE Audit Template schema: systems, ECMs, RCx) is the best public audit corpus. LL84, BERDO (PDDL), DC (CC BY 4.0) and CBECS (public domain) are clean. Seattle has **no license specified**.
- **Equipment data:** ENERGY STAR (EPA data license) and DOE CCD (public) are fine. AHRI Directory and OEM datasheets are **not** redistributable.
- **Gap:** no public BAS **alarm logs** or **commissioning issue logs** were found. These must come from the simulation engine (fault injection → alarm streams) or from partner data (e.g., UArizona Facilities BAS + CMMS) under an MOU with de-identification.

## Full table

| id | name | publisher | license | redistribution | rel | qual | size |
|---|---|---|---|---|---|---|---|
| lbnl_fdd | LBNL FDD Datasets (7 HVAC systems; AHU-SD, AHU-DD, RTU, VAV/FPB, FCU, chiller plant, boiler plant) | LBNL with PNNL, NREL, ORNL, Drexel (DOE BTO) | CC BY 4.0 (OpenEI/OEDI record) | raw (CC BY 4.0, attribution) | 5 | 5 | Hundreds of MB to several GB total (zip of CSV per system; FCU zip + 2 small .ttl on OpenEI) |
| ashrae_rp1312 | ASHRAE RP-1312 AHU fault experiments (ERS, Iowa Energy Center) | ASHRAE / Drexel University; redistributed by LBNL/OpenEI | CC BY 4.0 on OpenEI mirror (bundle 'Data Sets for Evaluation of Building FDD Algorithms'); ASHRAE original terms not found | raw via CC BY mirror (cite ASHRAE RP-1312 + LBNL); confirm ASHRAE has no conflicting terms | 5 | 5 | 7.85 MB (OpenEI 910); full RP-1312 a few hundred MB |
| ashrae_rp1043 | ASHRAE RP-1043 centrifugal chiller fault data (90-ton) | ASHRAE (Comstock & Braun, Purdue/JCI) | Unclear / ASHRAE-owned; third-party figshare copy's license not verified (403) | derived-only (do not mirror raw unless ASHRAE grants permission) | 4 | 5 | ~49 MB |
| google_smart_buildings | Google Smart Buildings Dataset (sbsim real-world data) | Google Research (Goldfeder & Sipple) | Code Apache-2.0; dataset 'Creative Commons' per paper (variant not stated on TFDS/README) | likely raw (pending confirmation of CC variant); safest: derived tasks + pointer | 5 | 4 | 10.99 GiB download / 86.77 GiB prepared (TFDS); smaller sb1.zip tabular |
| nist_nzertf | NIST Net-Zero Energy Residential Test Facility (NZERTF) instrumented data, Years 1-2 | NIST | NIST open data (https://www.nist.gov/open/license); public | raw (US gov; cite NIST) | 3 | 5 | Year 2 all-subsystem minute file ~1.9 GB |
| nist_hp_fdd | NIST HVAC&R FDD test data (residential split heat pumps/AC, lab-imposed faults) | NIST Energy & Environment Div. | NIST public data (presumed nist.gov/open/license; verify per file) | raw likely (US gov) | 4 | 5 | >200 GB |
| nist_ibal | NIST Intelligent Building Agents Laboratory (IBAL) data | NIST | NIST open data license | raw (US gov) | 3 | 4 | Per-experiment CSV downloads |
| ornl_frp_vav | ORNL Flexible Research Platform VAV terminal unit fault datasets | ORNL (Jung, Yoon, Im) | Likely CC BY 4.0 (Sci Data / DOE data) — verify on repository | raw likely (confirm) | 5 | 5 | Hundreds of MB (est.) |
| ornl_frp_modeled | ORNL/OpenEI Curated Modeled & Test Fault Data Sets (FRP AFDD test building) | ORNL / DOE | CC BY (data.gov 'Creative Commons Attribution') | raw | 3 | 3 | Small (MB) |
| nrel_cyber_faults | Dataset of Cyber-Induced Mechanical Faults on Buildings (network + building data) | NREL | CC BY 4.0 | raw | 3 | 3 | Moderate |
| pnnl_fdd | PNNL RTU/AHU FDD simulation sets & Building Re-tuning materials | PNNL | Data: CC BY 4.0 (in OpenEI 910 bundle). Re-tuning training text: PNNL web content (US gov-funded; check copyright notice) | data raw; guide text derived-only until verified | 4 | 4 | Small |
| bts | Building TimeSeries (BTS) dataset (NeurIPS 2024 D&B) + Brick metadata | UNSW CRUISE / CSIRO (NSW DIEF) | Data CC BY 4.0 (figshare); code MIT | raw (CC BY 4.0) | 5 | 4 | Raw 19.0 GB; train-only 2.5 GB (figshare API) |
| brick_by_brick | Brick by Brick 2024/25 challenge (AIcrowd) — BTS subset | UNSW / CSIRO NSW DIEF | Underlying BTS data CC BY 4.0; challenge test labels per AIcrowd rules | raw for public BTS parts; do not redistribute hidden test labels | 4 | 4 | ~2.5 GB train |
| mortar | Mortar testbed (90 buildings, Brick + timeseries) | LBNL / UC Berkeley (Fierro et al.) | Not stated on HF card; Mortar code BSD-3; original mortardata.org required free account + terms | derived-only until license confirmed with G. Fierro (likely permissive) | 5 | 4 | 35.5 GB (HF parquet) |
| lbnl_b59 | LBNL Building 59 (Wang Hall) three-year operational dataset | LBNL (Luo, Wang, Blum, Hong et al.) | CC BY 4.0 (OpenEI footer; Sci Data article CC BY 4.0) | raw (CC BY 4.0) | 5 | 5 | ~2.38 GB uncompressed (~263 MB zip) |
| cu_bems | CU-BEMS (Chulalongkorn Chamchuri 5, Bangkok) | Chulalongkorn University Smart Grid Research Unit | Article CC BY 4.0; metadata record CC0; data files on GitHub without explicit license | derived-only recommended; raw plausible (ask authors) | 3 | 4 | ~1 GB (est.) |
| brick_examples | Brick schema reference models / examples (and ASHRAE 223P examples) | Brick consortium | BSD-3-Clause (Brick repo) | raw | 4 | 4 | Small |
| bdg2 | Building Data Genome Project 2 (BDG2) | BUDS Lab (NUS) et al. | CC BY-SA 4.0 (ShareAlike!) | raw, but derived tasks must be released under CC BY-SA 4.0 (license compatibility issue for a mixed corpus) | 4 | 4 | ~2.5 GB |
| gepiii | ASHRAE Great Energy Predictor III (Kaggle 2019) | ASHRAE / Kaggle | Kaggle competition rules (typically non-commercial/competition use) | no (use BDG2 under CC BY-SA) | 2 | 4 | ~2.5 GB |
| buildingsbench | BuildingsBench (Buildings-900K + 7 real-building eval sets) | NREL | Data CC BY 4.0 (OEDI); code BSD-3; each real eval set retains its own license | Buildings-900K raw (CC BY); real subsets per source | 3 | 4 | Buildings-900K ~110 GB; real sets few GB |
| ecobee_dyd | ecobee Donate Your Data (DYD) | ecobee | Full DYD: research data-use agreement (no redistribution). 1,000-home 2017 subset on OEDI: 'Publicly accessible' (OEDI default CC BY 4.0, verify) | subset: raw if CC BY confirmed; full: no | 3 | 4 | Subset: ~1,000 homes x 1 yr |
| pecan_street | Pecan Street Dataport | Pecan Street Inc. | Proprietary license tiers; no resale/sub-license | no | 2 | 4 | Large |
| smartstar | UMass Smart* Data Set | UMass Amherst LASS | CC BY 4.0 | raw | 2 | 3 | Several GB |
| datacenter_cluster | Data center traces (Google ClusterData, Alibaba cluster-trace); LBNL data center | Google / Alibaba / LBNL | Google cluster-data CC BY 4.0 (known); Alibaba: repo terms (unverified) | Google raw; Alibaba verify | 1 | 3 | TB-scale |
| dc_dgs_workorders | DC DGS public work orders incl. 'DCPS HVAC Work Orders Completed Since Jan 1 2020' and HVAC equipment condition ratings | DC Department of General Services | Likely DC open data CC BY 4.0 (DC portal default) — verify per file | raw likely (confirm license); scrub any names | 5 | 3 | 10^4-10^5 rows (est.) |
| louisville_pm_wo | Louisville Metro KY PM Workorders (open & resolved) | Louisville Metro Government | Louisville open data (verify; often public domain/CC) | verify | 3 | 3 | Moderate |
| nyc_311 | NYC 311 Service Requests (heat/hot water, HVAC complaints) + HPD complaints | City of New York | NYC Open Data Terms of Use (no restrictions per FAQ; agency terms may add) | raw (with attribution) | 3 | 3 | Multi-GB |
| maintnet | MaintNet predictive-maintenance logbook corpus (aviation, automotive, facility) | RIT (Akhbardeh, Desell, Zampieri) | Paper CC BY 4.0; datasets from third-party providers (UND aviation, Connecticut/Baltimore open data) with their own terms | derived-only unless each source verified | 3 | 3 | ~10^4 entries |
| maintnorm | MaintNorm / UWA TLP industrial maintenance short-text corpora | UWA NLP-TLP (Hodkiewicz et al.) | Verify (not checked) | verify | 2 | 4 | Small |
| faa_sdr | FAA Service Difficulty Reports (SDR) — aviation maintenance analogue | FAA | US Government work (public domain) | raw | 2 | 4 | Millions of rows |
| gap_alarms_cx | GAP: public BAS alarm logs & commissioning issue logs | — | — | — | 5 | 0 | — |
| nyc_ll87 | NYC LL87 Energy Audit Data (2019-2024; DOE Audit Template-based) and earlier 2012-2018 | NYC Mayor's Office / DOB | NYC Open Data Terms of Use | raw (with attribution, NYC terms) | 5 | 4 | ~10^4 buildings |
| nyc_ll84 | NYC LL84 Energy & Water Benchmarking Disclosure (2023-present and annual back to 2011) | City of New York | NYC Open Data Terms of Use | raw | 3 | 4 | ~30k properties/yr |
| seattle_bench | Seattle Building Energy Benchmarking 2015-present | City of Seattle OSE | Not specified | derived-only until clarified | 3 | 4 | ~3.5k bldgs/yr |
| boston_berdo | Boston BERDO reported energy & water | City of Boston | ODC PDDL | raw | 3 | 4 | ~2-4k/yr |
| dc_bench | DC Building Energy Benchmarking & BEPS | DC DOEE | CC BY 4.0 | raw | 3 | 4 | ~2-3k/yr |
| chicago_bench | Chicago Energy Benchmarking | City of Chicago | City of Chicago data portal terms (unverified) | verify | 2 | 4 | ~3k/yr |
| cbecs | EIA CBECS public-use microdata (2012, 2018) | US EIA | Public domain (US Gov) | raw | 3 | 5 | Tens of MB |
| urdb | OpenEI Utility Rate Database (URDB) + EIA-861 | NREL/OpenEI; EIA | URDB: public/CC0 (verify); EIA-861 public domain | raw (verify URDB) | 4 | 4 | Small |
| doe_bpd | DOE Building Performance Database (BPD) | DOE/LBNL | Restricted API/terms; record-level data not downloadable | derived-only (aggregate) | 2 | 3 | — |
| energystar_products | ENERGY STAR certified products datasets (light commercial HVAC, heat pumps, RACs, etc.) | US EPA | EPA data license (https://edg.epa.gov/EPA_Data_License.html; public); logo use separately restricted | raw | 3 | 5 | Small (MB) |
| doe_ccd | DOE Compliance Certification Database (CCD) | US DOE | US Government data (public) | raw | 3 | 5 | Small-moderate |
| ahri_directory | AHRI Directory of Certified Product Performance | AHRI | Proprietary; bulk use requires paid data license | no (derived facts only, individually) | 3 | 5 | — |
| mfr_datasheets | Manufacturer datasheets / IOM manuals / sequences | Various OEMs | Copyright (all rights reserved) | no | 4 | 4 | — |

## Top 15 priorities and proposed task types

| # | Source | Proposed task types |
|---|---|---|
| 1 | LBNL FDD datasets (`lbnl_fdd`) | Trend-window fault diagnosis (MCQ + rationale), severity ranking, faulted-vs-normal contrast, "next sensor to check", diagnosis→work order; core of the FDD benchmark split by system type |
| 2 | LBNL Building 59 (`lbnl_b59`) | 24-h RTU/VAV trend interpretation, reheat/simultaneous heat-cool detection, COVID occupancy analysis, raw-vs-cleaned data-quality QA, Brick-grounded QA |
| 3 | BTS + Brick (`bts`) | Point-name decoding/Brick classification, graph QA ("which VAVs does AHU-2 serve?"), sensor drift/stuck detection, multi-building trend summarization |
| 4 | Google Smart Buildings (`google_smart_buildings`) | Setpoint-action→response reasoning, energy/carbon attribution, invalid-observation handling, daily operations brief; pair with sbsim for counterfactuals |
| 5 | ORNL FRP VAV faults (`ornl_frp_vav`) | Real-building VAV diagnosis: stuck damper vs biased airflow sensor discrimination |
| 6 | ASHRAE RP-1312 via LBNL/OpenEI (`ashrae_rp1312`) | Paired AHU-A vs AHU-B comparison, seasonal fault signatures, economizer/valve leak reasoning |
| 7 | DC DGS HVAC work orders (`dc_dgs_workorders`) | Work-order triage (trade/priority/root cause), technician-note writing, recurrence analysis, condition rating→capital plan |
| 8 | NYC LL87 audits (`nyc_ll87`) | System inventory→ECM recommendation with rationale, RCx finding explanation, ECM economics, audit summary generation |
| 9 | Mortar (`mortar`), pending permission | Brick-portable analytics tasks across 90 buildings (schedule leaks, leaky valves, SAT reset), cross-building generalization eval |
| 10 | NIST HP FDD lab data (`nist_hp_fdd`) | Refrigerant-side reasoning (superheat/subcooling), charge/airflow fault estimation for RTU/HP |
| 11 | BDG2 (`bdg2`), BY-SA split | Interval meter anomaly/baseline reasoning, weekend/holiday leak detection, weather sensitivity, EUI benchmarking |
| 12 | URDB + EIA-861 (`urdb`) | Bill computation from interval data + tariff, demand-charge explanation, load-shift value |
| 13 | NYC LL84 / BERDO / DC benchmarking (`nyc_ll84`,`boston_berdo`,`dc_bench`) | Benchmark interpretation, LL97/BEPS compliance & penalty estimation, data-quality flags |
| 14 | CBECS (`cbecs`) | Building-stock priors and "what is typical" Q&A, EUI expectation reasoning |
| 15 | ENERGY STAR + DOE CCD (`energystar_products`,`doe_ccd`) | Nameplate/efficiency lookup, replacement-equipment compliance reasoning |

Honorable mentions: NIST NZERTF and IBAL (clean US-gov lab data), NYC 311 heat complaints (occupant complaint triage), NREL cyber-fault set (OT-security vs mechanical fault), and ecobee DYD OEDI subset (thermostat runtime reasoning).

## License risks

1. **ShareAlike contamination:** BDG2 is CC BY-SA 4.0, so any task set derived from it must also be BY-SA. Publish it as a separate HF config/split, and do not merge it into a CC BY or Apache split.
2. **Unconfirmed licenses on high-value sets:** Google Smart Buildings (CC variant), Mortar (none stated), ORNL FRP VAV, DC DGS work orders, CU-BEMS, and Louisville. Email the maintainers and keep the replies in `licenses/`. Until confirmed, release only derived tasks plus download scripts, not raw mirrors.
3. **ASHRAE-owned data:** RP-1043 public copies have unclear provenance, so don't mirror them. Use derived tasks or ask ASHRAE. RP-1312 is covered by the CC BY OpenEI/LBNL bundle, but don't include ASHRAE report text.
4. **Prohibited/non-redistributable:** Pecan Street, the full ecobee DYD, the AHRI Directory (paid license, scraping risk), OEM datasheets/IOMs, Kaggle GEPIII files, and DOE BPD record-level data.
5. **City open-data terms:** NYC requires attribution, makes no warranty, and lets agencies add terms. Seattle specifies no license. Chicago is unverified. Record the terms version and access date for each.
6. **Privacy:** Work orders and 311 data can contain names, room numbers, or security-sensitive details. Scrub PII and withhold security items (DC already withholds some). Don't attempt re-identification of anonymized buildings (BTS, Mortar).
7. **Pickle/untrusted formats:** BTS ships pickles. Convert them in an isolated sandbox before use.
8. **Synthetic-vs-real disclosure:** Most labeled FDD data (LBNL) is simulated. Tag each task with a `data_origin` field (simulated / lab / field) so the paper and benchmark can report real-data performance separately.

## Detailed entries

### LBNL FDD Datasets (7 HVAC systems; AHU-SD, AHU-DD, RTU, VAV/FPB, FCU, chiller plant, boiler plant) (`lbnl_fdd`)
- **URL:** https://faultdetection.lbl.gov/data ; https://data.openei.org/submissions/5763 ; DOI 10.25984/1881324
- **License:** CC BY 4.0 (OpenEI/OEDI record)
- **Evidence:** OpenEI submission 5763 links CC BY 4.0; page footer: "Content is available under Creative Commons Attribution 4.0 unless otherwise noted." faultdetection.lbl.gov itself shows no license ("©2022 Energy Technologies Area, Berkeley Lab"). Scientific Data 10 (2023) doi 10.1038/s41597-023-02197-w (CC BY article).
- **Contents:** 257 faulted/fault-free condition states, ~8B time-series points, 20 to >100 points per system. Single-duct AHU (5 faults, 1 yr, EnergyPlus+Modelica), chiller plant (7 faults, 1 yr, 1-min), boiler plant (5 faults), RTU (10 faults; simulated + lab + FIELD-measured, 1-183 days), dual-duct AHU (15 faults, HVACSIM+), fan-powered VAV (10), FCU (17), AHU+RTU lab-test sets (24 faults, 1-7 days; includes RP-1312/ERS experiments). Ground-truth fault labels and severity; Brick .ttl semantic models for some.
- **Size:** Hundreds of MB to several GB total (zip of CSV per system; FCU zip + 2 small .ttl on OpenEI)
- **Task ideas:** Windowed trend -> fault diagnosis (multiple choice + free-text rationale); severity ranking; 'which sensor to check next'; rule-based APAR reasoning; fault-free vs faulted contrast pairs; Brick-point lookup; generate work order from diagnosis; benchmark split by system type.
- **Redistribution:** raw (CC BY 4.0, attribution) · **Relevance** 5/5 · **Quality** 5/5
- **Caveats:** Mostly simulated; real/lab portion limited to RTU field and AHU lab sets. Confirm each per-system OpenEI record carries CC BY (likely, OEDI default). Point naming differs by system.

### ASHRAE RP-1312 AHU fault experiments (ERS, Iowa Energy Center) (`ashrae_rp1312`)
- **URL:** https://data.openei.org/submissions/910
- **License:** CC BY 4.0 on OpenEI mirror (bundle 'Data Sets for Evaluation of Building FDD Algorithms'); ASHRAE original terms not found
- **Evidence:** OpenEI 910 links CC BY 4.0, footer "Content is available under Creative Commons Attribution 4.0 unless otherwise noted." data.gov lists 'License: Creative Commons Attribution'. Creators listed incl. 'ASHRAE RP-1312 (Drexel University)'.
- **Contents:** Two identical multi-zone VAV AHUs (AHU-A faulted, AHU-B fault-free) run side by side; 17 faults at multiple intensities across 3 seasons; ~1-min data, ~160 points incl. zone/VAV. (OpenEI 910 zip itself is small 6.7 MB and mainly simulated PNNL AHU/RTU; full RP-1312 is in the LBNL 'AHU and RTU' lab set.)
- **Size:** 7.85 MB (OpenEI 910); full RP-1312 a few hundred MB
- **Task ideas:** Paired faulted vs. reference AHU comparison ('AHU-A vs AHU-B: what differs?'); seasonal fault manifestation; damper/valve leak & stuck diagnosis; economizer reasoning.
- **Redistribution:** raw via CC BY mirror (cite ASHRAE RP-1312 + LBNL); confirm ASHRAE has no conflicting terms · **Relevance** 5/5 · **Quality** 5/5
- **Caveats:** Lab facility (ERS), not a commercial building; ASHRAE copyright on the final report text (do not redistribute report).

### ASHRAE RP-1043 centrifugal chiller fault data (90-ton) (`ashrae_rp1043`)
- **URL:** https://figshare.com/articles/dataset/Chiller_operation_data_set/28435232 (third-party copy); original via ASHRAE research
- **License:** Unclear / ASHRAE-owned; third-party figshare copy's license not verified (403)
- **Evidence:** No ASHRAE license found; figshare upload by an individual (Feb 2025) — uploader may not hold rights.
- **Contents:** 90-ton water-cooled centrifugal chiller; 7 faults (reduced condenser/evaporator flow, refrigerant leak/overcharge, excess oil, condenser fouling, non-condensables) at 4 severities; 64 measured + derived points, 10-s data.
- **Size:** ~49 MB
- **Task ideas:** Chiller fault diagnosis from steady-state snapshots; approach temperatures/subcooling reasoning; severity estimation.
- **Redistribution:** derived-only (do not mirror raw unless ASHRAE grants permission) · **Relevance** 4/5 · **Quality** 5/5
- **Caveats:** Widely used but provenance of public copies is murky; request ASHRAE permission or use LBNL chiller plant (CC BY) instead.

### Google Smart Buildings Dataset (sbsim real-world data) (`google_smart_buildings`)
- **URL:** https://www.tensorflow.org/datasets/catalog/smart_buildings ; https://github.com/google/sbsim
- **License:** Code Apache-2.0; dataset 'Creative Commons' per paper (variant not stated on TFDS/README)
- **Evidence:** Repo LICENSE = Apache License 2.0 (verified). TFDS page has no license field; citation is a 'TODO'. arXiv 2410.03756 states data is open source on TFDS under a Creative Commons license (variant unconfirmed).
- **Contents:** REAL BAS telemetry from Google office buildings: '6 years of detailed telemetric readouts from 3 commercial office buildings' (TFDS currently exposes sb1, 2019-2024). Per-device observations (deviceId, measurementName, value), setpoint actions, and reward/energy cost/carbon/occupancy fields. 5-min steps (105,120 examples/yr).
- **Size:** 10.99 GiB download / 86.77 GiB prepared (TFDS); smaller sb1.zip tabular
- **Task ideas:** 24-h AHU/VAV trend interpretation; setpoint-change -> response reasoning; energy cost attribution; anomaly spotting (sensor stuck/invalid flags); occupancy vs energy; next-day operations brief; calibration-vs-reality comparison with sbsim.
- **Redistribution:** likely raw (pending confirmation of CC variant); safest: derived tasks + pointer · **Relevance** 5/5 · **Quality** 4/5
- **Caveats:** No fault labels; anonymized device IDs; large; confirm license with authors before re-hosting raw slices.

### NIST Net-Zero Energy Residential Test Facility (NZERTF) instrumented data, Years 1-2 (`nist_nzertf`)
- **URL:** https://pages.nist.gov/netzero/data.html
- **License:** NIST open data (https://www.nist.gov/open/license); public
- **Evidence:** data.gov records list license https://www.nist.gov/open/license; data.nist.gov Year 2 record: "These data are public."
- **Contents:** Whole-house testbed (Gaithersburg MD): HVAC (air-source HP, ERV/HRV, dehumidification), PV, DHW, envelope, loads; ~400 channels; minute and hourly CSV by subsystem.
- **Size:** Year 2 all-subsystem minute file ~1.9 GB
- **Task ideas:** Residential HP operation reasoning; defrost cycle identification; energy balance/net-zero accounting; ERV performance checks.
- **Redistribution:** raw (US gov; cite NIST) · **Relevance** 3/5 · **Quality** 5/5
- **Caveats:** Residential, unoccupied (simulated occupancy); no fault labels.

### NIST HVAC&R FDD test data (residential split heat pumps/AC, lab-imposed faults) (`nist_hp_fdd`)
- **URL:** https://nist.gov/el/energy-and-environment-division-73200/hvacr-equipment-performance-group/fault-detection-and
- **License:** NIST public data (presumed nist.gov/open/license; verify per file)
- **Evidence:** Page: "substantial (> 200 Gigabytes) of test data for different residential, split heat pump (and one air-conditioning system)"; license statement not seen.
- **Contents:** Psychrometric-chamber tests with refrigerant under/overcharge, indoor/outdoor airflow, liquid line restriction, non-condensables, TXV faults; steady-state & transient; cooling/heating.
- **Size:** >200 GB
- **Task ideas:** Refrigerant-side diagnostics (superheat/subcooling reasoning); RTU/HP FDD Q&A; numeric charge-fault estimation tasks.
- **Redistribution:** raw likely (US gov) · **Relevance** 4/5 · **Quality** 5/5
- **Caveats:** Lab data; huge; residential equipment.

### NIST Intelligent Building Agents Laboratory (IBAL) data (`nist_ibal`)
- **URL:** https://catalog.data.gov/dataset/intelligent-building-agents-project-data
- **License:** NIST open data license
- **Evidence:** data.gov: public; license NIST open-data license.
- **Contents:** Lab-scale chilled water plant (2 chillers, TES), AHUs, zones; ~300 sensors/actuators at 10-s; experiments dashboard; no labeled faults.
- **Size:** Per-experiment CSV downloads
- **Task ideas:** Chiller plant sequencing reasoning; staging decisions; TES charge/discharge interpretation.
- **Redistribution:** raw (US gov) · **Relevance** 3/5 · **Quality** 4/5
- **Caveats:** Lab plant; normal-operation experiments only.

### ORNL Flexible Research Platform VAV terminal unit fault datasets (`ornl_frp_vav`)
- **URL:** https://www.osti.gov/biblio/2565037 ; Scientific Data vol 12 (2025)
- **License:** Likely CC BY 4.0 (Sci Data / DOE data) — verify on repository
- **Evidence:** Sci Data descriptor 'Datasets of Faults in Variable Air Volume Terminal Units in a Multi-Zone Commercial Building'; dataset 'open-source ... 1 min intervals'. Exact license not seen.
- **Contents:** Real 2-story light-commercial test building, 10 VAV boxes; field-imposed stuck damper and biased discharge-airflow sensor faults + fault-free; 1-min weather + building data.
- **Size:** Hundreds of MB (est.)
- **Task ideas:** VAV box diagnosis from zone temp/airflow/damper trends; 'is it damper or sensor?' discriminative tasks.
- **Redistribution:** raw likely (confirm) · **Relevance** 5/5 · **Quality** 5/5
- **Caveats:** Only two fault types; unoccupied test building.

### ORNL/OpenEI Curated Modeled & Test Fault Data Sets (FRP AFDD test building) (`ornl_frp_modeled`)
- **URL:** https://data.openei.org/submissions/908
- **License:** CC BY (data.gov 'Creative Commons Attribution')
- **Evidence:** data.gov listing 'Curated Modeled Fault Data Set' carries a Creative Commons Attribution license.
- **Contents:** Simulated + tested faults for the FRP building (RTU-served), labeled.
- **Size:** Small (MB)
- **Task ideas:** Supplemental labeled FDD windows.
- **Redistribution:** raw · **Relevance** 3/5 · **Quality** 3/5
- **Caveats:** Mostly modeled.

### Dataset of Cyber-Induced Mechanical Faults on Buildings (network + building data) (`nrel_cyber_faults`)
- **URL:** https://data.nrel.gov/submissions/210
- **License:** CC BY 4.0
- **Evidence:** data.gov record license https://creativecommons.org/licenses/by/4.0/
- **Contents:** Simulated DOE reference building via Alfalfa under rogue-device BACnet attacks; network pcaps + physical points; 2 scenarios.
- **Size:** Moderate
- **Task ideas:** OT-security reasoning: 'is this anomaly a mechanical fault or a malicious command?'; BACnet write-log interpretation.
- **Redistribution:** raw · **Relevance** 3/5 · **Quality** 3/5
- **Caveats:** Simulated.

### PNNL RTU/AHU FDD simulation sets & Building Re-tuning materials (`pnnl_fdd`)
- **URL:** https://data.openei.org/submissions/910 ; https://buildingretuning.pnnl.gov
- **License:** Data: CC BY 4.0 (in OpenEI 910 bundle). Re-tuning training text: PNNL web content (US gov-funded; check copyright notice)
- **Evidence:** OpenEI 910: 'AHU and RTU simulated with PNNL's large office building model', CC BY 4.0.
- **Contents:** Simulated AHU/RTU faults; Re-tuning guides contain trend-chart walkthroughs of real BAS data issues (text + images).
- **Size:** Small
- **Task ideas:** Re-tuning walkthroughs -> worked-example reasoning chains (scheduling, reset, economizer); FDD windows.
- **Redistribution:** data raw; guide text derived-only until verified · **Relevance** 4/5 · **Quality** 4/5
- **Caveats:** Re-tuning materials are mostly figures; check PNNL copyright.

### Building TimeSeries (BTS) dataset (NeurIPS 2024 D&B) + Brick metadata (`bts`)
- **URL:** https://github.com/cruiseresearchgroup/DIEF_BTS ; figshare DOI 10.6084/m9.figshare.28705559
- **License:** Data CC BY 4.0 (figshare); code MIT
- **Evidence:** figshare API for 28705559 and 25912180: license {'name': 'CC BY 4.0', 'url': 'https://creativecommons.org/licenses/by/4.0/'} (verified); repo LICENSE 'MIT License Copyright (c) 2024 CRUISE Research Group'.
- **Contents:** 3 anonymized Australian buildings (Canberra/Newcastle/Melbourne), ~3 years (2021-2024), >10,000 BAS timeseries with Brick classes (hundreds of unique classes), Brick .ttl knowledge graphs, per-site metadata CSV.
- **Size:** Raw 19.0 GB; train-only 2.5 GB (figshare API)
- **Task ideas:** Point classification ('what Brick class is this trend?'); BAS point-name decoding; Brick graph QA ('which VAVs feed from AHU-3?'); anomaly/sensor-drift spotting; trend summarization; metadata-grounded diagnosis.
- **Redistribution:** raw (CC BY 4.0) · **Relevance** 5/5 · **Quality** 4/5
- **Caveats:** No fault labels; units not always annotated; data shipped as Python pickles (pickle can execute code: unpickle only in an isolated sandbox and convert to parquet).

### Brick by Brick 2024/25 challenge (AIcrowd) — BTS subset (`brick_by_brick`)
- **URL:** https://research.csiro.au/dch/projects/nsw-dief/competitions/brick-by-brick
- **License:** Underlying BTS data CC BY 4.0; challenge test labels per AIcrowd rules
- **Evidence:** Same data as BTS (figshare CC BY 4.0); AIcrowd rules not reviewed.
- **Contents:** Multi-label time-series classification of BAS points into Brick classes; train/test windows.
- **Size:** ~2.5 GB train
- **Task ideas:** As BTS; ready-made eval protocol for point tagging.
- **Redistribution:** raw for public BTS parts; do not redistribute hidden test labels · **Relevance** 4/5 · **Quality** 4/5
- **Caveats:** Duplicate of BTS; use BTS directly.

### Mortar testbed (90 buildings, Brick + timeseries) (`mortar`)
- **URL:** https://huggingface.co/datasets/gtfierro/mortar ; https://huggingface.co/datasets/gtfierro/mortargraphs
- **License:** Not stated on HF card; Mortar code BSD-3; original mortardata.org required free account + terms
- **Evidence:** HF card shows no license field (partly unfilled template, 35.5 GB). gtfierro/mortar repo LICENSE: 'BSD 3-Clause License Copyright (c) 2020, Gabe Fierro' (code). Papers: data available at mortardata.org with free account.
- **Contents:** ~90 real commercial/institutional buildings, >9.1B points, Brick models, mostly 15-min, up to several years: AHU, VAV, chiller, meters, zone temps.
- **Size:** 35.5 GB (HF parquet)
- **Task ideas:** Portable-analytics tasks: given Brick model + trends, find simultaneous heating/cooling, leaky valves, schedule issues; SPARQL->natural-language QA; multi-building generalization benchmark.
- **Redistribution:** derived-only until license confirmed with G. Fierro (likely permissive) · **Relevance** 5/5 · **Quality** 4/5
- **Caveats:** mortardata.org original portal no longer the access path; HF viewer 502; license must be confirmed in writing.

### LBNL Building 59 (Wang Hall) three-year operational dataset (`lbnl_b59`)
- **URL:** https://data.openei.org/submissions/5680 ; https://www.osti.gov/biblio/1763770 ; Sci Data 9:156 (2022)
- **License:** CC BY 4.0 (OpenEI footer; Sci Data article CC BY 4.0)
- **Evidence:** OpenEI: "Content is available under Creative Commons Attribution 4.0 unless otherwise noted." Article: CC BY 4.0. (OpenEI page rendered 'No data found' at fetch time; files also via OSTI DOI 10.25584/1763770.)
- **Contents:** Two office floors, >300 sensors/meters 2018-2020: 4 RTUs (30-ton, VAV), VAV zones (temps, airflow, damper, reheat), energy, IEQ, occupant counts (Wi-Fi), weather; cleaned + raw; Brick model + JSON metadata.
- **Size:** ~2.38 GB uncompressed (~263 MB zip)
- **Task ideas:** RTU + VAV 24-h trend reasoning; COVID occupancy-drop energy analysis; reheat/simultaneous heating detection; Brick-grounded QA; raw-vs-cleaned data-quality tasks.
- **Redistribution:** raw (CC BY 4.0) · **Relevance** 5/5 · **Quality** 5/5
- **Caveats:** Single building; no fault labels (but natural anomalies exist).

### CU-BEMS (Chulalongkorn Chamchuri 5, Bangkok) (`cu_bems`)
- **URL:** https://sgrudata.github.io ; Sci Data 7:241 (2020) doi 10.1038/s41597-020-00582-3
- **License:** Article CC BY 4.0; metadata record CC0; data files on GitHub without explicit license
- **Evidence:** Nature JSON-LD for metadata record: license http://creativecommons.org/publicdomain/zero/1.0/; article: 'licensed under a Creative Commons Attribution 4.0 International License'. sgrudata.github.io states no license.
- **Contents:** 7-story office, 33 zones; 1-min AC unit kW, lighting, plug loads, indoor temp/RH/lux; Jul 2018-Dec 2019; 14 CSVs.
- **Size:** ~1 GB (est.)
- **Task ideas:** Split-AC energy diagnostics in hot-humid climate; zone schedule inference; demand peak explanation.
- **Redistribution:** derived-only recommended; raw plausible (ask authors) · **Relevance** 3/5 · **Quality** 4/5
- **Caveats:** Split ACs not central plant; no setpoints/supply temps.

### Brick schema reference models / examples (and ASHRAE 223P examples) (`brick_examples`)
- **URL:** https://brickschema.org ; https://github.com/BrickSchema/Brick
- **License:** BSD-3-Clause (Brick repo)
- **Evidence:** Brick GitHub repository BSD-3 (known; re-verify).
- **Contents:** Example building graphs, point/equipment ontology definitions.
- **Size:** Small
- **Task ideas:** Ontology QA, point-name -> Brick mapping, SPARQL explanation.
- **Redistribution:** raw · **Relevance** 4/5 · **Quality** 4/5
- **Caveats:** Not operational data; pairs well with BTS/Mortar/B59.

### Building Data Genome Project 2 (BDG2) (`bdg2`)
- **URL:** https://github.com/buds-lab/building-data-genome-project-2
- **License:** CC BY-SA 4.0 (ShareAlike!)
- **Evidence:** Repo LICENSE file begins: 'Attribution-ShareAlike 4.0 ...' (verified via raw GitHub).
- **Contents:** 3,053 hourly meters (electricity, chilled water, steam, hot water, gas, water, irrigation, solar) from 1,636 non-residential buildings, 19 sites, 2016-2017, with metadata + weather.
- **Size:** ~2.5 GB
- **Task ideas:** Interval-meter reasoning: baseline vs anomaly, weekend/holiday schedule leaks, chilled-water vs weather sensitivity, meter-data QA, EUI benchmarking tasks.
- **Redistribution:** raw, but derived tasks must be released under CC BY-SA 4.0 (license compatibility issue for a mixed corpus) · **Relevance** 4/5 · **Quality** 4/5
- **Caveats:** ShareAlike can force the derived subset to BY-SA; keep BDG2-derived split separate.

### ASHRAE Great Energy Predictor III (Kaggle 2019) (`gepiii`)
- **URL:** https://www.kaggle.com/c/ashrae-energy-prediction
- **License:** Kaggle competition rules (typically non-commercial/competition use)
- **Evidence:** Rules page not retrieved; data is a subset of BDG2.
- **Contents:** ~1,449 buildings hourly meters (subset of BDG2).
- **Size:** ~2.5 GB
- **Task ideas:** Use BDG2 instead.
- **Redistribution:** no (use BDG2 under CC BY-SA) · **Relevance** 2/5 · **Quality** 4/5
- **Caveats:** Superseded by BDG2 for licensing purposes.

### BuildingsBench (Buildings-900K + 7 real-building eval sets) (`buildingsbench`)
- **URL:** https://data.openei.org/submissions/5859 ; https://github.com/NREL/BuildingsBench
- **License:** Data CC BY 4.0 (OEDI); code BSD-3; each real eval set retains its own license
- **Evidence:** OEDI submission 5859 / data.gov list CC BY 4.0; repo LICENSE 'BSD 3-Clause License Copyright (c) 2023, National Renewable Energy Laboratory' (verified).
- **Contents:** Buildings-900K: synthetic hourly loads from EULP (ResStock/ComStock); real: >1,900 buildings from 7 open datasets (BDG2, Electricity/UCI, SMART*, IDEAL, LCL, Sceaux, Borealis).
- **Size:** Buildings-900K ~110 GB; real sets few GB
- **Task ideas:** Load-shape interpretation; forecast-error explanation; weather normalization tasks.
- **Redistribution:** Buildings-900K raw (CC BY); real subsets per source · **Relevance** 3/5 · **Quality** 4/5
- **Caveats:** Mostly synthetic and whole-building load only; little operator signal.

### ecobee Donate Your Data (DYD) (`ecobee_dyd`)
- **URL:** https://www.ecobee.com/donateyourdata ; OEDI subset doi 10.25584/ecobee/1854924
- **License:** Full DYD: research data-use agreement (no redistribution). 1,000-home 2017 subset on OEDI: 'Publicly accessible' (OEDI default CC BY 4.0, verify)
- **Evidence:** ecobee: data 'completely anonymized before it's shared with researchers'; access via research@ecobee.com. OEDI subset lists 'Publicly accessible License'.
- **Contents:** 5-min smart thermostat data: indoor temp/RH, setpoints, HVAC runtime (heat/cool/aux/fan), remote sensor occupancy, outdoor temp; home metadata.
- **Size:** Subset: ~1,000 homes x 1 yr
- **Task ideas:** Thermostat runtime reasoning (short-cycling, aux heat overuse, setback effectiveness), residential HVAC diagnostics.
- **Redistribution:** subset: raw if CC BY confirmed; full: no · **Relevance** 3/5 · **Quality** 4/5
- **Caveats:** Residential; privacy agreement for full set.

### Pecan Street Dataport (`pecan_street`)
- **URL:** https://www.pecanstreet.org/dataport/
- **License:** Proprietary license tiers; no resale/sub-license
- **Evidence:** Licensing page: free university tier 'limited to faculty, staff and students for academic research purposes', 'cannot be resold or sub-licensed', not for funded research.
- **Contents:** 1-s/1-min circuit-level residential load, PV, EV.
- **Size:** Large
- **Task ideas:** Not usable for public corpus.
- **Redistribution:** no · **Relevance** 2/5 · **Quality** 4/5
- **Caveats:** Exclude from public release; funded research needs paid license.

### UMass Smart* Data Set (`smartstar`)
- **URL:** https://traces.cs.umass.edu/docs/traces/smartstar
- **License:** CC BY 4.0
- **Evidence:** Trace page: 'The Smart* data set is released under a CC BY 4.0 license.' Repository: 'Unless otherwise specified, data on this repository is provided under a CC BY 4.0 license.'
- **Contents:** Homes: circuit-level power, environmental sensors, weather; microgrid of ~400 homes (minute).
- **Size:** Several GB
- **Task ideas:** Residential load disaggregation reasoning; minor relevance.
- **Redistribution:** raw · **Relevance** 2/5 · **Quality** 3/5
- **Caveats:** Residential; some traces privacy-restricted.

### Data center traces (Google ClusterData, Alibaba cluster-trace); LBNL data center (`datacenter_cluster`)
- **URL:** https://github.com/google/cluster-data ; https://github.com/alibaba/clusterdata
- **License:** Google cluster-data CC BY 4.0 (known); Alibaba: repo terms (unverified)
- **Evidence:** Not re-verified in this pass.
- **Contents:** IT workload/machine usage; no facility thermal/cooling plant trends. No public LBNL data-center BAS trend dataset was found.
- **Size:** TB-scale
- **Task ideas:** Little value for building operator tasks; skip.
- **Redistribution:** Google raw; Alibaba verify · **Relevance** 1/5 · **Quality** 3/5
- **Caveats:** Not HVAC data.

### DC DGS public work orders incl. 'DCPS HVAC Work Orders Completed Since Jan 1 2020' and HVAC equipment condition ratings (`dc_dgs_workorders`)
- **URL:** https://dgs.dc.gov/page/dgs-public-work-order-dashboard-draft-test-page
- **License:** Likely DC open data CC BY 4.0 (DC portal default) — verify per file
- **Evidence:** Dashboard lists downloadable 'FY24 DCPS Completed Work Order Request Data', 'DCPS HVAC Work Orders Completed Since January 1, 2020', 'DCPS HVAC Equipment Condition Ratings'; security-related work orders withheld (DC Code § 10–551.07e). DC Open Data datasets use CC BY 4.0 (seen on benchmarking).
- **Contents:** Real school/facility work orders: problem description, trade (HVAC), facility, dates opened/closed, status; HVAC equipment condition scores.
- **Size:** 10^4-10^5 rows (est.)
- **Task ideas:** Work-order triage/classification (trade, priority, likely root cause); 'write the technician note'; seasonal HVAC failure patterns; time-to-close analytics; condition-rating -> capital-planning reasoning.
- **Redistribution:** raw likely (confirm license); scrub any names · **Relevance** 5/5 · **Quality** 3/5
- **Caveats:** Free-text quality varies; may contain staff names; license must be confirmed.

### Louisville Metro KY PM Workorders (open & resolved) (`louisville_pm_wo`)
- **URL:** https://catalog.data.gov/dataset/louisville-metro-ky-pm-workorders-resolved
- **License:** Louisville open data (verify; often public domain/CC)
- **Evidence:** data.gov listing, maintainer LouisvilleMetro; license not captured.
- **Contents:** Property-maintenance/facility work orders with descriptions, dates.
- **Size:** Moderate
- **Task ideas:** Work-order classification; PM vs corrective analysis.
- **Redistribution:** verify · **Relevance** 3/5 · **Quality** 3/5
- **Caveats:** May be property-code enforcement rather than building HVAC; inspect fields.

### NYC 311 Service Requests (heat/hot water, HVAC complaints) + HPD complaints (`nyc_311`)
- **URL:** https://data.cityofnewyork.us (311 Service Requests from 2010 to Present)
- **License:** NYC Open Data Terms of Use (no restrictions per FAQ; agency terms may add)
- **Evidence:** NYC Open Data FAQ: 'no restrictions on the use of Open Data'; terms: users 'agree to any additional terms of use defined by the agencies'.
- **Contents:** Millions of complaints incl. HEAT/HOT WATER, with descriptors, timestamps, resolution text.
- **Size:** Multi-GB
- **Task ideas:** Occupant complaint triage -> likely cause (boiler, steam trap, thermostat); weather-correlated complaint reasoning.
- **Redistribution:** raw (with attribution) · **Relevance** 3/5 · **Quality** 3/5
- **Caveats:** Residential tenant complaints; short descriptors, not technician notes.

### MaintNet predictive-maintenance logbook corpus (aviation, automotive, facility) (`maintnet`)
- **URL:** https://arxiv.org/abs/2005.12443
- **License:** Paper CC BY 4.0; datasets from third-party providers (UND aviation, Connecticut/Baltimore open data) with their own terms
- **Evidence:** COLING demo: resources 'made freely available to the research community via MaintNet'; only CC BY 4.0 statement covers the paper.
- **Contents:** Short maintenance log entries; facility set from Baltimore City; tools for abbreviation expansion, term banks.
- **Size:** ~10^4 entries
- **Task ideas:** Maintenance-shorthand normalization ('RPLCD BLWR MTR'); log -> structured work order; abbreviation glossary for facility techs.
- **Redistribution:** derived-only unless each source verified · **Relevance** 3/5 · **Quality** 3/5
- **Caveats:** Hosting site availability uncertain.

### MaintNorm / UWA TLP industrial maintenance short-text corpora (`maintnorm`)
- **URL:** https://github.com/nlp-tlp/maintnorm
- **License:** Verify (not checked)
- **Evidence:** Not verified.
- **Contents:** Annotated industrial (mining) maintenance work-order texts for normalization/masking.
- **Size:** Small
- **Task ideas:** Work-order text normalization analogue.
- **Redistribution:** verify · **Relevance** 2/5 · **Quality** 4/5
- **Caveats:** Mining equipment, not buildings.

### FAA Service Difficulty Reports (SDR) — aviation maintenance analogue (`faa_sdr`)
- **URL:** https://www.faa.gov/av-info/download_SDR
- **License:** US Government work (public domain)
- **Evidence:** FAA SDRS FAQ: records 'available to FAA personnel, industry users, and the public'; yearly CSV downloads.
- **Contents:** Free-text mechanic discrepancy/corrective-action narratives with part/ATA codes.
- **Size:** Millions of rows
- **Task ideas:** Analogue for discrepancy -> corrective action reasoning; style for technician-note generation.
- **Redistribution:** raw · **Relevance** 2/5 · **Quality** 4/5
- **Caveats:** Domain shift (aircraft).

### GAP: public BAS alarm logs & commissioning issue logs (`gap_alarms_cx`)
- **URL:** —
- **License:** —
- **Evidence:** No public, licensed BAS alarm-log or Cx issues-log dataset found in this survey.
- **Contents:** None found. Closest: NREL cyber-fault BACnet logs (simulated), DC DGS work orders, LBNL FDD labels.
- **Size:** —
- **Task ideas:** Must be synthesized (sim engine fault injection -> alarm streams) or obtained via partner MOUs (UArizona Facilities Management CMMS + BAS alarms) with de-identification.
- **Redistribution:** — · **Relevance** 5/5 · **Quality** 0/5
- **Caveats:** Biggest data gap; plan partner data or simulation.

### NYC LL87 Energy Audit Data (2019-2024; DOE Audit Template-based) and earlier 2012-2018 (`nyc_ll87`)
- **URL:** https://data.cityofnewyork.us/d/au6c-jqvf
- **License:** NYC Open Data Terms of Use
- **Evidence:** data.gov: 'Non-Federal dataset covered by different Terms of Use'; description: 'detailed building-level energy audit results, collected using the U.S. Department of Energy's Asset Score Audit Template'.
- **Contents:** Building-level audit results: HVAC system types, equipment inventory, ages, controls, recommended ECMs, estimated savings/costs, RCx findings.
- **Size:** ~10^4 buildings
- **Task ideas:** Audit reasoning: 'given these systems, which ECMs are plausible and why?'; RCx finding explanation; ECM payback calc; schema-to-narrative audit summaries.
- **Redistribution:** raw (with attribution, NYC terms) · **Relevance** 5/5 · **Quality** 4/5
- **Caveats:** Schema changed between 2012-18 and 2019-24 sets; self-reported by auditors.

### NYC LL84 Energy & Water Benchmarking Disclosure (2023-present and annual back to 2011) (`nyc_ll84`)
- **URL:** https://data.cityofnewyork.us/d/5zyy-y8am
- **License:** NYC Open Data Terms of Use
- **Evidence:** data.gov catalog; Portfolio Manager-derived; terms as NYC Open Data.
- **Contents:** Annual ESPM metrics per property: EUI, ENERGY STAR score, fuel splits, GHG, water; LL97 linkage.
- **Size:** ~30k properties/yr
- **Task ideas:** Benchmark interpretation, LL97 penalty estimation, peer comparison narratives, data-quality flagging.
- **Redistribution:** raw · **Relevance** 3/5 · **Quality** 4/5
- **Caveats:** Self-reported; annual only.

### Seattle Building Energy Benchmarking 2015-present (`seattle_bench`)
- **URL:** https://data.seattle.gov (Building Energy Benchmarking Data, 2015-Present)
- **License:** Not specified
- **Evidence:** data.gov: 'License: No license information was provided'; Seattle catalog license_id 'notspecified'.
- **Contents:** Annual ESPM metrics.
- **Size:** ~3.5k bldgs/yr
- **Task ideas:** As LL84.
- **Redistribution:** derived-only until clarified · **Relevance** 3/5 · **Quality** 4/5
- **Caveats:** Ask energybenchmarking@seattle.gov.

### Boston BERDO reported energy & water (`boston_berdo`)
- **URL:** https://data.boston.gov/dataset/b09a8b71-274b-4365-9ce6-49b8b44602ef
- **License:** ODC PDDL
- **Evidence:** data.boston.gov lists 'Open Data Commons Public Domain Dedication and License (PDDL)'.
- **Contents:** Annual energy/water/emissions per large building.
- **Size:** ~2-4k/yr
- **Task ideas:** As LL84; emissions compliance reasoning.
- **Redistribution:** raw · **Relevance** 3/5 · **Quality** 4/5
- **Caveats:** Annual only.

### DC Building Energy Benchmarking & BEPS (`dc_bench`)
- **URL:** https://catalog.data.gov/dataset/building-energy-benchmarking
- **License:** CC BY 4.0
- **Evidence:** data.gov harvest of DC record: license https://creativecommons.org/licenses/by/4.0
- **Contents:** Annual ESPM metrics; BEPS compliance.
- **Size:** ~2-3k/yr
- **Task ideas:** BEPS pathway reasoning.
- **Redistribution:** raw · **Relevance** 3/5 · **Quality** 4/5
- **Caveats:** Annual only.

### Chicago Energy Benchmarking (`chicago_bench`)
- **URL:** https://data.cityofchicago.org (Chicago Energy Benchmarking)
- **License:** City of Chicago data portal terms (unverified)
- **Evidence:** Not verified this pass.
- **Contents:** Annual ESPM metrics.
- **Size:** ~3k/yr
- **Task ideas:** As LL84.
- **Redistribution:** verify · **Relevance** 2/5 · **Quality** 4/5
- **Caveats:** Terms historically include disclaimer/attribution.

### EIA CBECS public-use microdata (2012, 2018) (`cbecs`)
- **URL:** https://www.eia.gov/consumption/commercial/data/2018/
- **License:** Public domain (US Gov)
- **Evidence:** EIA: 'U.S. Government publications are in the public domain and are not subject to copyright protection'; data.gov: 'Other (Public Domain)'.
- **Contents:** ~6,400 buildings (2018): HVAC system types, controls/EMCS, schedules, end-use consumption estimates, weights.
- **Size:** Tens of MB
- **Task ideas:** Building-stock priors: 'typical HVAC for 50k ft² office in 2B'; EUI expectation reasoning; survey-grounded Q&A.
- **Redistribution:** raw · **Relevance** 3/5 · **Quality** 5/5
- **Caveats:** Perturbed/top-coded; annual.

### OpenEI Utility Rate Database (URDB) + EIA-861 (`urdb`)
- **URL:** https://openei.org/wiki/Utility_Rate_Database ; https://www.eia.gov/electricity/data/eia861/
- **License:** URDB: public/CC0 (verify); EIA-861 public domain
- **Evidence:** Not re-verified this pass.
- **Contents:** Tariff structures (TOU, demand charges, tiers); utility sales/customers.
- **Size:** Small
- **Task ideas:** Utility-bill reasoning: compute bill from interval data + tariff; demand-charge explanation; peak-shaving value.
- **Redistribution:** raw (verify URDB) · **Relevance** 4/5 · **Quality** 4/5
- **Caveats:** Pair with BDG2/B59 interval data for synthetic-but-grounded bills.

### DOE Building Performance Database (BPD) (`doe_bpd`)
- **URL:** https://bpd.lbl.gov
- **License:** Restricted API/terms; record-level data not downloadable
- **Evidence:** Known access model (aggregated queries only); not re-verified.
- **Contents:** ~1M building records aggregated stats.
- **Size:** —
- **Task ideas:** Aggregate peer stats only.
- **Redistribution:** derived-only (aggregate) · **Relevance** 2/5 · **Quality** 3/5
- **Caveats:** Record-level not public.

### ENERGY STAR certified products datasets (light commercial HVAC, heat pumps, RACs, etc.) (`energystar_products`)
- **URL:** https://data.energystar.gov
- **License:** EPA data license (https://edg.epa.gov/EPA_Data_License.html; public); logo use separately restricted
- **Evidence:** data.gov listings link EPA_Data_License; EPA: 40+ datasets via SODA API, updated daily.
- **Contents:** Model-level ratings: capacity, SEER2/EER2/IEER/HSPF2, COP, refrigerant, brand, model numbers.
- **Size:** Small (MB)
- **Task ideas:** Nameplate reasoning: 'is this replacement unit compliant/efficient?'; part-load efficiency comparisons; equipment selection Q&A.
- **Redistribution:** raw · **Relevance** 3/5 · **Quality** 5/5
- **Caveats:** Do not imply EPA endorsement.

### DOE Compliance Certification Database (CCD) (`doe_ccd`)
- **URL:** https://www.regulations.doe.gov/certification-data/
- **License:** US Government data (public)
- **Evidence:** Federal public database; license statement not re-verified.
- **Contents:** Certified efficiency ratings for DOE-covered equipment (commercial unitary AC/HP, PTAC, boilers, furnaces, water heaters, motors, etc.).
- **Size:** Small-moderate
- **Task ideas:** Minimum-efficiency compliance checks; nameplate lookup tasks.
- **Redistribution:** raw · **Relevance** 3/5 · **Quality** 5/5
- **Caveats:** Coverage limited to DOE-regulated products.

### AHRI Directory of Certified Product Performance (`ahri_directory`)
- **URL:** https://ahrinet.org/certification/license-ahri-directory-data
- **License:** Proprietary; bulk use requires paid data license
- **Evidence:** AHRI: public site 'caps query downloads at 250 records'; Data Subscription Program under signed license agreement.
- **Contents:** Certified ratings incl. chillers (IPLV), RTUs, VRF, etc.
- **Size:** —
- **Task ideas:** Only facts in prose; no bulk mirroring.
- **Redistribution:** no (derived facts only, individually) · **Relevance** 3/5 · **Quality** 5/5
- **Caveats:** Do not scrape.

### Manufacturer datasheets / IOM manuals / sequences (`mfr_datasheets`)
- **URL:** —
- **License:** Copyright (all rights reserved)
- **Evidence:** Standard OEM copyright notices.
- **Contents:** Performance tables, fault code lists, troubleshooting charts.
- **Size:** —
- **Task ideas:** Use for internal reference/fact extraction only; paraphrase generic knowledge; never redistribute text/tables.
- **Redistribution:** no · **Relevance** 4/5 · **Quality** 4/5
- **Caveats:** Fault-code tables are valuable but copyrighted; seek OEM permission for a few key ones.
