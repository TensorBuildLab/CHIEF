"""CHIEF collector: English Wikipedia subset (tier A-SA, CC BY-SA 4.0).

Route (all from the official Wikimedia dump of one date, see DUMP):
  1. page.sql.gz + linktarget.sql.gz + categorylinks.sql.gz  -> category graph (cached as pickles/npy)
  2. BFS from the seed categories (per-seed depth limit), with name-based relevance pruning;
     every visited category is logged with its decision (included / pruned + reason)
  3. article-level filtering (biographies, companies, lists, disambiguation, stubs) and ranking
  4. text from pages-articles-multistream.xml.bz2 (seek via the multistream index, only the
     needed bz2 streams are decompressed), wikitext cleaned with mwparserfromhell
  5. data/chief/raw/wiki/manifest.jsonl (common.Record) + data/chief/text/wiki.jsonl

Usage:  python wiki.py [graph|select|text|all]   (stages are cached; 'all' runs what is missing)
Downloads (done separately with wget, see REPORT_sa.md):
  https://dumps.wikimedia.org/enwiki/20261101/enwiki-20261101-{page,categorylinks,linktarget}.sql.gz
  https://dumps.wikimedia.org/enwiki/20261101/enwiki-20261101-pages-articles-multistream{.xml.bz2,-index.txt.bz2}
"""
from __future__ import annotations

import bz2
import collections
import json
import os
import pickle
import re
import subprocess
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, Manifest, Record, write_text  # noqa: E402

DUMP = "20261101"
BASE = f"https://dumps.wikimedia.org/enwiki/{DUMP}"
RAW = os.path.join(ROOT, "raw", "wiki")
FILES = os.path.join(RAW, "files")
CACHE = os.path.join(RAW, "cache")
F = lambda name: os.path.join(FILES, f"enwiki-{DUMP}-{name}")  # noqa: E731

# ----------------------------------------------------------------------------------------------
# Seeds: (category title, max depth, strict). strict=True -> every subcategory (depth>=1) must
# match POS (on-topic keyword); otherwise POS is only required from depth 2 on.
SEEDS = [
    ("Heating,_ventilation,_and_air_conditioning", 3, False),
    ("Heating", 2, False),
    ("Ventilation", 2, False),
    ("Refrigeration", 3, False),
    ("Refrigerants", 2, False),
    ("Cooling_technology", 2, False),
    ("Psychrometrics", 3, False),
    ("Heat_transfer", 2, False),
    ("Thermodynamics", 1, True),
    ("Fluid_mechanics", 1, True),
    ("Building_engineering", 2, False),
    ("Building_automation", 2, False),
    ("Energy_conservation", 1, True),
    ("Low-energy_building", 2, False),
    ("Sustainable_building", 1, True),
    ("Energy_efficiency", 1, True),
    ("Building_insulation_materials", 2, False),
    ("Building_materials", 1, False),
    ("Pumps", 2, False),
    ("Fans", 2, False),
    ("Ventilation_fans", 2, False),
    ("Cooling_towers", 2, False),
    ("Boilers", 2, False),
    ("Heat_exchangers", 2, False),
    ("Heat_pumps", 2, False),
    ("Valves", 2, False),
    ("Plumbing", 2, False),
    ("Fire_protection", 2, False),
    ("Electrical_wiring", 2, False),
    ("Electric_motors", 2, False),
    ("Electric_power_distribution", 1, True),
    ("Facility_management", 2, False),
    ("Indoor_air_pollution", 2, False),
    ("Lighting", 1, True),
    ("Sensors", 1, True),
    ("Building_defects", 2, False),
    ("Water_heating", 2, False),
    ("Humidity_and_hygrometry", 2, False),
    # added after checking which category names exist in the 20261101 dump
    ("Noise_control", 2, False),
    ("Acoustics", 1, True),
    ("Control_engineering", 1, True),
    ("Electrical_safety", 2, False),
    ("Electrical_components", 1, True),
    ("Water_supply", 1, True),
    ("Water_treatment", 1, True),
    ("Air_filters", 2, False),
    ("Air_pollution_control_systems", 2, False),
    ("Compressors", 2, False),
    ("Electrical_generators", 1, False),
    ("Electric_transformers", 2, False),
    ("Electric_power_systems_components", 2, False),
    ("Fire_detection_and_alarm", 2, False),
    ("Fire_suppression", 2, False),
    ("Maintenance", 1, True),
    ("Demand_response", 1, False),
    ("Measuring_instruments", 1, True),
    ("Pressure_gauges", 1, False),
    ("Flow_meters", 1, False),
    ("Industrial_automation", 1, True),
    ("Programmable_logic_controllers", 1, False),
    ("Control_devices", 1, False),
    ("Actuators", 1, False),
    ("Temperature_control", 2, False),
    ("Electrical_connectors", 1, False),
    ("Power_electronics", 1, True),
    ("Sewerage", 1, True),
    ("Drainage", 1, False),
    ("Asbestos", 1, False),
    ("Radon", 1, False),
    ("Carbon_monoxide", 1, False),
    ("Light_sources", 1, True),
    ("Gas_discharge_lamps", 1, False),
    ("Vertical_transport_devices", 1, False),
    ("Natural_gas_safety", 1, False),
    ("Fuel_gas", 1, False),
    ("Water_conservation", 1, True),
    ("Rainwater_harvesting", 1, False),
    ("Hydraulics", 1, True),
    ("Energy_storage", 1, True),
    # third pass: broaden the pool (strict = subcategories need an on-topic keyword)
    ("Mechanical_engineering", 1, True),
    ("Electrical_engineering", 1, True),
    ("Construction", 1, True),
    ("Power_engineering", 1, True),
    ("Electric_power", 1, True),
    ("Electricity", 1, True),
    ("Air_pollution", 1, True),
    ("Gas_technologies", 1, True),
    ("Steam_power", 1, True),
    ("Photovoltaics", 1, True),
    ("Solar_power", 1, False),
    ("Windows", 1, False),
    ("Measurement", 1, True),
    ("Metrology", 1, True),
    ("Control_theory", 1, True),
    ("Refrigerators", 1, False),
    ("Heat_pumps", 2, False),
    ("Elevators", 1, False),
    ("Escalators", 1, False),
]

