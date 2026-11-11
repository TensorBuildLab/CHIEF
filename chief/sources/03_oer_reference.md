# 03 — Open Educational Resources, Encyclopedic & Community Q&A sources

Survey date: 2026-11-11. Scope: OER textbooks and courses, Wikipedia and sister projects, Stack Exchange, open engineering references and software documentation, and copyrighted practitioner sites (marked as not redistributable). The machine-readable version is `03_oer_reference.json`. Its `license_class` field takes one of three values: `redistributable`, `research-only` (NC/ND/restrictive), or `copyrighted`. Its `license_verified` field is false wherever this session could not confirm the license from a primary page.

## Summary

- **Two findings change earlier assumptions:**
  1. **OpenStax relicensed its books from CC BY 4.0 to CC BY-NC-SA 4.0 on 2026-03-19.** GitHub commits `b375d3f610` (University Physics bundle) and `5182c46ee4` (College Physics bundle) carry the message "updating license to CC BY NC-SA". Copies released before that date stay CC BY 4.0, because a CC license already granted cannot be withdrawn. **Pin the pre-change commits:** `db44eb99` (University Physics, 2026-02-02) and `f98d7a79` (College Physics, 2026-02-04). Cite these hashes in the paper.
  2. **Stack Exchange no longer posts official dumps to archive.org (since July 2024).** The official download sits behind a login, and the user must tick a box affirming they will not use the file for LLM training. Community re-uploads under CC BY-SA continue: archive.org `stackexchange_20251231` (91.6 GB), Academic Torrents, and HF `flymin/stackexchange_20260331`. SE inserted "watermark"/poisoned rows into the 2025-06-30 dump, and the community has published a filtering list for them.
- **Largest redistributable volume:** a curated Wikipedia subset (CC BY-SA) and Stack Exchange Q&A (CC BY-SA). The relevant SE slice across DIY, Engineering, Physics and Electrical Engineering is roughly 75k questions and 60M tokens.
- **Highest density per token among redistributable sources:**
  - Kuphaldt's *Lessons in Industrial Instrumentation* (CC BY 4.0, about 3,800 pages, covering PID, valves, sensors, motor control and PLCs).
  - *Basic HVAC* (Lee, CC BY 4.0).
  - *Building Maintenance & Construction* (UH Manoa, CC BY).
  - PsychroLib and CoolProp docs (MIT).
  - Open-source building software docs: EnergyPlus Engineering Reference, Modelica Buildings, Brick/Haystack (BSD and similar permissive licenses).
- **Mostly NC-SA:** many good engineering OER, including MIT OCW, most LibreTexts engineering books (e.g., Yan Thermodynamics), the TRU plumbing series and the eCampusOntario HRAC book. Treat these as a separate research-only subset that is not released.
- **Highest-value practitioner text is copyrighted:** Building Science Corporation, Green Building Advisor, Energy Vanguard, Engineering ToolBox, BOC and NCCER. BSC explicitly forbids reposting and allows only personal, educational, non-commercial use. Use these only as topic taxonomies or for evaluation design, or ask for written permission.
- **Overall estimate of redistributable text in this area:** roughly 100–130M tokens before deduplication. Of that, about 60M is SE Q&A, about 10–30M is Wikipedia (see below) and about 10M is textbooks and docs. Research-only NC material adds about 5–10M.

## Wikipedia sizing

Live category BFS run against the MediaWiki API on 2026-11-11 (main namespace pages, cumulative unique counts):

| Seed category | Direct pages (depth 0) | Depth 1 | Depth 2 |
|---|---|---|---|
| Heating, ventilation, and air conditioning | 251 | 615 | 1,213 (44 subcats) |
| Psychrometrics | 21 | 58 | 154 |
| Building automation | 46 | 427 | — |
| Building engineering | 325 (23 subcats) | | |
| Thermodynamics | 250 | | |
| Building materials | 287 | | |
| Fluid mechanics | 178 | | |
| Energy conservation | 172 | | |
| Cooling technology | 164 | | |
| Sustainable building | 162 | | |
| Heat transfer | 161 | | |
| Lighting | 156 | | |
| Sensors | 153 | | |
| Plumbing | 145 | | |
| Electric power distribution | 127 | | |
| Pumps | 122 | | |
| Electric motors | 109 | | |
| Low-energy building | 99 | | |
| Electrical wiring | 87 | | |
| Refrigerants | 86 | | |
| Valves / Boilers / Fire protection | 72 / 70 / 68 | | |
| Indoor air pollution / Heat exchangers / Energy efficiency | 41 / 40 / 39 | | |
| Heat pumps / Building insulation materials / Ventilation fans | 32 / 32 / 29 | | |

