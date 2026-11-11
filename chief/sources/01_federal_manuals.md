# 01: US federal facility, engineering & O&M publications: source survey

Compiled 2026-11-11. Machine-readable version: `01_federal_manuals.json` (34 entries, same ids).
Token estimates use about 500 tokens/page. Spot checks support this: the FEMP O&M guide is 321 pp and about 800k chars (≈200k tokens, ~620 tok/pp); the NASA RCM guide is 472 pp and about 810k chars.

## Summary

- **Volume.** The federal corpus is large and mostly redistributable. The raw total across the surveyed sources is about **110M tokens**, not counting OSTI (about 100M on its own). A curated, operator-relevant core with a low license risk is about **30–40M tokens**.
- **Strongest sources for an operator model.** Ranked by text quality and license certainty:
  1. Army TM 5-6xx O&M/commissioning manuals.
  2. DoD UFC/UFM, including the new 2026 UFM O&M series and the inactive O&M UFCs.
  3. FEMP O&M Best Practices Guide.
  4. NASA RCM/Cx guides.
  5. DOE Fundamentals Handbooks.
  6. DOE AMO sourcebooks.
  7. EPA IAQ/ENERGY STAR guidance.
  8. OSHA/CDC/eCFR safety and water-hygiene material.
- **DoD markings.** Every DoD document checked carries **"APPROVED FOR PUBLIC RELEASE; DISTRIBUTION UNLIMITED"**. Examples: UFC 3-410-01 (2025), FC 3-401-02N (2024), UFM 3-560-01 (2026), TM 5-692-1. Each also carries a standard clause that copyrighted excerpts are "identified at point of use". Those excerpts must be detected and removed.
- **WBDG site.** www.wbdg.org was rebuilt as a React SPA (the HTML is an empty shell plus an `/api/`). The **legacy Drupal mirror `legacy.wbdg.org` still serves server-rendered index tables** with direct PDF links. The PDFs themselves are served from `www.wbdg.org/FFC/...`, which redirects to the S3 bucket `nibs-s3-wbdg3-production`. Missing files return a 134-byte S3 error, which makes cheap HEAD probing possible.
- **WBDG articles are not public domain.** The pages state "© 2026 National Institute of Building Sciences. All rights reserved." Harvest the government PDFs WBDG hosts, not NIBS's articles.
- **Lab-authored DOE material is not strictly a federal work.** This covers PNNL, NREL and LBNL documents such as the FEMP O&M guide, the AMO sourcebooks and the re-tuning materials. They are contractor works with a government-use license, not 17 U.S.C. 105 works. They are widely treated as public, but the FEMP O&M guide alone contains about 40 "Reprinted with permission of …" third-party items.
- **New finding.** The Navy Seabee *Utilitiesman* rate manual (NAVEDTRA 14265A, 2010) is Distribution A, yet states it "contains approved copyrighted material". It has excellent HVAC/plumbing/boiler content but a high license risk.

### How the main sites can be accessed

| Site | What happened | Workaround |
|---|---|---|
| legacy.wbdg.org | Index tables parse cleanly | — |
| www.wbdg.org | JS SPA; probing its `/api/` was blocked by my permission sandbox | Use legacy.wbdg.org |
| osha.gov, cdc.gov, fema.gov, e-publishing.af.mil | Return 403 to plain curl | Browser-like client |
| cfm.va.gov/til | Index pages now redirect to the JS app vatilms.va.gov | Direct legacy PDF URLs still work |
| sites.ntc.doe.gov | TLS certificate fails to verify | Use energy.gov/documents/doe-hdbk-* |

## Full table

Ratings: Rel = relevance to a building operator (1–5); Q = quality (1–5). Tokens are in millions (M).