# Category-name pruning (applied to every non-seed category).
NEG = re.compile(
    r"(people|persons|biograph|births|deaths|engineers\b|scientists|physicists|inventors|chemists|"
    r"compan|manufacturer|brands|organi[sz]ations|societies|associations|institutes|"
    r"by country|by city|by continent|by region|by period|by year|by decade|by century|century|"
    r"\bin (the )?(united|united states|europe|asia|africa|china|india|japan|germany|france|"
    r"england|scotland|wales|canada|australia|russia|iran|new zealand|ireland|london|[A-Z])|"
    r"in fiction|films|albums|songs|television|video game|\bgames|toys|stage|theat|"
    r"\bart\b|artists|artworks|museums|exhibitions|history|historic|templates|stubs|\blists?\b|"
    r"wikipedia|redirects|navigat|images|disambig|establishments|awards|journals|magazines|"
    r"\bbooks|publications|events|conferences|universities|schools|education|politic|polic|"
    r"legislation|\blaw\b|laws|treaties|military|weapon|warship|\bships|aircraft|automotive|"
    r"vehicles|locomotive|spacecraft|rocket|religio|mytholog|fashion|cuisine|dishes|beverages|"
    r"musical|music|instruments by|advertising|controvers|disasters|accidents|fires in|"
    r"buildings and structures|skyscrapers|houses in|landmarks|astronom|stars|planet|cosmolog|"
    r"black holes|quantum|particle|nuclear weapons|biolog|medicine|medical|anatomy|physiology|"
    r"pharmac|drugs|genetic|chemical elements|minerals|geology|volcan|ocean|meteorolog|climate change|"
    r"glaciolog|economics|economists|finance|market|trade|philosoph|statistical mechanics theorems|"
    r"theorems|equations of|mathematical|fictional|cars|motorcycles|railway|trains|bicycles|"
    r"computer hardware|computing|software|cpus?\b|semiconductor|transistors|integrated circuits|"
    r"lasers|optics|photograph|cinema|camera|display technology|lamps by|light festivals|"
    r"pyrotechn|explosives|firearms|cooking|kitchen|food|beer|wine|ice cream|"
    r"engines\b|internal combustion|jet engines|steam locomotive|turbochargers|"
    r"magnetohydrodynamics|plasma|astrophys|aerodynamics|aircraft|hydraulic engineering by|"
    r"rivers|lakes|dams\b|canals|bridges|tunnels|roads|ports|harbours|"
    r"sustainable (agriculture|transport|forestry|fishing)|agricultur|forestry|"
    r"heating oil companies|electric power compan|power stations|power plants|nuclear power station|"
    r"energy by|energy in |renewable energy by|energy policy|carbon tax|emissions trading|"
    r"plumbers|plasterers|boilermakers|thermodynamicists|dynamicists|fellows|professorships|editors|"
    r"deities|toilet training|toilet paper|heart|railguns|lighthouses|light art|biosensor|sensory|"
    r"toxicodendron|cookware|steam wagon|maritime|marine boilers|lancashire|express boilers|"
    r"windpumps in|engine|valvetrain|valve timing|nuclear|refrigerator car|cryonic|superconduct|"
    r"superfluid|thermogenic|animal hair|geothermal areas|atmospheric|bicycle|light pollution|"
    r"attacks on|illegal housing|magnetic recording|fire making|fire in culture|smog|\bfog\b|"
    r"thermoregulation|hand fans|ironing|road construction|pipeline transport|wireless energy|"
    r"electrostatic motors|wheel hub|image sensors|earth observation|certified buildings|"
    r"councils|literature|databases|hot-air baths|sweaters|test towers|protective clothing|"
    r"network operators|types of fire|thermochromism|individual lamps|architecture by|"
    r"sustainable building by|by construction material|architectural elements|structural system|"
    r"prestressed|seismic|halomethanes|liquid dielectrics|stairs|stairways|timber framing|"
    r"insects|pests?\b|speed sensors|position sensors|photodetectors|weather|space|satellite|"
    r"vacuum tubes|guitar|audio|loudspeakers|microphones|hearing|ultrasound|sonar|underwater|"
    r"railway|tram|mining|oil|petroleum|well drilling|irrigation|sewage treatment plants|"
    r"water companies|water supply by|water supply and sanitation by|dams|reservoirs|aqueducts|"
    r"canals|fountains|pipelines|wells\b|spring)",
    re.I)