The depth-0 pages across about 35 seed categories add up to roughly 3,800. HVAC grows about 4.8× from depth 0 to depth 2. That implies about 12–18k unique pages at depth 2 before filtering. Full BFS runs were cut short by API rate limits (429). Use the dump-based categorylinks route for the real run.

Gross counts at depth 2 or more include heavy drift. For example, Lighting pulls in stage and art lighting, and Energy conservation pulls in policy pages. After keyword or embedding filtering, a realistic core is **~6–10k (best guess 8k) articles, about ~8–20M (best guess 12M) tokens**. Wikipedia is not novel content for LLMs, but curating and upsampling it gives cheap breadth on equipment and terminology.

**Recommended extraction route:**

1. Take the enwiki `pages-articles-multistream.xml.bz2` dump, or the HF `wikimedia/wikipedia` parquet. Note that the HF parquet has **no categories**.
2. Add `categorylinks.sql.gz`, `page.sql.gz` and `linktarget.sql.gz` from dumps.wikimedia.org, which is the category graph.
3. Run a BFS from about 40 seed categories (HVAC, Refrigerants, Cooling technology, Psychrometrics, Heat transfer, Building engineering, Building automation, Plumbing, Fire protection, Lighting, Electrical wiring, Electric motors, Pumps, Boilers, Indoor air pollution, Building insulation materials, Energy conservation in buildings, Facility management, Acoustics, and so on) to depth 3.
4. Join on page_id, then apply a relevance classifier.
5. Keep the title, URL and revision ID for the CC BY-SA attribution.

`wikimedia/structured-wikipedia` (Enterprise, CC BY-SA/GFDL) is an alternative source with parsed sections.

Wikibooks are small. *Geothermal Heating and Cooling*, *Weatherization*, *House Construction*, *Energy Efficiency Reference*, *Engineering Thermodynamics* and *Design and Organization of Data Centers* total about 300k tokens, and many pages are stubs. Wikiversity is negligible.

## Stack Exchange sizing

Live API counts, 2026-11:

| Site | Total Q / A | Relevant tags (question counts) | Est. relevant Q | Est. tokens |
|---|---|---|---|---|
| diy (Home Improvement) | 93,580 / 151,488 | electrical 19,210; plumbing 7,960; hvac 3,689; insulation 2,128; thermostat 1,403; water-heater 1,284; air-conditioning 1,248; furnace 1,240; ducts 583; boiler 554; hot-water 524; ventilation 498; heat-pump 351; humidity 238; vapor-barrier 231; condensation 202; mini-split 147; dehumidifier 122; radiant-heating 104 | ~35k | ~25M |
| engineering | 17,535 / 23,238 | mechanical-eng 4,709; electrical-eng 1,573; fluid-mechanics 1,272; control-eng 789; thermodynamics 737; heat-transfer 571; pumps 252; hvac 153 | ~6k | ~5M |
| physics | 248,859 / 368,522 | thermodynamics 15,730; fluid-dynamics 7,306; temperature 3,745; heat-engine 383; humidity 180 | ~22k | ~20M |
| electronics (EE) | — | transformer 3,998; ac 3,683; motor 3,666; relay 3,525; sensor 3,336; three-phase 969; induction-motor 781; PFC 329; plc 306; vfd 258; contactor 122 | ~15k | ~12M |

Caveats:

