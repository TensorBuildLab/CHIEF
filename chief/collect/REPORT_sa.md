# CHIEF share-alike group (tier A-SA): Wikipedia + Stack Exchange

Collected 2026-11-11 by `chief/collect/wiki.py` and `chief/collect/stackexchange.py`. Both outputs are CC BY-SA and must be released as separate share-alike shards.

## Summary

| Group | Records | Characters | Est. tokens (chars/4) | Output |
|---|---|---|---|---|
| Wikipedia | 6,299 articles | 57,438,255 | 14.4 M | `data/chief/text/wiki.jsonl` |
| Stack Exchange | 71,274 questions (102,935 answers) | 179,590,905 | 44.9 M | `data/chief/text/stackexchange.jsonl` |
| **Total** | | 237,029,160 | **59.3 M** | |

Record fields: `id, title, url, license, tier="A-SA", attribution, text, n_chars, taxonomy, tags, score` plus extras (wiki: `revision, timestamp, dump, seeds, relevance`; SE: `site, n_answers, answer_scores, accepted, date`). Raw manifests (common.Record): `data/chief/raw/wiki/manifest.jsonl` (one per article), `data/chief/raw/stackexchange/manifest.jsonl` (one per site archive).

## Sources (exact URLs and dump dates)

### Wikipedia: official Wikimedia dump `enwiki` 20261101 (files dated 2026-11-07)

- https://dumps.wikimedia.org/enwiki/20261101/enwiki-20261101-page.sql.gz
- https://dumps.wikimedia.org/enwiki/20261101/enwiki-20261101-categorylinks.sql.gz
- https://dumps.wikimedia.org/enwiki/20261101/enwiki-20261101-linktarget.sql.gz
- https://dumps.wikimedia.org/enwiki/20261101/enwiki-20261101-pages-articles-multistream.xml.bz2
- https://dumps.wikimedia.org/enwiki/20261101/enwiki-20261101-pages-articles-multistream-index.txt.bz2

The three SQL tables match the dump's md5sums (`raw/wiki/files/md5sums.txt`). Wikimedia publishes no checksum for the recombined multistream XML or index, so those were checked by byte size against `dumpstatus.json` (27,019,419,473 and 285,898,652 bytes). Article text comes from the same 2026-11 dump, not the 2023 HF parquet. Only the needed bz2 streams are decompressed, located through the multistream index. Each record keeps its revision id and timestamp, and its permalink `index.php?title=...&oldid=REV` is the CC BY-SA attribution.

### Stack Exchange: community re-upload of the data dump 2025-12-31

- Item: https://archive.org/details/stackexchange_20251231 (LICENSE.txt, README.md mirrored in `raw/stackexchange/files/`)
- https://archive.org/download/stackexchange_20251231/stackexchange_20251231/diy.stackexchange.com.7z
- https://archive.org/download/stackexchange_20251231/stackexchange_20251231/engineering.stackexchange.com.7z
- https://archive.org/download/stackexchange_20251231/stackexchange_20251231/physics.stackexchange.com.7z
- https://archive.org/download/stackexchange_20251231/stackexchange_20251231/electronics.stackexchange.com.7z
- https://archive.org/download/stackexchange_20251231/stackexchange_20251231/sustainability.stackexchange.com.7z

The md5 of every archive matches the archive.org metadata. The official login-gated download, whose clickwrap forbids LLM training, was **not** used; disclose this in the paper. Per-post licence comes from the `ContentLicense` attribute (CC BY-SA 2.5 before 2011-04-08, 3.0 up to 2018-05-01, 4.0 after). The record `license` is an SPDX `AND` of every post's version.

**Watermarks.** The community list (github.com/LunarWatcher/se-data-dump-transformer, docs/meta/Known watermarks.md) documents fabricated rows only in the 2025-06-30 dumps: Ids 1000000001 and 1000000010, OwnerUserId -1, created 2025-06-01T01:0x. The collector drops any post with Id >= 1e9 or that signature. **No such rows were found in 2025-12-31** (count 0 for every site), which matches the mirror README.

## Wikipedia

### Method