EXCLUDE_CATS = {"Fire", "Fires", "Firefighting", "Smoke", "Coolers", "Fire_making", "Temperature",
                "Insulators", "Refractory_materials", "Thermal_protection", "Cryogenics",
                "Thermodynamics_literature", "Building_information_modeling", "Building_research",
                "Prefabricated_buildings", "Green_Building_Councils", "Light_fixtures_by_type",
                "Plasterers", "Electrical_grid",
                # second review pass of the category log (off-topic for building operations)
                "Acoustic_fingerprinting", "Acoustical_Society_of_America", "Acousticians",
                "Photoacoustics", "Air_traffic_control_systems", "Control_theorists", "Material_flow",
                "Water_privatization", "Water_conflicts", "Water_scarcity", "Water_pollution",
                "Environmental_issues_with_water", "Water_industry", "Water_fluoridation",
                "Wildfire_suppression", "Aerial_firefighting", "United_States_Forest_Service_firefighting",
                "Wildfire_suppression_agencies", "Wildfire_suppression_facilities",
                "Wildfire_suppression_equipment", "Maintenance_of_way_equipment",
                "Motor_vehicle_maintenance", "Bridge_maintenance", "Firearm_maintenance",
                "Right_to_repair", "Interferometers", "Refractometers", "Dosimeters", "Magnetometers",
                "Ionising_radiation_detectors", "Altimeters", "Geometric_measuring_instruments",
                "Electromagnetic_radiation_meters", "Numerical_control", "Asbestos_mines",
                "Mesothelioma", "Radon_compounds", "Isotopes_of_radon", "Carbonyl_complexes",
                "Decarbonylations", "Fireworks", "Flashlights", "Boat_lifts", "Canal_inclined_planes",
                "Cranes_(machines)", "Cableways", "Staircase_locks", "Wind_turbines",
                "Advanced_Stirling_radioisotope_generator", "Electrostatic_generators",
                "Converter_stations", "Submarine_power_cables", "Superchargers",
                "Synthetic_fuel_technologies", "Biogas_technology", "Hydroelectricity",
                "Fuel_containers", "Hydrogen_storage", "Energy_storage_projects",
                "Natural_gas_storage", "Gas_holders", "G._I._Taylor_Professors_of_Fluid_Mechanics",
                "Lighting_designers", "Commissioners_for_sewers", "Acid_gas_control",
                "Mercury_control", "NOx_control", "Signal_cables", "Non-invented_electrical_components",
                "Experimental_electrical_components", "Water_desalination", "Mine_ventilation",
                "Cool_warehouses", "Cooling_ponds", "Accelerometers", "Water_management",
                "Psychoacoustics", "Fuel_cells", "Solar_panel_connectors", "Street_lighting",
                # third review pass
                "Firearm_construction", "Printed_circuit_board_manufacturing", "Coastal_construction",
                "Construction_records", "Rituals_attending_construction", "Electric_power_exchanges",
                "Electric_chairs", "Bioelectricity", "Electric_charge",
                "Persistent_organic_pollutants_under_the_Convention_on_Long-Range_Transboundary_Air_Pollution",
                "Convention_on_Long-Range_Transboundary_Air_Pollution", "Greenhouse_gases",
                "Gas_chromatography", "Airbags", "Steampunk", "Steam_festivals", "Steam_hammers",
                "Car_windows", "Stained_glass_windows", "Seismology_measurement", "Audience_measurement",
                "Questionnaire_construction", "Error_measures", "Measurements_and_definitions_of_poverty",
                "Geometric_measurement", "Filter_theory",
                "Richard_E._Bellman_Control_Heritage_Award_recipients", "Stochastic_control",
                "Individual_elevators", "Inclined_elevators", "Hemp", "Sand", "Pavements",
                "Earth_structures", "Construction_industry", "Underground_construction",
                "Electric_power_transmission", "Renewable_electricity", "Aerosol_measurement",
                "Units_of_measurement", "Electrical_communication_interfaces", "Optimal_control"}
POS = re.compile(
    r"(hvac|heat|heating|cool|refrig|ventil|air|duct|boiler|furnace|chiller|pump|fan|blower|valve|"
    r"pipe|piping|plumb|water|drain|sewer|toilet|tap|faucet|thermo|psychrom|humid|moisture|"
    r"condens|evapor|insulat|building|construct|wall|roof|window|door|floor|masonry|concrete|"
    r"timber|wood|brick|glass|cement|plaster|gypsum|sealant|adhesive|paint|coating|"
    r"energy|efficien|conservation|passive|solar|geotherm|wiring|wire|cable|electric|motor|"
    r"generator|transformer|switch|circuit|fuse|relay|lighting|lamp|light|luminair|daylight|"
    r"sensor|detector|meter|measur|thermostat|control|automation|fire|smoke|sprinkler|alarm|"
    r"safety|acoustic|noise|sound|indoor|pollut|mold|mould|radon|asbestos|filter|facilit|"
    r"maintenance|steam|gas|fluid|flow|pressure|temperature|compressor|exchanger|tower|"
    r"refrigerant|chlorofluoro|hydrofluoro|hydrochlorofluoro|combustion|fuel|burner|chimney|"
    r"flue|stove|fireplace|radiator|underfloor|district|cogeneration|power distribution|grid|"
    r"electrical|voltage|current|battery|storage)",
    re.I)