- DIY is residential, not commercial BAS.
- Filter to score ≥ 1 or accepted answers.
- Keep the author and URL for attribution.
- The release must be CC BY-SA.
- Disclose the SE download-agreement tension in the paper. The CC BY-SA license grants the use, but SE's clickwrap asks downloaders not to use the dump for LLM training. A third-party mirror avoids accepting that contract.
- Check the dumps for watermark/poison rows.

## Full table

Ratings are 1–5. Rel = relevance to a building operator. Q = quality. Tokens are rough estimates.

| id | Source | License (class) | Size | Tokens | Rel | Q | Bulk route |
|---|---|---|---|---|---|---|---|
| wikipedia_en_building | Wikipedia building/HVAC subset | CC BY-SA 4.0 (R) | ~6–10k (best guess 8k) articles | ~8–20M (best guess 12M) | 4 | 4 | enwiki dump + categorylinks |
| wikibooks_en | Wikibooks (Geothermal HC, Weatherization, House Construction…) | CC BY-SA (R) | ~10–15 books | 0.3M | 3 | 2 | enwikibooks dump |
| wikiversity_en | Wikiversity | CC BY-SA (R) | <200 pages | 0.2M | 2 | 2 | dump |
| appropedia | Appropedia | CC BY-SA (R, unverified) | ~1–2k pages | 1.5M | 2 | 2 | MediaWiki API |
| openei_wiki | OpenEI wiki | open, per-item (unverified) | — | — | 2 | 2 | API |
| se_diy | SE Home Improvement | CC BY-SA (R*) | ~35k Q | 25M | 4 | 3 | archive.org community dump |
| se_engineering | SE Engineering | CC BY-SA (R*) | ~6k Q | 5M | 3 | 3 | same |
| se_physics | SE Physics (thermo/fluids) | CC BY-SA (R*) | ~22k Q | 20M | 3 | 4 | same |
| se_electronics | SE EE (power/motors) | CC BY-SA (R*) | ~15k Q | 12M | 3 | 4 | same |
| se_other | SE small sites | CC BY-SA (R*) | few k | 2M | 2 | 2 | same |
| openstax_physics_ccby_snapshot | OpenStax Univ./College Physics (pre-2026-03-19) | CC BY 4.0 snapshot (R) | ~600 relevant pp | 0.35M | 3 | 5 | git checkout pinned commit |
| libretexts_physics_openstax_mirror | LibreTexts mirror of OpenStax | CC BY 4.0 per page (R, check) | same | — | 3 | 5 | LibreTexts export |
| libretexts_yan_thermo | Intro to Engineering Thermodynamics (Yan) | CC BY-NC-SA 4.0 (NC) | 200 pp | 0.12M | 3 | 4 | export |
| libretexts_barmeir_fluids | Fluid Mechanics (Bar-Meir/Potto) | GFDL (R, copyleft) | 600 pp | 0.4M | 3 | 3 | export / potto.org |
| libretexts_workforce_hvac | Workforce LibreTexts HVAC & power plant shelf | mixed: CC BY / CC BY-NC | 3 works | 0.25M | 5 | 3 | export |
| bccampus_basic_hvac | Basic HVAC (Lee 2021) | CC BY 4.0 (R) | ~200 pp | 0.12M | 5 | 4 | Pressbooks export |
| bccampus_trades_common_core | BC Trades Common Core | CC BY 4.0 reported (verify) | ~20 books | 0.8M | 3 | 3 | Pressbooks |
| tru_bc_plumbing | BC Plumbing apprenticeship (TRU) | CC BY-NC-SA 4.0 (NC) | ~2,000 pp | 1.0M | 4 | 4 | Pressbooks |
| ecampus_ontario_hrac | Heating, Refrigeration & AC (eCampusOntario) | CC BY-NC-SA 4.0 (NC) | ~200 pp | 0.12M | 5 | 3 | Pressbooks |
| umn_otl_building_maintenance | Building Maintenance & Construction (UH Manoa) | CC BY (R) | 250 pp | 0.15M | 5 | 3 | OTL PDF/XML |
| kuphaldt_lii | Lessons in Industrial Instrumentation + worksheets | CC BY 4.0 (R) | ~3,800 pp | 2.5M | 5 | 5 | ibiblio PDF + LaTeX |
| kuphaldt_liec | Lessons in Electric Circuits I–VI | Design Science License (R, verify) | ~2,000 pp | 1.2M | 4 | 4 | ibiblio |
| mit_ocw_building | MIT OCW 4.401, 4.42J, 2.005/2.006, 2.51, 4.430 | CC BY-NC-SA 4.0 (NC) | ~6–10 courses | 1.5M | 4 | 5 | course zips |
| nptel_rac | NPTEL Refrigeration & AC (IIT KGP) + related | unverified (treat NC) | ~900 pp | 0.6M | 5 | 5 | archive.nptel.ac.in |
| lienhard_aht | A Heat Transfer Textbook 6e | personal/non-profit use only (NC) | 810 pp | 0.55M | 4 | 5 | PDF |
| wikibooks_thermo | Wikibooks Eng. Thermodynamics/Fluids | CC BY-SA (R) | 2 books | 0.1M | 3 | 2 | dump |
| powers_nd_thermo | Powers, Lecture Notes on Thermodynamics | CC BY-NC-ND 3.0 (NC/ND) | ~600 pp | 0.4M | 3 | 5 | PDF |
| psychrolib | PsychroLib docs & code | MIT (R) | 1 repo | 0.06M | 4 | 5 | git |
| coolprop_docs | CoolProp docs | MIT (R) | ~400 pp | 0.4M | 3 | 5 | git |
| oss_building_docs | EnergyPlus Eng. Ref/I-O Ref, Modelica Buildings, Brick, Haystack, VOLTTRON | BSD-3 / AFL / Apache (R, verify) | ~5,000 pp | 4M | 5 | 5 | git |
| engineering_toolbox | Engineering ToolBox | copyright (C) | 10k+ pp | — | 4 | 3 | none |
| bsc_buildingscience | Building Science Corp. | copyright; NC personal use, no repost (C) | ~1,000 docs | ~8M | 5 | 5 | permission only |
| gba | Green Building Advisor | copyright, paywall (C) | ~10k | — | 4 | 4 | none |
| energy_vanguard | Energy Vanguard blog | copyright (C) | ~1,500 posts | — | 4 | 4 | none |
| basc_pnnl | DOE Building America Solution Center | gov-funded, "freely used" (R, informal) | ~1,000 guides | 3M | 4 | 4 | crawl / ask PNNL |
| femp_om_guide | FEMP O&M Best Practices Guide | US gov (R, verify) | ~300 pp | 0.2M | 5 | 4 | PDF |
| doe_open_courses | PNNL Building Re-tuning training etc. | gov-funded, unclear (verify) | ~10 modules | 0.4M | 5 | 5 | downloads |
| boc | Building Operator Certification | proprietary (C) | 16 modules | — | 5 | 5 | outline only |
| nccer | NCCER curricula | copyright (C) | — | — | 4 | 4 | none |
| extension | Penn State / Purdue / UMN Extension | mostly copyright (C) | hundreds | — | 2 | 3 | per item |