1. Category graph from `page` (ns 0 non-redirect + ns 14), `linktarget` (ns 14) and `categorylinks` (`cl_from`, `cl_type`, `cl_target_id`; 2026 schema without `cl_to`): 7.26 M articles, 210.6 M page links and 10.1 M subcategory links.
2. BFS runs from the seed categories with a depth limit per seed (1-3). Every non-seed category must avoid a negative name regex (people, companies, by-country, history, fiction, vehicles, ships, engines, nuclear, astronomy, ...) and an explicit exclusion list. Strict seeds (Thermodynamics, Fluid mechanics, Lighting, Building materials, Sensors, Acoustics, Maintenance, Water supply/treatment, ...) need an on-topic keyword from depth 1; the others need one from depth 2. Every decision is logged in `data/chief/raw/wiki/categories.jsonl`.
3. Article filter: drop biographies, companies, disambiguation, specific buildings and places (by the article's own categories), List/Index/Outline/Timeline/Comparison titles, `page_len` < 2,000 bytes, cleaned text < 1,000 chars, and domain-lexicon density < 3.5 hits per 1,000 chars (dropped titles are in `raw/wiki/dropped_low_relevance.tsv`). The remaining articles are ranked by the number of selected categories, seed count, depth and length, with a cap of 10k.
4. Cleaning with mwparserfromhell drops refs, templates (except inline value templates such as convert, val, nowrap, lang and math), files and categories, the See also / References / External links / Further reading / Notes / Bibliography sections, and comments. `<math>` is kept as `$...$` LaTeX, tables become `a | b | c` rows, and headings become Markdown `##`.

Selection log:
```
categories included: 291; pruned: 585
candidate articles: 11,100
dropped: {'article-category': 885, 'short': 854, 'title': 107} kept: 9254
selected: 9,254
8,571 bz2 streams to decode for 9,254 pages
text-stage drops: {'low_relevance': 2593, 'short_clean': 362}
wrote 6,299 articles, 57,438,255 chars (~14.4M tokens)
```

### Included categories (291; 585 pruned; full log with parent/seed/depth in `raw/wiki/categories.jsonl`)

- **Heating, ventilation, and air conditioning**: Heating, ventilation, and air conditioning, Cooling technology (d1), Temperature control (d1), Heating (d1), Ventilation (d1), Passive cooling (d1), Heat pumps (d2), Coolants (d2), Heat exchangers (d2), District cooling (d2), Cooling towers (d2), Refrigerators (d2), Residential heating appliances (d2), Heaters (d2), Residential heating (d2), Induction heating (d2), Stoves (d2), Electric heating (d2), District heating (d2), Ventilation fans (d2), Passive ventilation (d2), Refrigerants (d3), Fireplaces (d3), Solar thermal energy (d3), Cogeneration (d3)
- **Refrigeration**: Refrigeration
- **Psychrometrics**: Psychrometrics
- **Heat transfer**: Heat transfer, Convection (d1), Heat conduction (d1)
- **Thermodynamics**: Thermodynamics, Thermodynamic processes (d1), Thermodynamic properties (d1), Branches of thermodynamics (d1), Thermodynamic models (d1), Thermodynamic equations (d1), Thermodynamic systems (d1)
- **Fluid mechanics**: Fluid mechanics, Fluid dynamics (d1), Non-Newtonian fluids (d1), Discrete-phase flow (d1), Fluid statics (d1), Fluid power (d1), Dimensionless numbers of fluid mechanics (d1), Multiphase flow (d1)
- **Building engineering**: Building engineering, Elevators (d1), Building materials (d1), Piping (d1), Fire protection (d1), Electrical wiring (d1), Building technology (d1), Sustainable building (d1), Plastering (d1), Building automation (d1), Building codes (d1), Heating plants (d1), Plumbing (d2), Concrete (d2), Bricks (d2), Moisture protection (d2), Electrical systems (d2), Building stone (d2), Reflective building components (d2), Thermoplastics (d2), Building insulation materials (d2), Recycled building materials (d2), Roof tiles (d2), Valves (d2), Pipe manufacture (d2), Passive fire protection (d2), Active fire protection (d2), Fire test standards (d2), Switches (d2), Safety switches (d2), Electrical cables (d2), Construction technology (d2), Low-energy building (d2), Solar architecture (d2), Water conservation tools (d2), Energy-saving lighting (d2), Sustainable building rating systems (d2), Home automation (d2)
- **Energy conservation**: Energy conservation, Solar-powered devices (d1)
- **Low-energy building**: Building energy rating (d1)
- **Energy efficiency**: Energy efficiency
- **Building insulation materials**: Insulation fibers (d1)
- **Building materials**: Metals (d1), Composite materials (d1), Fasteners (d1), Plastics (d1), Aluminium composite panels (d1), Rammed earth (d1), Terracotta (d1), Asphalt (d1), Artificial stone (d1), Tiling (d1), Stainless steel (d1), Aggregate (composite) (d1)
- **Pumps**: Pumps, Vacuum pumps (d1), Windpumps (d1), Liquid-piston pumps (d1), Hydraulic rams (d1)
- **Fans**: Fans
- **Boilers**: Boilers
- **Valves**: Plumbing valves (d1), Safety valves (d1), Air valves (d1)
- **Plumbing**: Brazing and soldering (d1), Tubing (material) (d1), Backflow (d1), Domestic water heating (d1)
- **Electrical wiring**: Mains power connectors (d1)
- **Electric motors**: Electric motors, AC motors (d1), DC motors (d1), Electric motor control (d1), Induction motors (d2)
- **Electric power distribution**: Electric power distribution, Electric power quality (d1), Electricity meters (d1), Over-current protection devices (d1)
- **Facility management**: Facility management
- **Indoor air pollution**: Indoor air pollution, Formaldehyde (d1)
- **Lighting**: Lighting, Neon lighting (d1), Architectural lighting design (d1), Light fixtures (d1), Types of lamp (d1)
- **Sensors**: Sensors, Detectors (d1), Gas sensors (d1), Thermocouples (d1), Sensor technology (d1)
- **Building defects**: Building defects
- **Water heating**: Water heating
- **Humidity and hygrometry**: Humidity and hygrometry
- **Noise control**: Noise control
- **Acoustics**: Acoustics, Units of sound (d1), Acoustic measurement (d1), Acoustic equations (d1)
- **Control engineering**: Control engineering, Automation (d1), Control devices (d1)
- **Electrical safety**: Electrical safety, Electromagnetic compatibility (d1)
- **Electrical components**: Electrical components, Electrical connectors (d1), Electric power systems components (d1)
- **Water supply**: Water supply, Drinking water (d1), Water supply infrastructure (d1), Rainwater harvesting (d1), Water purification plant (d1)
- **Water treatment**: Water treatment, Water filters (d1), Water treatment facilities (d1), Sewerage infrastructure (d1), Stormwater management (d1), Industrial water treatment (d1)
- **Air filters**: Air filters, Air pollution control systems (d1), Solid-gas separation (d1), Respirators (d1), Particulate control (d2)
- **Air pollution control systems**: Volatile organic compound abatement (d1)
- **Compressors**: Compressors
- **Electrical generators**: Electrical generators, Steam generators (d1), Alternators (d1), Turbo generators (d1)
- **Electric transformers**: Electric transformers
- **Electric power systems components**: Power cables (d1), Electrical power connectors (d1), Uninterruptible power supply (d1), Dielectric gases (d1), Fuses (d1), Inverters (d1)
- **Fire detection and alarm**: Fire detection and alarm
- **Fire suppression**: Fire suppression, Fire suppression agents (d1)
- **Maintenance**: Maintenance, Installation, maintenance, and repair occupations (d1), Cleaning and maintenance occupations (d1)
- **Demand response**: Demand response
- **Measuring instruments**: Measuring instruments, Thermometers (d1), Pressure gauges (d1), Flow meters (d1), Dynamometers (d1), Electrical test equipment (d1), Galvanometers (d1), Electrical meters (d1), Voltmeters (d1), Density meters (d1), Viscosity meters (d1), Ammeters (d1)
- **Pressure gauges**: Vacuum gauges (d1)
- **Industrial automation**: Industrial automation, Malware targeting industrial control systems (d1)
- **Programmable logic controllers**: Programmable logic controllers
- **Control devices**: Motion control (d1)
- **Actuators**: Actuators, Servomechanisms (d1), Relays (d1), Fluid powered actuators (d1)
- **Electrical connectors**: Electrical signal connectors (d1)
- **Power electronics**: Power electronics, Electrical power control (d1), Electric power conversion (d1), Battery charging (d1)
- **Sewerage**: Sewerage
- **Drainage**: Drainage
- **Asbestos**: Asbestos
- **Radon**: Radon
- **Carbon monoxide**: Carbon monoxide
- **Light sources**: Light sources, Light-emitting diodes (d1)
- **Gas discharge lamps**: Gas discharge lamps
- **Vertical transport devices**: Vertical transport devices, Lifting equipment (d1), Ladders (d1), Escalators (d1)
- **Natural gas safety**: Natural gas safety, Gas explosions (d1)
- **Fuel gas**: Fuel gas, Natural gas (d1), Propane (d1)
- **Water conservation**: Water conservation
- **Hydraulics**: Hydraulics, Pressure vessels (d1), Hydraulic fluids (d1)
- **Energy storage**: Energy storage, Electric battery (d1), Grid energy storage (d1)
- **Mechanical engineering**: Mechanical engineering
- **Electrical engineering**: Electrical engineering, Electrical circuits (d1), Electric power (d1), Electrical parameters (d1), Electrical enclosures (d1), Electrical tests (d1), Electrical equipment (d1), Electrical measurement technology (d1)
- **Construction**: Construction, Building (d1), Masonry (d1), Construction equipment (d1), Construction safety (d1), Stonemasonry (d1), Construction standards (d1), Construction management (d1), Construction surveying (d1)
- **Power engineering**: Power engineering, Electric power infrastructure (d1)
- **Electric power**: Electric power generation (d1)
- **Electricity**: Electricity, Dielectrics (d1), Electrical conductors (d1), Electrical breakdown (d1), Electric arcs (d1), Electric current (d1), Thermoelectricity (d1), Electrical analogies (d1), Electrical resistance and conductance (d1), Electrical instruments (d1), Electricity concepts (d1), Electrical quantities (d1)
- **Air pollution**: Air pollution, Air pollution emissions (d1), Airborne pollutants (d1)
- **Gas technologies**: Gas technologies, Gas turbines (d1), Steam power (d1), Natural gas technology (d1)
- **Photovoltaics**: Photovoltaics, Solar cells (d1)
- **Solar power**: Solar power
- **Windows**: Windows, Window coverings (d1)
- **Measurement**: Measurement, Energy measurement (d1)
- **Metrology**: Metrology
- **Control theory**: Control theory, Classical control theory (d1), Nonlinear control (d1), Control loop theory (d1)

Examples of pruned categories: Heating, ventilation, and air conditioning companies, Fellows of ASHRAE, Hot-air baths, Cryogenics, Cryonics, Computer hardware cooling, Engine cooling systems, Automotive cooling systems, Coolers, Cool warehouses, Cooling ponds, Hand fans, Thermoregulation, Heat-assisted magnetic recording, Ironing, Mine ventilation, Wind tunnels, Nitrogen, Sodium, Nuclear reactor coolants, Liquid dielectrics, District cooling in the United Kingdom, Refrigerator car lines of the United States, Heating oil, Portable stove manufacturers, District heating by country, Halomethanes, Smog, Fog, Temperature, Insulators, Thermochromism, Refractory materials, Fire, Thermal protection, Fictional characters with fire or heat abilities, Thermogenic plants, Severe weather and convection, High-temperature superconductors, Laws of thermodynamics, Philosophy of thermal and statistical physics, Thermodynamicists, Thermodynamics stubs, Engineering thermodynamics, History of thermodynamics, State functions, Thermodynamics literature, Professorships in thermodynamics, Thermodynamics databases, Building thermal engineering, Viscosity, Fluid dynamicists, Buoyancy, Journal of Fluid Mechanics editors, G. I. Taylor Professors of Fluid Mechanics, Navier–Stokes, Architectural elements, Structural system, Building biology, Building information modeling ...

### Articles per seed (an article can count under several seeds)

Building engineering 1,231, Heating, ventilation, and air conditioning 651, Fluid mechanics 489, Electrical engineering 279, Thermodynamics 277, Construction 238, Measuring instruments 230, Gas technologies 220, Acoustics 214, Electricity 206, Water treatment 204, Lighting 177, Heat transfer 166, Water supply 159, Building materials 158, Energy conservation 141, Electrical components 132, Electric power distribution 128, Sensors 127, Pumps 118, Power electronics 111, Electric motors 108, Energy storage 101, Hydraulics 100, Control theory 99, Control engineering 92, Air pollution 92, Electrical safety 91, Photovoltaics 86, Mechanical engineering 83, Windows 79, Fuel gas 79, Electrical generators 73, Air filters 68, Sewerage 66, Electric transformers 62, Power engineering 60, Water conservation 57, Electric power systems components 55, Boilers 49, Maintenance 49, Natural gas safety 48, Measurement 44, Fire suppression 43, Industrial automation 42, Valves 40, Actuators 38, Light sources 37, Indoor air pollution 35, Gas discharge lamps 35, Compressors 34, Energy efficiency 31, Solar power 30, Plumbing 29, Drainage 29, Noise control 27, Electrical wiring 25, Building defects 22, Vertical transport devices 22, Psychrometrics 21, Low-energy building 15, Fire detection and alarm 14, Electric power 13, Electrical connectors 12, Metrology 10, Asbestos 9, Programmable logic controllers 7, Carbon monoxide 6, Humidity and hygrometry 6, Air pollution control systems 5, Demand response 5, Radon 4, Pressure gauges 4, Control devices 3, Building insulation materials 2

Article length: median 5,433 chars, p90 20,961, max 104,298.

### Samples

`{"id": "wiki/57427675", "url": "https://en.wikipedia.org/wiki/Specific_pump_power", "license": "CC-BY-SA-4.0", "revision": 1379978430, "tags": ["Pumps"], "taxonomy": ["T1"], "relevance": 29.1}`

attribution: "Specific pump power", Wikipedia, The Free Encyclopedia, revision 1379978430 (2026-10-13T01:35:04Z), https://en.wikipedia.org/w/index.php?title=Specific_pump_power&oldid=1379978430; text from enwiki dump 20261101; authors: see https://en.wikipedia.org/w/index.php?title=Specific_pump_power&action=history. Licensed CC BY-SA 4.0; modified (wikitext converted to plain text).

```text
# Specific pump power

Specific Pump Power (SPP) is a metric in fluid dynamics that quantifies the energy-efficiency of pump systems. It is a measure of the electric power that is needed to operate a pump (or collection of pumps), relative to the volume flow rate. It is not constant for a given pump, but changes with both flow rate and pump pressure. This term 'SPP' is adapted from the established metric Specific fan power (SFP) for fans (blowers). It is commonly used when measuring the energy efficiency of buildings.

## Definition

The SPP for a specific operating point (combination of flow rate and pressure rise) for a pump system is defined as:

$SPP \equiv {{\sum P_{elec}} \over q_v}$

where:

- ${\sum P_{elec}}$ is the electrical power used by the pump (or sum of all pumps in a system or subsystem) [kW]
- ${q_v}$ is the volumetric flow rate of fluid passing through the pump (or system) [m3/s], Some countries use [l/s]

Just as for SFP (i.e. fan power), SPP is also related to pump pressure (pump head) and the pump system efficiency, as follows:

$SPP ={\Delta p_t \over \eta_{tot}}$

where:

- $\Delta p_t$ is the rise in total pressure across the pump system, pump head [kPa]. This is a property of the fluid circuit in which the pump is placed.
- $\eta_{tot}$ is the overall efficiency of the pump system [-]. This is the combined product of multiple losses, including bearing friction, impeller fluid dynamic losses, leakage losses (backflow), all losses in the motor (friction, magnetic losses, copper losses, stray load), and losses in the speed control electronics (for variable-speed pumps). The pump system efficiency is therefore not fixed, but depends on the operating point (flow and pressure).

This equation is simply an application of Bernoulli's principle in the case where the inlet and outlet have the same diameter and same height. Observe that SPP is not a property of the pump alone, but is also dependent on the pressure drop of the circuit that the pump circulates fluid through. Thus, in order to minimize energy use for pump system, one must reduce the system pressure drop (e.g. use large diameter pipes and low flow rates) in addition to selecting pumps
[...]
```

`{"id": "wiki/663039", "url": "https://en.wikipedia.org/wiki/Two-phase_flow", "license": "CC-BY-SA-4.0", "revision": 1380634021, "tags": ["Fluid dynamics"], "taxonomy": ["T1"], "relevance": 18.0}`

attribution: "Two-phase flow", Wikipedia, The Free Encyclopedia, revision 1380634021 (2026-10-16T23:53:01Z), https://en.wikipedia.org/w/index.php?title=Two-phase_flow&oldid=1380634021; text from enwiki dump 20261101; authors: see https://en.wikipedia.org/w/index.php?title=Two-phase_flow&action=history. Licensed CC BY-SA 4.0; modified (wikitext converted to plain text).

```text
# Two-phase flow

In fluid mechanics, two-phase flow is a flow of gas and liquid — a particular example of multiphase flow. Two-phase flow can occur in various forms, such as flows transitioning from pure liquid to vapor as a result of external heating, separated flows, and dispersed two-phase flows where one phase is present in the form of particles, droplets, or bubbles in a continuous carrier phase (i.e. gas or liquid).

## Categorization

The widely accepted method to categorize two-phase flows is to consider the velocity of each phase as if there is not other phases available. The parameter is a hypothetical concept called Superficial velocity.

## Examples and applications

Historically, probably the most commonly studied cases of two-phase flow are in large-scale power systems. Coal and gas-fired power stations used very large boilers to produce steam for use in turbines. In such cases, pressurised water is passed through heated pipes and it changes to steam as it moves through the pipe. The design of boilers requires a detailed understanding of two-phase flow heat-transfer and pressure drop behaviour, which is significantly different from the single-phase case. Even more critically, nuclear reactors use water to remove heat from the reactor core using two-phase flow. A great deal of study has been performed on the nature of two-phase flow in such cases, so that engineers can design against possible failures in pipework, loss of pressure, and so on (a loss-of-coolant accident (LOCA)).

Another case where two-phase flow can occur is in pump cavitation. Here a pump is operating close to the vapor pressure of the fluid being pumped. If pressure drops further, which can happen locally near the vanes for the pump, for example, then a phase change can occur and gas will be present in the pump. Similar effects can also occur on marine propellers; wherever it occurs, it is a serious problem for designers. When the vapor bubble collapses, it can produce very large pressure spikes, which over time will cause damage on the propeller or turbine.

The above two-phase flow cases are for a single fluid occurring by itself as two different phases, such as steam and water
[...]
```

## Stack Exchange

### Method

- Stream `Posts.xml` (lxml iterparse) in two passes, because answers are *not* ordered after their questions in these dumps. Questions are kept when they carry a relevant tag (per-site `core` set, or a generic tag such as `electrical` / `wiring` / `ac` / `pressure` together with a building tag; physics drops QFT/GR/cosmology/condensed-matter co-tags). Question score must be >= 0 and the question must not be closed. Kept answers: the accepted answer (score >= 0) plus the top answers with score >= 1, at most 3. Questions with no qualifying answer are dropped.
- HTML is converted to text with code blocks, lists, blockquotes and tables kept; images become `[image: alt]` and LaTeX stays as written. Text layout: `# title / Site | Tags / ## Question / ## Accepted answer (score n) / ## Answer (score n)`.
- Attribution lists every post: id, author display name (Users.xml), licence version, date, and the post URL (`https://site/q/ID`, `https://site/a/ID`).

### Counts by site

| Site | Questions (all) | Tag match | Dropped: score<0 / closed / excl. tag / no good answer | Kept Q | Kept A | Chars | Est. tokens |
|---|---|---|---|---|---|---|---|
| diy.stackexchange.com | 92,534 | 38,282 | 1,188 / 1,847 / 0 / 5,940 | 29,307 | 42,515 | 67,150,990 | 16.8 M |
| engineering.stackexchange.com | 17,327 | 8,251 | 414 / 309 / 0 / 2,294 | 5,234 | 7,046 | 12,772,934 | 3.2 M |
| physics.stackexchange.com | 246,918 | 25,175 | 1,027 / 2,701 / 3,328 / 4,843 | 16,604 | 23,964 | 47,209,452 | 11.8 M |
| electronics.stackexchange.com | 213,330 | 25,394 | 1,422 / 1,478 / 0 / 3,100 | 19,394 | 28,224 | 49,863,024 | 12.5 M |
| sustainability.stackexchange.com | 2,224 | 807 | 10 / 19 / 0 / 43 | 735 | 1,186 | 2,594,505 | 0.6 M |

Licence mix (records): CC-BY-SA-4.0 40,119, CC-BY-SA-3.0 27,056, CC-BY-SA-3.0 AND CC-BY-SA-4.0 3,231, CC-BY-SA-2.5 403, CC-BY-SA-2.5 AND CC-BY-SA-3.0 384, CC-BY-SA-2.5 AND CC-BY-SA-3.0 AND CC-BY-SA-4.0 45, CC-BY-SA-2.5 AND CC-BY-SA-4.0 36

Records with an accepted answer: 33,873. Watermark rows removed: 0.

### Top tags per site (kept questions)

- **diy.stackexchange.com**: plumbing 6,057, electrical 5,730, hvac 2,689, wiring 2,371, electrical-panel 2,283, circuit-breaker 1,634, insulation 1,578, water 1,404, gfci 1,166, bathroom 1,087, electrical-grounding 1,022, water-heater 1,016, heating 996, drain 969, leak 969, air-conditioning 963, toilet 957, thermostat 948, furnace 881, pipe 858, subpanel 783, shower 692, attic 654, basement 636, refrigerator 571, receptacle 567, gas 560, vent 549, valve 512, water-pressure 500
- **engineering.stackexchange.com**: mechanical-engineering 1,185, electrical-engineering 987, fluid-mechanics 754, control-engineering 483, thermodynamics 481, heat-transfer 372, motors 366, pressure 292, control-theory 289, measurements 189, pumps 174, airflow 167, materials 157, sensors 156, vibration 145, hydraulics 143, chemical-engineering 131, civil-engineering 124, torque 124, automotive-engineering 120, structural-engineering 120, power 117, pid-control 111, energy 106, design 100, bearings 99, power-electronics 94, gears 92, hvac 90, energy-efficiency 88
- **physics.stackexchange.com**: thermodynamics 9,373, fluid-dynamics 4,312, temperature 2,159, statistical-mechanics 1,865, pressure 1,688, entropy 1,358, fluid-statics 1,082, energy 1,039, homework-and-exercises 976, thermal-radiation 886, ideal-gas 881, water 863, everyday-life 818, flow 803, phase-transition 680, newtonian-mechanics 580, reversibility 436, work 423, bernoulli-equation 420, viscosity 379, classical-mechanics 368, thermal-conductivity 360, gas 353, surface-tension 328, physical-chemistry 327, forces 315, kinetic-theory 308, equilibrium 301, acoustics 297, adiabatic 282
- **electronics.stackexchange.com**: transformer 3,078, relay 2,782, motor 2,759, dc-motor 1,793, power-supply 1,158, grounding 1,049, arduino 1,048, high-voltage 1,001, power 999, ac 939, mains 916, brushless-dc-motor 900, stepper-motor 804, motor-controller 800, voltage 771, three-phase 730, current 729, generator 704, mosfet 618, dc 608, induction-motor 592, solid-state-relay 560, microcontroller 559, pwm 528, pid-controller 489, power-electronics 485, transistors 464, capacitor 463, switches 458, switch-mode-power-supply 435
- **sustainability.stackexchange.com**: solar-power 179, electricity 123, energy-efficiency 121, home 119, heating 108, energy 82, photovoltaics 48, cooling 40, electricity-generation 33, building-materials 33, water-heating 32, water 32, batteries 31, renewables 30, air-conditioning 30, insulation 30, diy 25, decarbonisation 25, energy-use 25, carbon-footprint 22, energy-management 21, solar-thermal 20, natural-gas 19, wind-power 18, recycling 17, environmental-impact 15, cars 15, alternatives 15, light 15, greenhouse-gas-emissions 15

### Samples

`{"id": "stackexchange/diy/196400", "url": "https://diy.stackexchange.com/questions/196400", "license": "CC-BY-SA-4.0", "score": 2, "tags": ["hvac", "thermostat", "thermostat-c-wire"], "taxonomy": ["T1", "T2"]}`

attribution: Question 196400 by InteractiveRob (CC-BY-SA-4.0, 2020-06-29): https://diy.stackexchange.com/q/196400; Answer 196586 by Ed Beal (CC-BY-SA-4.0, 2020-07-01): https://diy.stackexchange.com/a/196586. From the Stack Exchange data dump 2025-12-31 (community mirror archive.org/details/stackexchange_20251231); HTML converted to text.

```text
# Is this wiring dangerous? Smart Thermostat C-wire AC adapter twisted together
Site: diy.stackexchange.com | Tags: hvac, thermostat, thermostat-c-wire

## Question
Is this wiring scenario dangerous? Is it likely produce sparks or damage my HVAC system?

Please read the description and see the image below.

Description

I didn't have a C-wire for my Emerson Sensi smart thermostat so I got an AC adapter. The adapter has two wires. Instructions say to put one of them in the C slot and the other into either RC or RH.

However my system (gas furnace and central AC) requires both the Blue RC and the Red RH wire to function properly. I tried putting the second wire into Y2 and W2 to see if that would work, no luck.

The working combination was to place one wire into the C slot as seen below, and the second one I twisted together with the RH wire. Works well so far.

Let me know if you think this could be a problem, and what else I might try to fix this.

From my reading, it seems like I could probably add a C-wire without this silly AC adapter, but it's an apartment with a cramped furnace closet and I would like to avoid running new cables through the wall.

[image: .]

## Accepted answer (score 1)
Well you are using low voltage infact finger safe voltages unless your adapter was a welder in a previous use I would not be concerned if everything is working, I have used adapters to power thermostats when it was cheaper than pulling new wire when RH & RC and fan were all good with my adapter (or transformer).
```

`{"id": "stackexchange/engineering/63748", "url": "https://engineering.stackexchange.com/questions/63748", "license": "CC-BY-SA-4.0", "score": 0, "tags": ["fluid-mechanics", "thermodynamics", "aerospace-engineering"], "taxonomy": ["T1"]}`

attribution: Question 63748 by Mateusz (CC-BY-SA-4.0, 2025-09-19): https://engineering.stackexchange.com/q/63748; Answer 63750 by W H G (CC-BY-SA-4.0, 2025-09-20): https://engineering.stackexchange.com/a/63750. From the Stack Exchange data dump 2025-12-31 (community mirror archive.org/details/stackexchange_20251231); HTML converted to text.

```text
# Process of building a turbojet
Site: engineering.stackexchange.com | Tags: fluid-mechanics, thermodynamics, aerospace-engineering

## Question
I want to make a turbojet but before the 3D design I have to get the calculations and I am having problems with compressor-turbine matching.

My design for some context:

-

single stage centrifugal compressor

-

axial turbine

-

single shaft

-

annular combustion chamber

-

no bypass

What I have already done:

-

set thrust target

-

got the mass flow by looking at commercial designs of turbojets, which produce said target thrust

-

estimated the efficiency values for componentts such as compressor, combustor, turbine, shaft, nozzle (used conservtive values)

-

set the compressor pressure ratio at 3

-

estimated the turbine intake temperature by using the themal limit of the turbine with a margine

I did some calculations but I just get lost.

How to do compressor turbine matching? What did I miss that I need to estimate before the matching process?

## Accepted answer (score 0)
Few books seem to cover turbine and compressor matching. Try to find Principles of Turbomachinery by D G Shepard (c. 1956), Macmillan Company. As he says there are three conditions:
Compressor rpm = turbine rpm
Gas mass flow into the turbine = air flow from compressor + fuel mass flow
Compressor power = turbine power

Compressor power involves the air flow times enthalpy rise per unit mass. Turbine power is similar using enthalpy decrease (and the gas is combustion gas)

I just downloaded from ntrs.nasa.gov good old SP-36 Aerodynamic Design of Axial Flow Compressors which has a whole chapter on matching. Do not worry about the Axial Flow in the title, compressor maps are different but somewhat the same. It points out that the exhaust nozzle has to be considered also.
```

## Caveats / next steps

- Taxonomy labels (T1-T14) are first-pass keyword guesses from categories or tags. Physics is all T1. Refine them later.
- Wikipedia drift is reduced but not zero. Name-based pruning plus a lexicon filter still lets through some off-topic physics, instrument and chemistry pages (e.g. individual refrigerant compounds). An embedding or classifier pass is recommended before upsampling.
- DIY is residential. Physics and EE are theory or hobby heavy; the tag filters keep the power, motor, thermal and fluid slices.
- SE dump terms: the CC BY-SA licence permits the use, but the official 2024+ download clickwrap forbids LLM training. We used a third-party mirror and did not accept that contract. State this in the paper.
- Rebuild: `python chief/collect/wiki.py all` (needs the five dump files) and `python chief/collect/stackexchange.py`.