# Article-level exclusions (by the article's own categories / title).
ART_NEG_CAT = re.compile(
    r"(births$|deaths$|^living people$|people from|alumni|^fellows of|engineers$|inventors$|"
    r"physicists$|chemists$|scientists$|businesspeople|companies|manufacturers|brands|"
    r"disambiguation|set index|buildings and structures in|skyscrapers|^houses in|"
    r"populated places|villages|ships|aircraft|automobiles|films|albums|songs|novels|"
    r"video games|organizations based|establishments in|trade associations|standards organizations|"
    r"museums|power stations in|nuclear power stations)",
    re.I)
ART_NEG_TITLE = re.compile(r"^(List_of|Lists_of|Index_of|Outline_of|Timeline_of|Comparison_of)", re.I)
MIN_LEN_BYTES = 2000      # page_len (wikitext bytes); drops most stubs
MIN_CLEAN_CHARS = 1000
MAX_ARTICLES = 10000

# ----------------------------------------------------------------------------------------------
# SQL dump parsing (one tuple per line in current dumps; tolerant of several per line).
FIELD = re.compile(r"'(?:[^'\\]|\\.)*'|NULL|[-+0-9.eE]+")
TUPLE = re.compile(r"\((.*?)\)(?=,\(|;|,?$)")


def _unq(s):
    if s.startswith("'"):
        return s[1:-1].replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")
    return s


def sql_columns(path):
    cols = []
    with subprocess.Popen(["zcat", path], stdout=subprocess.PIPE) as p:
        for raw in p.stdout:
            line = raw.decode("utf-8", "replace")
            m = re.match(r"\s+`(\w+)` ", line)
            if m:
                cols.append(m.group(1))
            if line.startswith(")") or line.startswith("INSERT"):
                break
        p.kill()
    return cols


def sql_rows(path, want, prefilter=None):
    """Yield tuples of the wanted columns. prefilter(line)->bool skips lines cheaply."""
    cols = sql_columns(path)
    idx = [cols.index(w) for w in want]
    p = subprocess.Popen(["zcat", path], stdout=subprocess.PIPE, bufsize=1 << 24)
    for raw in p.stdout:
        if not raw.startswith(b"("):
            if raw.startswith(b"INSERT") and b"VALUES (" in raw:
                raw = raw.split(b"VALUES ", 1)[1]
            else:
                continue
        line = raw.decode("utf-8", "replace").rstrip()
        if prefilter and not prefilter(line):
            continue
        for tm in TUPLE.finditer(line):
            f = FIELD.findall(tm.group(1))
            if len(f) != len(cols):
                continue
            yield tuple(_unq(f[i]) for i in idx)
    p.wait()


def parse_page():
    cat_id2title, art = {}, {}
    for pid, ns, title, redir, latest, plen in sql_rows(
            F("page.sql.gz"), ["page_id", "page_namespace", "page_title", "page_is_redirect",
                               "page_latest", "page_len"],
            prefilter=lambda l: l.split(",", 2)[1] in ("0", "14")):
        if ns == "14":
            cat_id2title[int(pid)] = title
        elif redir == "0":
            art[int(pid)] = (title, int(latest), int(plen))
    return cat_id2title, art


def build_graph():
    os.makedirs(CACHE, exist_ok=True)
    t0 = time.time()
    # page: ns0 non-redirect articles and ns14 categories
    pcache = os.path.join(CACHE, "page.pkl")
    if os.path.exists(pcache):
        with open(pcache, "rb") as f:
            cat_id2title, art = pickle.load(f)
    else:
        cat_id2title, art = parse_page()
        with open(pcache, "wb") as f:
            pickle.dump((cat_id2title, art), f, protocol=5)
    if len(sys.argv) > 2 and sys.argv[2] == "page-only":
        return
    print(f"page: {len(art):,} articles, {len(cat_id2title):,} categories ({time.time()-t0:.0f}s)")
    # linktarget: lt_id -> category title
    lt = {}
    for lid, ns, title in sql_rows(F("linktarget.sql.gz"), ["lt_id", "lt_namespace", "lt_title"],
                                   prefilter=lambda l: l.split(",", 2)[1] == "14"):
        if ns == "14":
            lt[int(lid)] = title
    print(f"linktarget: {len(lt):,} category targets ({time.time()-t0:.0f}s)")
    # categorylinks
    sub_from, sub_to, pg_from, pg_to = [], [], [], []
    import array
    sub_from, sub_to = array.array("i"), array.array("i")
    pg_from, pg_to = array.array("i"), array.array("i")
    # fast path (bytes regex; sort keys are binary): (cl_from, ..., 'type', collation, target)
    cl_re = re.compile(rb"\((\d+),.*?,'(page|subcat|file)',\d+,(\d+)\)(?=,\(|;|,?$)")
    p = subprocess.Popen(["zcat", F("categorylinks.sql.gz")], stdout=subprocess.PIPE, bufsize=1 << 24)
    for raw in p.stdout:
        if raw[:1] != b"(" and not raw.startswith(b"INSERT"):
            continue
        for m in cl_re.finditer(raw.rstrip()):
            ty = m.group(2)
            if ty == b"page":
                pg_from.append(int(m.group(1))); pg_to.append(int(m.group(3)))
            elif ty == b"subcat":
                sub_from.append(int(m.group(1))); sub_to.append(int(m.group(3)))
    p.wait()
    print(f"categorylinks: {len(pg_from):,} page links, {len(sub_from):,} subcat links "
          f"({time.time()-t0:.0f}s)")
    np.save(os.path.join(CACHE, "pg_from.npy"), np.frombuffer(pg_from, dtype=np.int32))
    np.save(os.path.join(CACHE, "pg_to.npy"), np.frombuffer(pg_to, dtype=np.int32))
    np.save(os.path.join(CACHE, "sub_from.npy"), np.frombuffer(sub_from, dtype=np.int32))
    np.save(os.path.join(CACHE, "sub_to.npy"), np.frombuffer(sub_to, dtype=np.int32))
    with open(os.path.join(CACHE, "maps.pkl"), "wb") as f:
        pickle.dump(dict(cat_id2title=cat_id2title, art=art, lt=lt), f, protocol=5)