R = redistributable. R* = license allows it, but the SE download agreement conflicts (see caveats). NC = research-only. C = copyrighted.

## Top 15 priorities

1. **Kuphaldt, *Lessons in Industrial Instrumentation* (CC BY 4.0).** About 2.5M tokens of top-quality controls and instrumentation material (PID tuning, control valves, sensors, VFDs, relay logic and PLCs). This is the closest permissive match to BAS operation, and the LaTeX source makes it easy to clean.
2. **Open building-software docs (EnergyPlus Engineering Reference, Modelica Buildings, Brick/Haystack).** Permissive licenses and rigorous HVAC component and control physics. Brick/Haystack add the point-naming semantics a BAS assistant needs. These may overlap another agent's scope.
3. **Stack Exchange DIY (CC BY-SA).** About 35k real troubleshooting Q&A pairs on thermostats, furnaces, heat pumps, water heaters, condensation and wiring. They are naturally conversational, which suits an assistant.
4. **Wikipedia curated subset (CC BY-SA).** Broad coverage of equipment, terminology and physics. Use the category graph plus a classifier.
5. ***Basic HVAC* (Lee, CC BY 4.0).** HVAC controls for apprentices, at exactly the right level.
6. ***Building Maintenance & Construction* (UH Manoa, CC BY).** Facilities maintenance tasks, plumbing, electrical and work-order management, which fits the operator persona.
7. **PsychroLib (MIT).** Authoritative psychrometric equations. Use it as a seed for synthetic, verifiable Q&A and for tool-calling training.
8. **FEMP O&M Best Practices Guide and PNNL Building Re-tuning materials (US gov).** The most operator-specific open text available. Confirm the license, and coordinate with the government-sources agent.
9. **SE Physics thermo/fluids and SE EE power/motors (CC BY-SA).** About 35k high-quality explanatory answers on fundamentals.
10. **OpenStax physics, pinned CC BY snapshot.** Clean, pedagogical fundamentals of heat, thermodynamics, fluids and circuits. Pin the commit hash.
11. **CoolProp docs (MIT).** Refrigerant and humid-air property documentation, which can also serve as tool documentation.
12. ***Lessons in Electric Circuits* (DSL).** Motors, transformers, 3-phase power and ladder logic. Confirm DSL compatibility before mixing with CC BY-SA.
13. **Bar-Meir *Fluid Mechanics* (GFDL).** The only permissive full fluid-mechanics text found. Keep it in a GFDL-labelled shard.
14. **BASC (DOE/PNNL).** Envelope, ventilation and moisture installation guides. Get written confirmation of the reuse terms.
15. **Research-only NC subset: MIT OCW 4.401/4.42J, NPTEL RAC, TRU Plumbing, eCampusOntario HRAC, Yan.** High relevance, especially NPTEL RAC and MIT 4.42J. Use them for internal training and ablations only. Contact NPTEL to confirm its license. Do not release them.