| id | Source | Publisher | License (short) | Format | Docs | Pages | Tokens | Rel | Q | Bulk download |
|---|---|---|---|---|---|---|---|---|---|---|
| army_tm_5_6xx | Army TM 5-6xx facility O&M (5-692-1/2, 5-693, 5-694, 5-697, 5-698-1..6, 5-686, 5-690, 5-650 boiler plants, 5-642, 5-815-1…) | Army/USACE via WBDG | PD, explicit "public property and not subject to copyright" | PDF | ~20 | ~4,500 | 2.3 | 5 | 4 | `wbdg.org/FFC/ARMYCOE/COETM/tm_5_XXX.pdf` (HEAD-probed) |
| dod_ufm_om | Unified Facilities Manuals (UFM), 2026 O&M series (generators, power distribution, electrical safety, cathodic protection, water/wastewater, fuel) | DoD | PD, Dist. A | PDF | 17 | ~2,500 | 1.3 | 5 | 5 | legacy.wbdg.org/dod/ufc table |
| dod_ufc_inactive_om | Inactive/archived O&M UFCs (3-410-05N Heating Systems O&M, 3-410-06N Central Heating Plants O&M, 3-430-07 boiler inspection, 3-430-08N…) | DoD | PD, Dist. A | PDF (some scanned) | ~40 | ~6,000 | 3.0 | 5 | 3 | `/FFC/DOD/UFC/INACTIVE/` and `/ARCHIVES/` (no index; probe names) |
| dod_ufc_current | Current UFC/FC/UFS (148 docs; e.g., 3-410-01 HVAC 2025, 3-410-02 DDC, 3-470-01 UMCS, 3-430-11 boiler I&C, 3-420-01 plumbing, 3-501-01, 3-520-01, 4-010-06 FRCS cyber, FC 3-401-02N EBCx) | DoD | PD, Dist. A; copyrighted excerpts flagged inline | PDF | 148 (~40 relevant) | ~17,000 | 8.5 (≈2.5 relevant) | 4 | 5 | legacy.wbdg.org/dod/ufc → `/FFC/DOD/UFC/*.pdf` |
| dod_ufgs | UFGS guide specs (Div 22/23/25/26, 01 91 00 Cx, 23 05 93 TAB, 23 09 xx/25 BAS) | DoD | PD, Dist. A | PDF + SpecsIntact XML ZIP | ~700 | ~20,000 | 10 | 3 | 4 | UFGS_COMPLETE.pdf (57 MB), per-section PDFs, TOC |
| navfac_mo_manuals | NAVFAC MO manuals (MO-209 steam/HW/compressed air distribution, MO-206 compressor plants, MO-322 inspection, MO-321 facilities mgmt…) | NAVFAC | PD (old; no explicit statement checked) | PDF (scanned) | ~22 | ~5,000 | 2.5 | 4 | 3 | legacy.wbdg.org/navy/mo-manuals (20 PDFs) |
| navy_criteria_milhdbk | Navy DMs, MIL-HDBKs (419A grounding, DM 3.15, 1003/3 HVAC), NAVFAC P-pubs (P-602, P-604 E-SAFE) | NAVFAC/DoD | PD, Dist. A typical | PDF | ~30 | ~4,000 | 2.0 | 3 | 3 | legacy WBDG /navy/criteria-manuals, /navy/p-pubs |
| dod_ecb_tsewg_rcm | USACE ECBs (refrigerants, control-system cyber), TSEWG electrical TPs, DoD 4151.22-M RCM | USACE/DoD | PD | PDF | ~140 | ~3,000 | 1.5 | 3 | 4 | legacy WBDG /dod/ecb, /dod/supp-tech-documents |
| af_afman_32 | AF CE manuals (AFMAN 32-1068 Heating Systems & Unfired Pressure Vessels; electrical/water/energy) | Dept. of the Air Force | PD; "no releasability restrictions" (typical) | PDF | ~25 | ~2,000 | 1.0 | 4 | 4 | static.e-publishing.af.mil/production/1/<owner>/publication/<pub>/<pub>.pdf |
| erdc_cerl_dtic | ERDC/CERL + DTIC Dist-A reports (UMCS guide SR-22-1, RCx guide SR-18-1, LonWorks strategy, ESTCP controls) | Army ERDC, DTIC | PD (govt-authored); contractor items vary | PDF, DSpace/OAI | ~500 relevant | ~40,000 | 20 | 4 | 4 | ERDC Knowledge Core (hdl 11681), apps.dtic.mil/sti/pdfs/AD*.pdf |
| femp_om_bp_guide | FEMP O&M Best Practices Guide R3.0 (2010) | DOE FEMP / PNNL | Contractor work, DOE-sponsored; ~40 third-party "reprinted with permission" items | PDF | 1 | 321 | 0.16 | 5 | 5 | wbdg.org/FFC/DOE/DOECRIT/femp_omguide.pdf; chapters at www1.eere.energy.gov/femp/pdfs/OM_N.pdf |
| femp_guides | Other FEMP guides/fact sheets (Metering BP, Cx for Federal Facilities, data centers, benchmarking) | DOE FEMP | DOE: "Government information at DOE websites is in the public domain" | PDF/HTML | ~150 | ~6,000 | 3.0 | 4 | 4 | crawl energy.gov/femp; WBDG /doe/criteria |
| doe_fundamentals_hdbk | DOE Fundamentals Handbooks 1011 Electrical, 1012 Thermo/HT/Fluids, 1013 I&C, 1015 Chemistry, 1016 Prints, 1017 Materials, 1018 Mechanical | DOE | PD (DOE std, cancelled 2016 → NTC textbooks) | PDF | 18 vols | ~3,200 | 1.6 | 4 | 5 | energy.gov/documents/doe-hdbk-XXXX-YY-volN; sites.ntc.doe.gov/partners/tr/Training Textbooks/ |
| doe_amo_sourcebooks | AMO/IEDO sourcebooks (steam, compressed air, pumps, fans, motors, process heat) + tip sheets | DOE AMO / NREL, LBNL | Contractor work; co-branded editions need a check | PDF | ~120 | ~1,500 | 0.75 | 4 | 5 | energy.gov/sites/prod/files/2014/05/... (steam, fan, pump, motor verified) |
| osti_doe_lab_reports | OSTI DOE lab reports (re-tuning, FDD, G36, retrofit guides) | DOE OSTI | Varies; lab = govt-licensed; journal articles copyrighted | PDF + JSON API | ~5,000 curated | ~200,000 | 100 | 4 | 4 | osti.gov/api/v1/records (verified JSON) |
| pnnl_retuning | PNNL Building Re-tuning guides & training | PNNL/Battelle | DOE-funded; no license on page; confirm | PDF/PPT | ~40 | ~1,500 | 0.75 | 5 | 5 | pnnl.gov/projects/building-re-tuning; OSTI copies |
| nasa_facilities | NASA RCM Guide 2008 (472 pp), RCBEA 2004, Cx Guide 2015, Facilities Design Std | NASA | PD; no copyright notices in RCM full-text scan | PDF | 11 | ~1,500 | 0.75 | 5 | 5 | nasa.gov PDF; legacy WBDG /nasa/guides-handbooks |
| va_til | VA TIL: ~25 design manuals (HVAC 2017 rev 2024; Steam/HHW/Boilers 2024), master specs, Cx, operation checklists | VA CFM | PD (VA-authored) | PDF/DOCX | ~600 | ~25,000 | 12.5 | 4 | 4 | direct cfm.va.gov/til/dmanual/*.pdf; index is JS (vatilms.va.gov) |
| gsa_p100_and_criteria | GSA P100 2024, GSA Cx Guide 2020, Design Guide for Operational Excellence 2019, +20 criteria | GSA | PD | PDF | ~25 | ~2,000 | 1.0 | 3 | 4 | gsa.gov/system/files/P100 2024 Final_0.pdf (12 MB); WBDG /gsa/criteria |
| gsa_sftool | Sustainable Facilities Tool | GSA | PD | HTML | ~300 | ~1,500 | 0.75 | 3 | 3 | crawl sftool.gov |
| nih_drm | NIH Design Requirements Manual Rev 2.1 (2024), data-center guide | NIH ORF | PD (verify) | PDF | 2 | ~900 | 0.45 | 3 | 5 | legacy WBDG /nih/criteria |
| smithsonian_standards | SI Facilities Design Standards 2021 (3 vols), FP&LS manual | Smithsonian | UNCERTAIN (trust instrumentality) | PDF | 10 | ~1,500 | 0.75 | 2 | 4 | legacy WBDG /si/smithsonian-criteria |
| epa_energystar_bum_pm | ENERGY STAR Building Upgrade Manual (2008, 265 pp) + Portfolio Manager technical references | EPA | PD; ENERGY STAR mark is a trademark | PDF/HTML | ~40 | ~900 | 0.45 | 5 | 4 | BUM moved (energystar.gov link 404); WBDG/UNT copies; PM glossary live |
| epa_iaq | EPA Building Air Quality guide (live PDF), I-BEAM text modules (archived), IAQ Tools for Schools, moisture/mold, asbestos O&M | EPA (+NIOSH) | PD (EPA default) | PDF/HTML | ~60 | ~2,500 | 1.25 | 5 | 4 | epa.gov PDFs; UNT End-of-Term archive for I-BEAM |
| cdc_niosh | CDC Legionella WMP toolkit (36 pp), healthcare environmental infection control, NIOSH IEQ, HHE reports | CDC/NIOSH | PD with CDC-stated exceptions | HTML/PDF | ~300 | ~8,000 | 4.0 | 4 | 4 | browser-UA crawl; NIOSHTIC-2 |
| osha | OSHA Technical Manual (IAQ, ventilation, heat stress, pressure vessels), LOTO, confined space, electrical | DOL/OSHA | PD with DOL-stated exceptions | HTML/PDF | ~150 | ~2,500 | 1.25 | 4 | 4 | browser-UA crawl of /otm |
| ecfr_regs | 29 CFR 1910, 40 CFR 82 Subpart F (Section 608), 10 CFR 430/431/436 | OFR/GPO | PD (law) | XML API | ~30 parts | ~3,000 | 1.5 | 4 | 5 | ecfr.gov/api/versioner/v1/full/... |
| epa_section608 | EPA refrigerant management & technician guidance; AIM Act transitions | EPA | PD | HTML/PDF | ~40 | ~300 | 0.15 | 4 | 4 | crawl epa.gov/section608 |
| fema_building_science | FEMA P-series (P-348 utility flood protection, P-1019 emergency power, E-74 nonstructural) | FEMA (ATC contractors) | PD; contractor figures to check | PDF | ~60 | ~8,000 | 4.0 | 3 | 4 | P-787 catalog → fema.gov PDFs |
| nist_building_pubs | NIST TNs/IRs on HVAC FDD (APAR/VPACC), BACnet, Cx, CONTAM | NIST EL | PD (NIST staff works; GCRs excluded) | PDF | ~300 | ~15,000 | 7.5 | 4 | 5 | nvlpubs.nist.gov URL patterns |
| navedtra_rate_manuals | Navy Utilitiesman / Construction Electrician rate training manuals | Navy NETC | MIXED: Dist A but "contains approved copyrighted material" | PDF | ~30 | ~8,000 | 4.0 | 5 | 4 | media.defense.gov; DTIC (older editions) |
| better_buildings_sc | Better Buildings Solution Center (3,000+ resources) | DOE + partners | MIXED: partner uploads copyrighted | HTML/PDF | ~3,000 | ~20,000 | 10 | 4 | 3 | crawl /solutions, /toolkits (item-level triage) |
| wbdg_articles | WBDG articles/resource pages | NIBS | **© NIBS, all rights reserved** | HTML | ~500 | ~5,000 | 2.5 | 4 | 4 | EXCLUDE (or license from NIBS) |
| mirrors_everyspec_tpub | EverySpec, tpub.com, Scribd mirrors | private | Not open | — | — | — | — | 2 | 2 | discovery only; fetch from .gov/.mil |

Full per-source topics, license evidence quotes, download recipes and caveats are in the JSON.

## Top 15 priority sources

1. **Army TM 5-692-1 / 5-692-2 / 5-697 / 5-694 / 5-698-x (C4ISR series).**
   - Equipment-by-equipment minimum maintenance activities for chillers, boilers, cooling towers, pumps, generators, UPS and switchgear, plus commissioning and RCM procedures.
   - The best license statement found: "public property and not subject to copyright".
2. **FEMP O&M Best Practices Guide R3.0.**
   - The single best operator-oriented text: maintenance program types, predictive technologies, and O&M ideas per equipment type with checklists.
   - Only about 160k tokens, but extremely dense. Strip the ~40 permissioned figures.
3. **UFM 2026 O&M series.**
   - Brand-new, Distribution A, clean modern text (e.g., UFM 3-560-01 Electrical Safety, 230 pp).
4. **Inactive O&M UFCs (3-410-05N, 3-410-06N, 3-430-07, 3-430-08N).**
   - The only DoD HVAC/heating-plant *operating* manuals.
   - Dated, but they have no modern equivalent. Tag them as historical.
5. **NASA RCM Guide (2008) + Commissioning Guide (2015) + RCBEA.**
   - PT&I, condition monitoring and acceptance testing. A full-text scan found no copyright flags.
6. **DOE Fundamentals Handbooks (1011, 1012, 1013, 1016, 1018).**
   - Rigorous physics, I&C, prints and mechanical-equipment pedagogy (pumps, valves, heat exchangers, cooling towers, compressors). A clean federal standard.
7. **Current UFC HVAC/controls subset.**
   - 3-410-01 (2025), 3-401-01, 3-410-02 DDC, 3-470-01 UMCS, 3-430-11 boiler I&C, 4-010-06 FRCS cyber, FC 3-401-02N EBCx.
   - Current, authoritative, consistently formatted.
8. **EPA IAQ: Building Air Quality guide + I-BEAM text modules + Tools for Schools.**
   - Canonical facility-manager IAQ guidance. I-BEAM was written explicitly for building operators.
9. **DOE AMO sourcebooks (steam, pumps, fans, motors, compressed air).**
   - Central-plant energy optimization and system-level reasoning.
10. **ENERGY STAR Building Upgrade Manual + Portfolio Manager technical references.**
    - Staged upgrade methodology, benchmarking and EUI/score math. Facility managers use these daily.
11. **PNNL Building Re-tuning (via OSTI copies).**
    - Directly matches the BAS-operator task: trend-based diagnosis and control-measure fixes. Confirm the license with PNNL.
12. **eCFR safety/refrigerant regulations + OSHA OTM/LOTO + EPA Section 608.**
    - Grounds the model on legally required safety and refrigerant handling. The regulation text is unambiguous PD.
13. **CDC Legionella WMP toolkit + healthcare environmental infection control guidance.**
    - Cooling-tower and domestic-water hygiene is a core operator responsibility.
14. **VA TIL HVAC and Steam/Boiler design manuals + operation checklists.**
    - Modern (2024) mechanical criteria with plant detail. Getting the index needs work (JS app).
15. **NIST building/controls publications (FDD APAR/VPACC rules, BACnet, Cx).**
    - Rule-based FDD knowledge maps directly onto BAS operator reasoning. NIST staff works are PD.

Runners-up:
- **UFGS Div 23/25 + 01 91 00.** Sequences, TAB and startup testing; heavy cleaning needed.
- **NAVFAC MO-209/206/322.** Scanned.
- **AFMAN 32-1068.**
- **ERDC/CERL UMCS and RCx guides.**

## License risks

1. **Copyrighted excerpts inside DoD criteria.** Every UFC/FC/UFM checked says: "Any copyrighted material included in this UFC is identified at its point of use. Use of the copyrighted material apart from this UFC must have the permission of the copyright holder."
   - Mitigation: regex-scan for "©", "copyright", "reprinted with permission", "courtesy of" and "used with permission", plus figure/table captions citing ASHRAE, NFPA, SMACNA, ACGIH or vendors. Drop those blocks, and log what was removed (for the paper).
2. **Lab/contractor-authored DOE documents** (PNNL/Battelle, NREL/Alliance, LBNL/UC, ORNL/UT-Battelle).
   - These are not 17 U.S.C. 105 works. The government holds a license and the contractor may hold copyright.
   - DOE's site policy calls government information public domain, but it is silent on lab works.
   - FEMP O&M Guide: about 40 "Reprinted with permission of …" items (Boiler Efficiency Institute, National Board, Marley, Pump World, Apogee, Kaeser, Univ. of Nebraska …).
   - Mitigation: include the text, exclude permissioned material, and state the contractor provenance in the dataset card. Ideally get a blanket confirmation from DOE/FEMP or the labs. OSTI "Rights" metadata helps.
3. **Trade-association co-branded sourcebooks.** The compressed air (Compressed Air Challenge), pump (Hydraulic Institute) and fan (AMCA) editions may carry partner copyright pages. Check each title page.
4. **Navy NAVEDTRA rate training manuals.** The 2010 Utilitiesman Basic is Distribution A yet states it "contains approved copyrighted material and is only available for distribution through DoD restricted websites". Exclude recent editions unless the Navy clarifies. Distribution A ≠ copyright-free.
5. **WBDG articles.** The pages say "© 2026 National Institute of Building Sciences. All rights reserved." NIBS is a non-profit, not a federal agency.
   - Only the federal PDFs hosted on WBDG are PD. Provenance should cite the issuing agency, not WBDG, as the author.
6. **Better Buildings Solution Center.** Much of the content is partner-contributed (corporate/university). It needs item-level triage; keep only DOE- or lab-authored items.
7. **Smithsonian.** A trust instrumentality, so copyright status is unclear. Keep it out of the core release unless SI confirms.
8. **CDC/EPA/DOL exceptions.** Each agency's policy carves out contractor/grantee or third-party content:
   - CDC: "restricted… developed by government contractors or grantees, or licensed from a third party".
   - DOL: "Some content - including both images and text - may be the copyrighted property of others".
   - EPA: "Individual documents… may have different copyright conditions".
   - Images and figures are the main risk. Text-only extraction lowers it substantially.
9. **Incorporated-by-reference standards.** The CFR, UFC, P100 and VA manuals cite ASHRAE 90.1/62.1/170/188, NFPA 70/70B/99, etc. Do not ingest those standards, and watch for verbatim table reproduction (e.g., ventilation-rate tables).
10. **Trademarks and endorsement.** ENERGY STAR marks, agency seals and logos must not imply endorsement (DOL and EPA say so explicitly). Credit lines are requested, not mandatory: TM manuals ask for "Department of the Army TM 5-692-1 …" credit, and DOE asks for "appropriate acknowledgement". Keep per-document attribution metadata.
11. **Mirrors.** EverySpec, tpub.com and Scribd copies should not be the redistribution source. Re-fetch from .gov/.mil URLs and record the origin URL plus a retrieval date.
12. **Foreign copyright.** CDC notes that US government works may be protected abroad. For a global HF release, state "public domain in the United States" and list contractor works separately.
13. **Outdated or superseded content (not a license issue, but a safety one).**
    - Inactive UFCs, MO manuals, TMs from 2001-07, the 2008 BUM and the 1991 BAQ contain superseded refrigerant, code and asbestos-era practice.
    - Tag each document with its date and status (active/inactive/cancelled) so training and evaluation can down-weight or caveat them.

## Verification notes (this session)

- **Verified live (HTTP 200).**
  - legacy.wbdg.org pages: /dod/ufc (148 PDF rows), /dod/ufgs, /navy/mo-manuals (20), /doe/criteria (8), /gsa/criteria (23), /nasa/guides-handbooks (11), /nih/criteria, /epa/criteria (32), /dod/ecb (57), /dod/supp-tech-documents (59).
  - The TM 5-xxx PDFs listed above.
  - femp_omguide.pdf (7.4 MB), OM_1.pdf, steamsourcebook.pdf, motors/fan/pump sourcebooks, nasa-rcmguide.pdf, dmHVAC.pdf (16 MB), P100 2024 (12.4 MB), UFGS_COMPLETE.pdf (57 MB), epa iaq.pdf, the OSTI API, and the PM glossary.
- **Text-checked license statements (pypdf).** UFC 3-410-01 2025c1 (63 pp), FC 3-401-02N (84 pp), UFM 3-560-01 (230 pp), TM 5-692-1 (261 pp), FEMP O&M guide (321 pp), NASA RCM (472 pp), AMO steam sourcebook (64 pp).
- **Not verified.** Exact UFGS section count (~700 is an estimate). VA TIL counts (from the WBDG VA category list: Design Manuals 25, Design Guides 30, …). Air Force releasability wording. The FEMA, NIST and Smithsonian license pages beyond what is quoted. Third-party pages in co-branded AMO sourcebooks.