def load_graph():
    with open(os.path.join(CACHE, "maps.pkl"), "rb") as f:
        m = pickle.load(f)
    for k in ("pg_from", "pg_to", "sub_from", "sub_to"):
        m[k] = np.load(os.path.join(CACHE, f"{k}.npy"))
    return m


# ----------------------------------------------------------------------------------------------
def select():
    g = load_graph()
    lt, cat_id2title, art = g["lt"], g["cat_id2title"], g["art"]
    title2lt = {t: i for i, t in lt.items()}
    # children: parent lt_id -> child category titles
    children = collections.defaultdict(list)
    for cf, ct in zip(g["sub_from"].tolist(), g["sub_to"].tolist()):
        t = cat_id2title.get(cf)
        if t is not None:
            children[ct].append(t)
    # members: lt_id -> article ids (only articles)
    order = np.argsort(g["pg_to"], kind="stable")
    pg_to_s, pg_from_s = g["pg_to"][order], g["pg_from"][order]

    def members(ltid):
        a, b = np.searchsorted(pg_to_s, [ltid, ltid + 1])
        return pg_from_s[a:b]

    log, included = [], {}   # included: title -> (seed, depth)
    for seed, maxd, strict in SEEDS:
        if seed not in title2lt:
            log.append(dict(category=seed, seed=seed, depth=0, decision="missing"))
            continue
        frontier = [seed]
        if seed not in included:
            included[seed] = (seed, 0)
            log.append(dict(category=seed, seed=seed, depth=0, decision="seed"))
        for d in range(1, maxd + 1):
            nxt = []
            for parent in frontier:
                for ch in children.get(title2lt.get(parent, -1), []):
                    if ch in included:
                        continue
                    nm = ch.replace("_", " ")
                    if ch in EXCLUDE_CATS or NEG.search(nm):
                        dec = "pruned:neg"
                    elif (strict or d >= 2) and not POS.search(nm):
                        dec = "pruned:no-pos"
                    else:
                        dec = "included"
                    if dec == "included":
                        included[ch] = (seed, d)
                        nxt.append(ch)
                    log.append(dict(category=ch, parent=parent, seed=seed, depth=d, decision=dec))
            frontier = nxt
    # dedupe log rows for pruned categories (keep first)
    seen, log2 = set(), []
    for r in log:
        k = (r["category"], r["decision"])
        if k not in seen:
            seen.add(k); log2.append(r)
    with open(os.path.join(RAW, "categories.jsonl"), "w") as f:
        for r in log2:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    n_inc = sum(1 for r in log2 if r["decision"] in ("seed", "included"))
    print(f"categories included: {n_inc:,}; pruned: {sum(1 for r in log2 if r['decision'].startswith('pruned')):,}")

    # candidate articles
    cand = collections.defaultdict(set)   # page_id -> set(category)
    for c in included:
        for pid in members(title2lt[c]).tolist():
            if pid in art:
                cand[pid].add(c)
    print(f"candidate articles: {len(cand):,}")
    # all categories of each candidate (for biography/company exclusion)
    cids = np.fromiter(cand.keys(), dtype=np.int32)
    mask = np.isin(g["pg_from"], cids)
    allcats = collections.defaultdict(list)
    for pf, pt in zip(g["pg_from"][mask].tolist(), g["pg_to"][mask].tolist()):
        t = lt.get(pt)
        if t:
            allcats[pf].append(t)
    rows, drops = [], collections.Counter()
    for pid, cats in cand.items():
        title, latest, plen = art[pid]
        ac = allcats.get(pid, [])
        if ART_NEG_TITLE.search(title):
            drops["title"] += 1; continue
        bad = [c for c in ac if ART_NEG_CAT.search(c.replace("_", " "))]
        if bad:
            drops["article-category"] += 1; continue
        if plen < MIN_LEN_BYTES:
            drops["short"] += 1; continue
        depth = min(included[c][1] for c in cats)
        seeds = sorted({included[c][0] for c in cats})
        # score: more selected categories, shallower depth, longer page => higher
        score = len(cats) * 2 + len(seeds) * 2 + (3 - depth) * 2 + min(plen, 60000) / 20000
        rows.append(dict(page_id=pid, title=title, rev=latest, page_len=plen, depth=depth,
                         seeds=seeds, cats=sorted(cats), all_cats=ac, score=round(score, 2)))
    print("dropped:", dict(drops), "kept:", len(rows))
    rows.sort(key=lambda r: -r["score"])
    # keep a margin over MAX_ARTICLES since some will fail the clean-length filter
    rows = rows[: int(MAX_ARTICLES * 1.15)]
    with open(os.path.join(RAW, "selected.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"selected: {len(rows):,}")


# ----------------------------------------------------------------------------------------------
# Wikitext cleaning
import mwparserfromhell as mwp  # noqa: E402

DROP_SECTIONS = re.compile(
    r"^(see also|references|external links|further reading|notes|bibliography|sources|citations|"
    r"footnotes|gallery|notes and references|references and notes|literature|works cited|"
    r"external sources|explanatory notes|general references|cited sources)$", re.I)
INLINE_KEEP_FIRST = {"nowrap", "math", "mvar", "var", "sub", "sup", "chem", "chem2", "ce",
                     "smallcaps", "small", "big", "nobr", "abbr", "lang", "transl", "em", "strong",
                     "text", "visible anchor", "vanchor", "ill", "interlanguage link", "wikt",
                     "proper name", "nobold", "noitalic", "linktext", "tooltip", "angle bracket",
                     "frac", "sfrac", "subsup", "su", "overline", "underline", "mono", "code",
                     "keypress", "pi", "e"}
LANG_SECOND = {"lang", "transl"}


def _tpl_text(t):
    name = str(t.name).strip().lower().replace("_", " ")
    params = [str(p.value).strip() for p in t.params if not p.showkey]
    if name in ("convert", "cvt"):
        if len(params) >= 2:
            if len(params) >= 3 and params[1] in ("to", "-", "and", "x", "by", "or", "+/-"):
                return f"{params[0]} {params[1]} {params[2]} {params[3] if len(params) > 3 else ''}".strip()
            return f"{params[0]} {params[1]}"
        return ""
    if name == "val":
        u = ""
        for p in t.params:
            if str(p.name).strip() in ("u", "ul"):
                u = " " + str(p.value).strip()
        return (params[0] if params else "") + u
    if name in ("frac", "sfrac"):
        return "/".join(params)
    if name in LANG_SECOND and len(params) >= 2:
        return params[1]
    if name in ("ill", "interlanguage link") and params:
        return params[0]
    if name in INLINE_KEEP_FIRST and params:
        return params[0]
    if name in ("pi",):
        return "π"
    if name.startswith("math") and params:
        return params[0]
    if name in ("as of",) and params:
        return "As of " + " ".join(params[:3])
    return None


def _table_text(tag):
    lines = []
    for row in tag.contents.nodes:
        if not (isinstance(row, mwp.nodes.Tag) and str(row.tag).lower() == "tr"):
            continue
        cells = []
        for c in row.contents.nodes:
            if isinstance(c, mwp.nodes.Tag) and str(c.tag).lower() in ("td", "th"):
                cells.append(re.sub(r"\s+", " ", clean_code(c.contents)).strip())
        if any(cells):
            lines.append(" | ".join(cells))
    return "\n".join(lines)


def clean_code(code):
    out = []
    for n in code.nodes:
        if isinstance(n, mwp.nodes.Text):
            out.append(str(n))
        elif isinstance(n, mwp.nodes.Template):
            t = _tpl_text(n)
            if t:
                out.append(clean_code(mwp.parse(t)))
        elif isinstance(n, mwp.nodes.Wikilink):
            title = str(n.title).strip()
            if re.match(r"^:?(file|image|category|media|[a-z]{2,3}(-[a-z]+)?):", title, re.I):
                continue
            out.append(clean_code(n.text) if n.text else title.split("#")[0] if "#" not in title[:1] else title[1:])
        elif isinstance(n, mwp.nodes.ExternalLink):
            if n.title:
                out.append(clean_code(n.title))
        elif isinstance(n, mwp.nodes.Tag):
            tg = str(n.tag).lower()
            if tg in ("ref", "references", "gallery", "imagemap", "timeline", "score", "graph",
                      "templatedata", "noinclude", "mapframe", "maplink", "syntaxhighlight"):
                continue
            if tg == "math" or tg == "chem" or tg == "ce":
                out.append(" $" + str(n.contents).strip() + "$ " if tg == "math" else str(n.contents))
            elif tg == "table":
                out.append("\n" + _table_text(n) + "\n")
            elif tg in ("br",):
                out.append("\n")
            elif tg == "li":
                out.append("\n- ")
            elif tg == "dt" or tg == "dd":
                out.append("\n")
            elif n.contents is not None:
                out.append(clean_code(n.contents))
        elif isinstance(n, mwp.nodes.Heading):
            out.append("\n\n\x00" + "#" * n.level + " " + clean_code(n.title).strip() + "\n")
        elif isinstance(n, mwp.nodes.HTMLEntity):
            out.append(n.normalize())
        # Comment, Argument: dropped
    return "".join(out)


def clean_wikitext(title, wt):
    code = mwp.parse(wt)
    # drop unwanted sections (level-2 heading and everything until the next level-2 heading)
    sections = code.get_sections(levels=[2])
    for s in sections:
        h = s.filter_headings()[0]
        if DROP_SECTIONS.match(clean_code(h.title).strip()):
            try:
                code.remove(s)
            except ValueError:
                pass
    txt = clean_code(code)
    txt = re.sub(r"'''''|'''|''", "", txt)
    txt = re.sub(r"<[^>\n]{1,200}>", "", txt)            # stray html
    txt = re.sub(r"__[A-Z]+__", "", txt)
    txt = re.sub(r"\(\s*[,;]?\s*\)", "", txt)             # empty parens left by removed templates
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r" +([,.;:])", r"\1", txt)
    lines = [l.strip() for l in txt.split("\n")]
    out = []
    for l in lines:
        if l in ("-", "*", "#", ":", ";", "|"):
            continue
        l = re.sub(r"^[*#:;]+\s*", "- ", l) if re.match(r"^[*#:;]+", l) else l
        out.append(l)
    txt = "\n".join(out).replace("\x00", "")
    txt = re.sub(r",\s*;", ";", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt).strip()
    for _ in range(2):   # tighten blank lines between consecutive list items
        txt = re.sub(r"((?:^|\n)- [^\n]*)\n\n(?=- )", r"\1\n", txt)
    # drop headings with empty bodies
    txt = re.sub(r"(^|\n)#+ [^\n]*\n+(?=#+ |\Z)", r"\1", txt)
    txt = re.sub(r"(^|\n)#+ [^\n]*\n+(?=#+ |\Z)", r"\1", txt)
    return f"# {title.replace('_', ' ')}\n\n{txt}".strip()


# ----------------------------------------------------------------------------------------------
def _read_streams(job):
    path, segs = job
    res = []
    from lxml import etree
    with open(path, "rb") as f:
        for start, end, want in segs:
            f.seek(start)
            data = bz2.decompress(f.read(end - start) if end else f.read())
            root = etree.fromstring(b"<r>" + data + b"</r>", etree.XMLParser(huge_tree=True, recover=True))
            for p in root.iter("page"):
                pid = int(p.findtext("id"))
                if pid not in want:
                    continue
                rev = p.find("revision")
                wt = rev.findtext("text") or ""
                title = p.findtext("title")
                try:
                    text = clean_wikitext(title, wt)
                except Exception as e:  # noqa: BLE001
                    text = ""
                res.append(dict(page_id=pid, title=title, rev=int(rev.findtext("id")),
                                timestamp=rev.findtext("timestamp"), text=text, wt_len=len(wt)))
    return res


LEX = re.compile(
    r"\b(hvac|heat\w*|cool\w*|ventilat\w*|air|refrigera\w*|boiler\w*|chiller\w*|furnace\w*|pump\w*|"
    r"fans?|ducts?|ductwork|pipe\w*|piping|plumb\w*|valves?|thermostat\w*|insulat\w*|walls?|roofs?|"
    r"windows?|rooms?|build\w*|house\w*|homes?|energy|efficien\w*|electric\w*|motors?|wir\w+|"
    r"circuit\w*|lighting|lamps?|luminaire\w*|sensors?|control\w*|fire|smoke|safety|maintenance|"
    r"temperature\w*|humidity|moisture|condens\w*|evaporat\w*|water|steam|gas|fuel|pressure|flow|"
    r"fluid\w*|thermal|thermodynamic\w*|compressor\w*|exchanger\w*|drain\w*|sewer\w*|concrete|"
    r"masonry|brick\w*|timber|voltage|current|power|transformer\w*|meter\w*|filter\w*|pollut\w*|"
    r"noise|sound|acoustic\w*|occupant\w*|comfort|facility|facilities|equipment|install\w*)\b", re.I)
REL_MIN = 3.5    # domain-lexicon hits per 1,000 characters (calibrated by inspecting dropped titles)


def relevance(text):
    return 1000.0 * len(LEX.findall(text)) / max(len(text), 1)


def text_stage(nproc=48):
    sel = [json.loads(l) for l in open(os.path.join(RAW, "selected.jsonl"))]
    want = {r["page_id"] for r in sel}
    # multistream index: offset:page_id:title
    starts, need = [], {}
    with bz2.open(F("pages-articles-multistream-index.txt.bz2"), "rt", encoding="utf-8") as f:
        last = None
        for line in f:
            off, pid, _ = line.split(":", 2)
            off = int(off)
            if off != last:
                starts.append(off); last = off
            if int(pid) in want:
                need.setdefault(off, set()).add(int(pid))
    nxt = {s: e for s, e in zip(starts, starts[1:] + [0])}
    segs = sorted((s, nxt[s], ids) for s, ids in need.items())
    print(f"{len(segs):,} bz2 streams to decode for {len(want):,} pages")
    path = F("pages-articles-multistream.xml.bz2")
    avail = os.path.getsize(path)
    if os.environ.get("WIKI_PARTIAL"):   # test on a partially downloaded dump
        segs = [x for x in segs if x[1] and x[1] < avail]
        print(f"partial test: {len(segs):,} streams available")
    jobs = [(path, segs[i:i + 20]) for i in range(0, len(segs), 20)]
    got = {}
    with Pool(nproc) as pool:
        for k, res in enumerate(pool.imap_unordered(_read_streams, jobs)):
            for r in res:
                got[r["page_id"]] = r
            if k % 50 == 0:
                print(f"  {k}/{len(jobs)} jobs, {len(got):,} pages", flush=True)
    meta = {r["page_id"]: r for r in sel}
    man = Manifest("wiki")
    out = []
    drops, lowrel = collections.Counter(), []
    for r in sel:   # keep score order
        g = got.get(r["page_id"])
        if not g or len(g["text"]) < MIN_CLEAN_CHARS:
            drops["short_clean"] += 1
            continue
        rel = relevance(g["text"])
        if rel < REL_MIN:
            drops["low_relevance"] += 1
            lowrel.append((round(rel, 1), g["title"]))
            continue
        if len(out) >= MAX_ARTICLES:
            break
        title = g["title"]
        slug = title.replace(" ", "_")
        url = f"https://en.wikipedia.org/wiki/{slug}"
        perm = f"https://en.wikipedia.org/w/index.php?title={slug}&oldid={g['rev']}"
        rid = f"wiki/{r['page_id']}"
        attribution = (f"\"{title}\", Wikipedia, The Free Encyclopedia, revision {g['rev']} "
                       f"({g['timestamp']}), {perm}; text from enwiki dump {DUMP}; "
                       f"authors: see https://en.wikipedia.org/w/index.php?title={slug}&action=history. "
                       f"Licensed CC BY-SA 4.0; modified (wikitext converted to plain text).")
        tax = taxonomy_guess(title, r["cats"], g["text"])
        man.add(Record(id=rid, group="wiki", title=title, url=perm, publisher="Wikipedia contributors",
                       license="CC-BY-SA-4.0", tier="A-SA",
                       license_evidence="Wikipedia text is available under CC BY-SA 4.0 "
                       "(https://en.wikipedia.org/wiki/Wikipedia:Copyrights); dump "
                       f"{BASE}/enwiki-{DUMP}-pages-articles-multistream.xml.bz2",
                       path=os.path.relpath(F("pages-articles-multistream.xml.bz2"), ROOT),
                       bytes=g["wt_len"], fmt="wikitext", date=g["timestamp"],
                       topics=r["seeds"], taxonomy=tax,
                       notes=f"page_id={r['page_id']}; rev={g['rev']}; depth={r['depth']}; "
                             f"cats={';'.join(r['cats'][:8])}"))
        out.append(dict(id=rid, title=title, url=url, license="CC-BY-SA-4.0", tier="A-SA",
                        attribution=attribution, text=g["text"], n_chars=len(g["text"]),
                        taxonomy=tax, tags=[c.replace("_", " ") for c in r["cats"]],
                        score=r["score"], relevance=round(rel, 1), revision=g["rev"], timestamp=g["timestamp"],
                        dump=DUMP, seeds=r["seeds"]))
    print("text-stage drops:", dict(drops))
    with open(os.path.join(RAW, "dropped_low_relevance.tsv"), "w") as f:
        for rel, t in sorted(lowrel):
            f.write(f"{rel}\t{t}\n")
    write_text("wiki", out)
    n = sum(o["n_chars"] for o in out)
    print(f"wrote {len(out):,} articles, {n:,} chars (~{n/4/1e6:.1f}M tokens)")




TAX_RULES = [
    ("T2", r"automation|control|thermostat|sensor|bacnet|plc|actuator|setpoint"),
    ("T5", r"fault|failure|defect|troubleshoot|leak|corrosion|scale|fouling"),
    ("T4", r"maintenance|facility|inspection|cleaning|lubric"),
    ("T6", r"indoor air|air quality|comfort|humidity|ventilation|noise|acoustic|lighting|daylight|radon|mold|mould"),
    ("T7", r"energy (conservation|efficiency|audit|management)|efficien|metering|demand response|tariff"),
    ("T8", r"safety|fire|smoke|sprinkler|hazard|asbestos|legionell|carbon monoxide|electrical code|lockout"),
    ("T13", r"sustainab|low-energy|passive house|zero-energy|green building|solar|geotherm|emission|refrigerant"),
]


def taxonomy_guess(title, cats, text):
    blob = (title + " " + " ".join(cats)).replace("_", " ").lower()
    t = ["T1"]
    for k, pat in TAX_RULES:
        if re.search(pat, blob):
            t.append(k)
    return t


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "all"
    if stage in ("graph", "all") and (stage == "graph" or not os.path.exists(os.path.join(CACHE, "maps.pkl"))):
        build_graph()
    if stage in ("select", "all"):
        select()
    if stage in ("text", "all"):
        text_stage()