## License risks and handling

- **ShareAlike contamination.** If CC BY-SA text (Wikipedia, SE) is mixed into the same released files, those files must be CC BY-SA. Release the dataset as license-sharded subsets (cc-by, cc-by-sa, gfdl, mit/bsd, public-domain), with a per-record `license` field and `source_url`/`author`/`revision` for attribution. GFDL (Bar-Meir) and DSL (Kuphaldt LIEC) are copyleft licenses that are not CC. Keep them in separate shards with the full license text.
- **NC/ND.** MIT OCW, most LibreTexts engineering books, TRU Plumbing, eCampusOntario HRAC, Powers (ND) and Lienhard (no license) must stay out of the public release. Even NC training is debatable for ND works if text is transformed, so document it in the paper as research use only. Whether model weights trained on NC data inherit NC is legally unsettled, so state this explicitly.
- **OpenStax relicensing (2026-03).** Using the current openstax.org text would make it NC-SA. Use only pre-2026-03-19 sources (GitHub commits, older LibreTexts mirrors and archived PDFs), and record the provenance.
- **Stack Exchange.** The license (CC BY-SA) permits training and redistribution. The official download is gated by a contract-style affirmation not to use it for LLM training, so using community mirrors is defensible but should be disclosed. Watermark/poison rows were found in the 2025-06 dump. Answers posted before May 2011 are CC BY-SA 2.5, those up to 2018 are CC BY-SA 3.0, and later ones are CC BY-SA 4.0, so keep per-post license versions.
- **Government-funded but contractor-authored work** (PNNL/Battelle, NREL/Alliance). These are not automatically public domain under 17 USC 105. Check each document's notice (many carry "Battelle Memorial Institute" copyright with a government-use license).
- **Copyrighted practitioner content** (BSC, GBA, Energy Vanguard, Engineering ToolBox, BOC, NCCER, ASHRAE). Exclude it from training and release. Use it only for topic coverage lists and evaluation question design, written independently. BSC states explicitly that it does not allow reposting; written permission can be requested at info@buildingscience.com.
- **Unverified items** (`license_verified: false` in the JSON) need a manual check before ingestion. Several Pressbooks sites (opentextbc.ca) are behind Cloudflare and could not be fetched automatically.
