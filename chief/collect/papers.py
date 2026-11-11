"""CHIEF collector: open-access research literature ("papers").

Pipeline (each stage is resumable; run `python papers.py <stage>`):
    harvest   OpenAlex works API -> raw/papers/openalex/<job>.jsonl.gz (licence-filtered candidates)
    score     merge + dedupe + relevance score -> raw/papers/candidates.parquet (+ .jsonl.gz), all metadata
    fetch     full text for the top-N candidates (structured routes first) -> raw/papers/files/, manifest.jsonl
    extract   clean text -> text/papers.jsonl
    stats     summary numbers for REPORT_papers.md

OpenAlex: no API key and no e-mail are sent (generic research User-Agent only). Unauthenticated use shares a small
daily budget per IP, so harvest prefers cheap filter-only (topic) queries and stops cleanly when the budget runs
out; re-running continues from the saved cursor.
"""
from __future__ import annotations

import argparse
import gzip
import html
import io
import json
import math
import os
import re
import sys
import tarfile
import time
import urllib.parse
import urllib.robotparser
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, UA, Fetcher, Manifest, Record, sha256_file  # noqa: E402

GROUP = "papers"
RAW = os.path.join(ROOT, "raw", GROUP)
OA_DIR = os.path.join(RAW, "openalex")
CAND = os.path.join(RAW, "candidates")
TEXT = os.path.join(ROOT, "text", f"{GROUP}.jsonl")
LOG = os.path.join(RAW, "log")
OA = "https://api.openalex.org/works"
LIC_FILTER = "best_oa_location.license:cc-by|cc-by-sa|public-domain|cc0"
BASE_FILTER = f"{LIC_FILTER},language:en,type:article|review|preprint"
SELECT = ("id,doi,title,publication_year,publication_date,type,language,primary_location,best_oa_location,"
          "open_access,authorships,cited_by_count,fwci,primary_topic,topics,keywords,abstract_inverted_index,"
          "ids,biblio,locations")

# ---------------------------------------------------------------------------------------------------------------
# 1. Harvest jobs
# Core topics (OpenAlex topic ids; harvested completely with a filter-only query, i.e. no text search).
CORE_TOPICS = {
    "T10121": "Building Energy and Comfort Optimization",
    "T13263": "Building energy efficiency and sustainability",
    "T11002": "Indoor Air Quality and Microbial Exposure",
    "T10876": "Fault Detection and Control Systems",
    "T11529": "Refrigeration and Air Conditioning Technologies",
    "T10990": "Infection Control and Ventilation",
    "T12256": "Facilities and Workplace Management",
    "T11954": "Energy Efficiency and Management",
    "T11225": "Geothermal Energy Systems and Applications",
    "T12105": "Hygrothermal properties of building materials",
}
_NOT_CORE = ",".join(f"primary_topic.id:!{t}" for t in CORE_TOPICS)

# Gap-filling title/abstract searches outside the core topics (OpenAlex boolean syntax). Pages are relevance-ranked,
# so a page cap keeps the best matches.
SEARCHES = {
    "s_datacenter": '("data center" OR "data centre" OR "data centers" OR "data centres") AND (cooling OR "thermal management" OR PUE OR "power usage effectiveness" OR chiller OR "air management" OR "free cooling" OR "liquid cooling")',
    "s_demand_response": '(building OR buildings OR HVAC) AND ("demand response" OR "demand flexibility" OR "energy flexibility" OR "grid-interactive" OR "load shifting" OR "peak shaving" OR "load flexibility")',
    "s_bas": '"building automation" OR "building management system" OR "building energy management" OR BACnet OR "Brick schema" OR "Project Haystack" OR ("semantic metadata" AND building) OR "building control system"',
    "s_equipment": '(chiller OR "cooling tower" OR boiler OR "air handling unit" OR "air-handling unit" OR "variable air volume" OR "rooftop unit" OR "fan coil" OR "terminal unit") AND (building OR HVAC OR plant OR control OR operation OR fault)',
    "s_maintenance": '("predictive maintenance" OR "facility management" OR "facilities management" OR "maintenance management" OR CMMS OR "condition monitoring" OR "work order") AND (building OR buildings OR HVAC OR facility)',
    "s_mv_audit": '("measurement and verification" OR "energy audit" OR "energy benchmarking" OR IPMVP OR "baseline model" OR "energy savings estimation" OR "energy performance gap") AND (building OR buildings)',
    "s_commissioning": '(commissioning OR "retro-commissioning" OR "continuous commissioning" OR "recommissioning" OR "ongoing commissioning") AND (building OR buildings OR HVAC)',
    "s_mpc_rl": '("model predictive control" OR "reinforcement learning" OR "optimal control" OR "supervisory control") AND (HVAC OR "building" OR "buildings" OR chiller OR "heat pump")',
    "s_heat_pump": '"heat pump" AND (building OR buildings OR residential OR operation OR control OR defrost OR performance OR retrofit)',
    "s_tes_district": '("thermal energy storage" OR "ice storage" OR "chilled water storage" OR "district heating" OR "district cooling") AND (building OR buildings)',
    "s_digital_twin": '("digital twin" OR "building information modeling" OR BIM OR IoT OR "smart building") AND (operation OR maintenance OR "facility management" OR HVAC OR "energy management")',
    "s_refrigeration": '(refrigerant OR "refrigeration system" OR "vapor compression" OR "vapour compression" OR supermarket) AND (leak OR fault OR operation OR control OR charge OR efficiency)',
    "s_ventilation_iaq": '(ventilation OR "indoor air quality" OR "indoor environmental quality" OR CO2 OR "air change rate" OR filtration) AND (building OR buildings OR school OR office OR hospital)',
    "s_comfort": '"thermal comfort" OR "occupant comfort" OR "occupant behavior" OR "occupant behaviour" OR "occupancy detection"',
    "s_fdd": '("fault detection" OR "fault diagnosis" OR "anomaly detection" OR FDD) AND (HVAC OR building OR buildings OR chiller OR "air handling" OR "heat pump" OR "energy consumption")',
    "s_load_forecast": '("load forecasting" OR "energy consumption prediction" OR "energy prediction" OR "electricity consumption") AND (building OR buildings)',
    "s_lighting_envelope": '("lighting control" OR daylighting OR "building envelope" OR "air tightness" OR airtightness OR infiltration OR "thermal bridge") AND (building OR buildings) AND (energy OR retrofit OR performance)',
    "s_water_plumbing": '("domestic hot water" OR Legionella OR "water heater" OR "water distribution" OR plumbing OR pump) AND (building OR buildings)',
    "s_electrical_safety": '("fire safety" OR "emergency power" OR "power quality" OR "electrical safety" OR "backup generator" OR resilience OR "power outage") AND (building OR buildings OR hospital OR "data center")',
    "s_decarb": '("net zero" OR "net-zero" OR decarbonization OR decarbonisation OR electrification OR "embodied carbon" OR "deep retrofit" OR "energy retrofit") AND (building OR buildings)',
}
SEARCH_MAX_PAGES = 4  # 4 x 200 = 800 best-matching works per search (fits the keyless daily budget)


def harvest_jobs():
    jobs = []
    # basic paging is limited to 10,000 results per query (cursor paging needs an API key), so split by year
    years = {"y-2017": "publication_year:<2018", "y2018-2020": "publication_year:2018-2020",
             "y2021-2022": "publication_year:2021-2022", "y2023-2024": "publication_year:2023-2024",
             "y2025-": "publication_year:>2024"}
    for t, name in CORE_TOPICS.items():
        for yk, yf in years.items():
            jobs.append(dict(name=f"topic_{t}_{yk}", filter=f"{BASE_FILTER},primary_topic.id:{t},{yf}", search=None,
                             max_pages=50, desc=f"primary topic {t} {name} {yf}"))
    for k, q in SEARCHES.items():
        jobs.append(dict(name=k, filter=f"{BASE_FILTER},{_NOT_CORE},title_and_abstract.search:{q}", search=q,
                         max_pages=SEARCH_MAX_PAGES, desc=q))
    return jobs


class BudgetExhausted(Exception):
    pass


def oa_get(f: Fetcher, params):
    url = OA + "?" + urllib.parse.urlencode(params)
    r = f.get(url, tries=3)
    if r.status_code == 429 or (r.status_code == 403 and "budget" in r.text.lower()):
        raise BudgetExhausted(r.text[:300])
    r.raise_for_status()
    rem = r.headers.get("x-ratelimit-remaining-usd")
    return r.json(), (float(rem) if rem else None)


def harvest(only=None, min_budget=0.0012):
    os.makedirs(OA_DIR, exist_ok=True)
    f = Fetcher(delay=0.25)
    for job in harvest_jobs():
        if only and not any(job["name"].startswith(o) for o in only):
            continue
        st_path = os.path.join(OA_DIR, job["name"] + ".state.json")
        st = json.load(open(st_path)) if os.path.exists(st_path) else dict(pages=0, n=0, done=False)
        if st["done"]:
            continue
        cost = 0.001 if job["search"] else 0.0001
        out = gzip.open(os.path.join(OA_DIR, job["name"] + ".jsonl.gz"), "at")
        try:
            while st["pages"] < job["max_pages"]:
                params = dict(filter=job["filter"], per_page=200, page=st["pages"] + 1, select=SELECT)
                if os.environ.get("OPENALEX_API_KEY"):
                    params["api_key"] = os.environ["OPENALEX_API_KEY"]
                d, rem = oa_get(f, params)
                for w in d["results"]:
                    out.write(json.dumps(w, ensure_ascii=False) + "\n")
                st["pages"] += 1
                st["n"] += len(d["results"])
                st["count"] = d["meta"]["count"]
                json.dump(st, open(st_path, "w"))
                log(f"harvest {job['name']} page {st['pages']} n={st['n']}/{st['count']} budget_left={rem}")
                if rem is not None and rem < min_budget + cost:
                    raise BudgetExhausted(f"remaining {rem}")
                if not d["results"] or st["pages"] * 200 >= min(d["meta"]["count"], 10_000):
                    break
            st["done"] = True
            json.dump(st, open(st_path, "w"))
        except BudgetExhausted as e:
            log(f"OpenAlex daily budget exhausted ({e}); re-run `harvest` after the reset to continue")
            out.close()
            return False
        out.close()
    return True


def log(msg):
    os.makedirs(LOG, exist_ok=True)
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    with open(os.path.join(LOG, "papers.log"), "a") as fh:
        fh.write(line + "\n")




# ---------------------------------------------------------------------------------------------------------------
# 2. Relevance scoring (local, reproducible; all inputs kept in the candidate table)
# (taxonomy area, weight, regex) applied to title (x3) + keywords (x1.5) + abstract (x1); weight = operational value
TERMS = [
    # T1 building systems / plant equipment
    ("T1", 2.0, r"chillers?|chilled[- ]water|cooling towers?|boilers?|condensing boiler|air[- ]handling units?|\bAHUs?\b|variable air volume|\bVAV\b|fan[- ]coils?|rooftop units?|\bRTUs?\b|heat pumps?|\bVRF\b|variable refrigerant flow|economi[sz]ers?|heat recovery|energy recovery ventilat|\bERV\b|radiant (cooling|heating|floor|ceiling|panel)|chilled beams?|terminal units?|hydronic|pumps? (system|control|speed)|variable[- ]speed (drive|pump|fan)|\bVFDs?\b|steam (system|trap)|district (heating|cooling)|thermal energy storage|ice storage|domestic hot water|water heaters?|HVAC|air[- ]conditioning|refrigeration (system|plant)|split (system|air conditioner)|dehumidifi|humidifi|ductwork|air distribution|supply air|return air|outdoor air|ventilation system|plant room|central plant"),
    ("T1", 2.0, r"data cent(er|re)s?|server rooms?|power usage effectiveness|\bPUE\b|computer room air|\bCRAC\b|\bCRAH\b|hot aisle|cold aisle|liquid cooling|free cooling"),
    # T2 controls & BAS
    ("T2", 2.5, r"building automation|building management systems?|\bBMS\b|\bBAS\b|building energy management systems?|\bBEMS\b|direct digital control|\bDDC\b|BACnet|Modbus|KNX|LonWorks|control sequences?|sequences? of operation|supervisory control|setpoints?|set[- ]points?|reset (strategy|schedule)|PID control|PI control|model predictive control|\bMPC\b|reinforcement learning|optimal control|control strateg|control algorithm|occupancy[- ]based control|demand[- ]controlled ventilation|\bDCV\b|smart thermostats?|thermostat|night setback|pre-?cooling|optimal start|scheduling of HVAC|building control"),
    # T3 daily operations
    ("T3", 2.5, r"building operations?|operation(al)? (data|strateg|performance|practice|phase)|operators?\b|operating (schedule|hours|mode)|in[- ]operation|occupied (period|hours)|trend data|trend logs?|monitoring data|operational optimi[sz]ation|part[- ]load|load profile|start[- ]?up|shut[- ]?down|alarms?|complaints?"),
    # T4 maintenance
    ("T4", 2.5, r"maintenance|predictive maintenance|preventive maintenance|facilit(y|ies) management|\bCMMS\b|work orders?|asset management|condition monitoring|condition[- ]based|degradation|fouling|filter (replacement|loading|clogging)|remaining useful life|reliability|failure (mode|rate)|service life|repair"),
    # T5 troubleshooting & FDD
    ("T5", 3.0, r"fault detection|fault diagnos|\bFDD\b|\bAFDD\b|faults?\b|anomal(y|ies) detection|anomalous|diagnos(is|tic)|sensor (fault|drift|error|bias|failure)|refrigerant (leak|charge)|undercharg|overcharg|stuck damper|valve leak|malfunction|troubleshoot|root cause|performance degradation"),
    # T6 IEQ & comfort
    ("T6", 1.5, r"thermal comfort|\bPMV\b|predicted mean vote|adaptive comfort|indoor air quality|\bIAQ\b|indoor environmental quality|\bIEQ\b|ventilation rates?|air change|\bCO2 concentration|carbon dioxide concentration|\bPM2\.5\b|particulate matter|volatile organic|\bVOCs?\b|formaldehyde|radon|mou?ld|dampness|relative humidity|airborne (transmission|infection)|infection risk|filtration|\bMERV\b|\bHEPA\b|air cleaners?|air purifiers?|ultraviolet germicidal|\bUVGI\b|daylight|glare|acoustic|noise|occupant (comfort|satisfaction)|sick building"),
    # T7 energy management, M&V, grid-interactive
    ("T7", 2.0, r"energy (management|audit|benchmark|performance|savings?|efficiency measure|conservation measure|use intensity|signature|monitoring)|\bEUI\b|measurement and verification|\bM&V\b|IPMVP|baseline (model|energy)|energy baseline|savings (estimation|verification)|utility (bill|data|rate)|metering|sub-?meter|smart meters?|energy consumption|electricity (consumption|demand)|peak (demand|load)|load forecast|energy prediction|performance gap|demand response|demand[- ]side management|demand flexibility|energy flexibility|load shifting|peak shaving|grid[- ]interactive|\bGEB\b|time[- ]of[- ]use|real[- ]time pricing|virtual power plant|aggregat"),
    # T8 safety & compliance
    ("T8", 1.5, r"fire (safety|protection|alarm|damper)|smoke (control|exhaust|management)|sprinkler|legionell|carbon monoxide|refrigerant (regulation|phase[- ]?down|safety)|flammable refrigerant|A2L|electrical safety|arc flash|lockout|building codes?|code compliance|regulation|occupational (safety|health)|hazard"),
    # T9 emergency & resilience
    ("T9", 1.5, r"resilien(ce|t)|power outages?|blackouts?|heat ?waves?|extreme (heat|weather|cold)|passive survivability|backup (power|generator)|emergency (power|operation|ventilation|response)|uninterruptible power|\bUPS\b|flood|business continuity|pandemic"),
    # T10 commissioning
    ("T10", 3.5, r"commissioning|re-?commissioning|retro-?commissioning|continuous commissioning|ongoing commissioning|monitoring[- ]based commissioning|functional (performance )?test|\bCx\b|\bRCx\b|\bMBCx\b|handover|verification of (control|sequence)|tuning|re-?tuning"),
    # T11 planning, budgeting & capital renewal
    ("T11", 1.5, r"life[- ]cycle cost|\bLCC\b|payback|net present value|\bNPV\b|cost[- ]effective|cost[- ]benefit|investment|capital (cost|plan)|renewal|replacement (decision|planning)|energy service compan|\bESCOs?\b|energy performance contract|procurement|budget|retrofit (decision|planning|measure|option|strateg)"),
    # T12 people, communication & tenant relations
    ("T12", 1.5, r"occupant behaviou?r|occupant (feedback|engagement|interaction|survey)|occupancy (detection|estimation|pattern)|questionnaire|survey of|facility managers?|building managers?|tenants?|training|workforce|skills?|user acceptance|human factors|post[- ]occupancy evaluation|\bPOE\b"),
    # T13 sustainability & decarbonisation
    ("T13", 1.0, r"decarboni[sz]ation|net[- ]zero|nearly zero|\bnZEB\b|carbon emissions?|\bGHG\b|greenhouse gas|electrification|renewable|photovoltaic|\bPV\b|embodied carbon|\bLEED\b|BREEAM|green building|energy retrofit|deep retrofit|renovation"),
    # T14 data & digital tools
    ("T14", 1.5, r"digital twins?|\bBIM\b|building information model|internet of things|\bIoT\b|machine learning|deep learning|neural network|data[- ]driven|metadata|Brick schema|\bBrick\b|Haystack|ontolog|semantic model|sensor networks?|big data|cloud|dashboards?|building data|time[- ]series|large language model|\bLLM\b|knowledge graph|surrogate model|grey[- ]box|gray[- ]box|white[- ]box|EnergyPlus|Modelica|TRNSYS|co-?simulation|calibrat"),
]
TERMS_RX = [(t, w, re.compile(rx, re.I)) for t, w, rx in TERMS]
CONTEXT_RX = re.compile(r"building|HVAC|office|residential|commercial|dwelling|house|home|school|hospital|campus|"
                        r"data cent|facilit|indoor|room|apartment|retail|supermarket|hotel|university|classroom|"
                        r"air[- ]condition|chiller|heat pump|ventilat|thermal comfort|occupant", re.I)
NEG_RX = re.compile(r"urban heat island|urban canopy|street canyon|land surface temperature|seismic|earthquake|"
                    r"concrete (strength|mix)|compressive strength|mortar|asphalt|pavement|soil|crop|livestock|poultry|"
                    r"dairy|broiler|pig|cattle|greenhouse (crop|cultivation|tomato)|electric vehicles?|battery (cell|electrode|chemistry)|"
                    r"vehicle cabin|in-cabin|passenger compartment|automotive|electric bus|nuclear reactor|hydrogen production|wind turbine blade|ship|aircraft|vessel|tunnel|mine ventilation|"
                    r"vaccin|clinical trial|patients with|mortality rate|cancer|tumou?r|surgery|cultural heritage|archaeolog|"
                    r"tourism|bearing fault|gearbox|rolling bearing|power transformer|transmission line|photocatalys|"
                    r"nanofluid|cosmic|particle accelerator|beam dynamics", re.I)
# venue policy: good journals get a small bonus; conference series need strong relevance; low-value publishers excluded
GOOD_VENUES = re.compile(r"^(energy and buildings|building and environment|applied energy|journal of building engineering|"
                         r"energies|buildings|energy|energy reports|energy and ai|indoor air|building simulation|"
                         r"science and technology for the built environment|sustainable cities and society|"
                         r"renewable and sustainable energy reviews|energy conversion and management|applied thermal engineering|"
                         r"international journal of refrigeration|journal of building performance simulation|"
                         r"frontiers in built environment|frontiers in energy research|scientific data|energy informatics|"
                         r"advances in applied energy|developments in the built environment|building services engineering research and technology|"
                         r"energy efficiency|ashrae transactions|indoor environments|journal of physics: conference series|"
                         r"international journal of environmental research and public health|atmosphere|sensors|"
                         r"applied sciences|sustainability|smart cities|automation in construction|advanced engineering informatics|"
                         r"energy strategy reviews|e-prime|applied energy combustion science|energy and climate change|"
                         r"international journal of ventilation|architectural engineering and design management|"
                         r"buildings and cities|journal of cleaner production|energy policy|nature energy|nature communications|"
                         r"joule|patterns|data in brief|plos one|scientific reports|ieee access|"
                         r"international journal of thermofluids|thermal science and engineering progress|"
                         r"case studies in thermal engineering|heliyon|cleaner energy systems|smart energy)$", re.I)
CONF_SERIES = re.compile(r"e3s web of conferences|iop conference series|journal of physics: conference series|matec web|"
                         r"aip conference proceedings|engineering proceedings|proceedings$|web of conferences|"
                         r"advances in .*research|lecture notes", re.I)
BAD_PUBLISHERS = re.compile(r"trans tech|scientific research publishing|horizon research publishing|science publishing group|"
                            r"canadian center of science and education|iiste|ijsr|international journal of engineering research and|"
                            r"solarlits|world scientific and engineering academy|universitas kebangsaan|petra christian|"
                            r"kyiv national university of construction|sciencedomain|academic journals|"
                            r"european organization for nuclear research|figshare|zenodo|research square|preprints\.org|"
                            r"ssrn|authorea|qeios|engrxiv|techrxiv|world journal of advanced|gsc online|international journal of science and research archive|"
                            r"journal of scientific and engineering research|ijraset|irjet|ijert|ijirset", re.I)
SA_HOST_ONLY = re.compile(r"doaj", re.I)
LIC_TIER = {"cc-by": "A", "cc0": "A", "public-domain": "A", "cc-by-sa": "A-SA"}
LIC_SPDX = {"cc-by": "CC-BY-4.0", "cc0": "CC0-1.0", "public-domain": "PD", "cc-by-sa": "CC-BY-SA-4.0"}
SELECT_TOP = 16000  # ~14% of selected papers have no allowed full-text route (mostly Elsevier), so ~13k texts


def abstract_text(inv):
    if not inv:
        return ""
    pos = []
    for w, ps in inv.items():
        for p in ps:
            pos.append((p, w))
    return " ".join(w for _, w in sorted(pos))


def norm_title(t):
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())[:120]


def choose_license(w):
    """Licence for the copy we will use: the publisher location if it carries an open licence, else best_oa_location.
    (DOAJ entries sometimes label MDPI/others cc-by-sa while the publisher states cc-by.)"""
    best = w.get("best_oa_location") or {}
    pl = w.get("primary_location") or {}
    pub_lic = pl.get("license")
    if pub_lic in LIC_TIER:
        return pub_lic, "primary_location", pl
    lic = best.get("license")
    return lic, "best_oa_location", best


def score_work(w):
    title = w.get("title") or ""
    abst = abstract_text(w.get("abstract_inverted_index"))
    kw = "; ".join(k.get("display_name", "") for k in (w.get("keywords") or []))
    hits = defaultdict(float)
    matched = Counter()
    for t, wt, rx in TERMS_RX:
        nt = len(rx.findall(title))
        nk = len(rx.findall(kw))
        na = len(rx.findall(abst))
        if nt or nk or na:
            v = wt * (3 * min(nt, 2) + 1.5 * min(nk, 2) + min(na, 6) ** 0.7)
            hits[t] += v
            for m in rx.finditer(title + " " + abst):
                matched[m.group(0).lower()] += 1
    text = title + " " + abst
    ctx = bool(CONTEXT_RX.search(text))
    neg = len(NEG_RX.findall(text))
    s = sum(hits.values())
    # diversity bonus: operational papers touch several areas
    s += 1.0 * sum(1 for v in hits.values() if v >= 3)
    if not ctx:
        s *= 0.3
    s -= 4.0 * min(neg, 3)
    pt = (w.get("primary_topic") or {}).get("id", "").split("/")[-1]
    s += {"T10121": 3, "T10876": 1, "T11529": 2, "T12256": 2, "T13263": 2, "T11002": 1.5, "T10990": 1,
          "T11954": 1.5, "T11225": 1, "T12105": 0.5}.get(pt, 0)
    if not abst:
        s *= 0.5
    # impact: field-weighted citation impact (falls back to citations/age)
    fwci = w.get("fwci")
    yrs = max(1, 2026 - (w.get("publication_year") or 2026) + 1)
    imp = fwci if fwci is not None else (w.get("cited_by_count") or 0) / yrs / 3
    s += 1.5 * min(math.log1p(max(imp, 0)), 2.0)
    if w.get("type") == "review":
        s += 1.0
    return s, dict(hits), ctx, neg, abst, kw, matched


def venue_of(w):
    pl = w.get("primary_location") or {}
    src = pl.get("source") or {}
    best = (w.get("best_oa_location") or {}).get("source") or {}
    return (src.get("display_name") or best.get("display_name") or ""), (
        src.get("host_organization_name") or best.get("host_organization_name") or ""), src.get("type") or ""


def row_of(w):
    s, hits, ctx, neg, abst, kw, matched = score_work(w)
    venue, publisher, vtype = venue_of(w)
    lic, lic_src, loc = choose_license(w)
    best = w.get("best_oa_location") or {}
    ids = w.get("ids") or {}
    arxiv = ""
    for L in w.get("locations") or []:
        m = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5}|[a-z\-]+/[0-9]{7})", (L.get("landing_page_url") or "") + " " + (L.get("pdf_url") or ""))
        if m:
            arxiv = m.group(1)
    flags = []
    if BAD_PUBLISHERS.search(publisher) or BAD_PUBLISHERS.search(venue):
        flags.append("low_value_publisher")
    conf = bool(CONF_SERIES.search(venue))
    if conf:
        flags.append("conference_series")
    if (loc.get("version") or "") != "publishedVersion":
        flags.append("non_published_version")
    good = bool(GOOD_VENUES.match(venue.strip()))
    final = s * (1.1 if good else 1.0)
    tax = sorted([t for t, v in hits.items() if v >= 3.0], key=lambda t: -hits[t])[:4]
    r = dict(
        openalex_id=w["id"].split("/")[-1], doi=(w.get("doi") or "").replace("https://doi.org/", "").lower(),
        title=w.get("title") or "", year=w.get("publication_year"), date=w.get("publication_date") or "",
        type=w.get("type"), venue=venue, publisher=publisher, venue_type=vtype, good_venue=good,
        license=lic, license_source=lic_src, best_oa_license=best.get("license"),
        best_oa_version=best.get("version"), best_oa_host=((best.get("source") or {}).get("display_name") or ""),
        landing_url=loc.get("landing_page_url") or best.get("landing_page_url") or "",
        pdf_url=loc.get("pdf_url") or best.get("pdf_url") or "",
        locations=json.dumps([dict(l=L.get("landing_page_url"), p=L.get("pdf_url"), lic=L.get("license"),
                                   v=L.get("version"), h=(L.get("source") or {}).get("display_name"))
                              for L in (w.get("locations") or [])], ensure_ascii=False),
        pmid=(ids.get("pmid") or "").split("/")[-1], pmcid=(ids.get("pmcid") or "").split("/")[-1], arxiv=arxiv,
        authors=json.dumps([a.get("author", {}).get("display_name") for a in (w.get("authorships") or [])][:10], ensure_ascii=False),
        n_authors=len(w.get("authorships") or []),
        cited_by=w.get("cited_by_count") or 0, fwci=w.get("fwci"),
        primary_topic=(w.get("primary_topic") or {}).get("display_name", ""),
        primary_topic_id=(w.get("primary_topic") or {}).get("id", "").split("/")[-1],
        keywords=kw, abstract=abst, has_abstract=bool(abst), context=ctx, neg_hits=neg,
        area_hits=json.dumps({k: round(v, 2) for k, v in hits.items()}), taxonomy=",".join(tax),
        top_terms=", ".join(k for k, _ in matched.most_common(8)), jobs=",".join(w["jobs"]),
        flags=",".join(flags), score_raw=round(s, 3), score=round(final, 3),
    )
    return r


def score():
    import pandas as pd
    seen = {}
    for fn in sorted(os.listdir(OA_DIR)):
        if not fn.endswith(".jsonl.gz"):
            continue
        job = fn[:-9]
        try:
            for line in gzip.open(os.path.join(OA_DIR, fn), "rt"):
                w = json.loads(line)
                if w["id"] in seen:
                    seen[w["id"]]["jobs"].append(job)
                    continue
                w["jobs"] = [job]
                seen[w["id"]] = w
        except EOFError:
            pass
    log(f"score: {len(seen)} unique OpenAlex works")
    from multiprocessing import Pool
    with Pool(32) as pool:
        rows = pool.map(row_of, list(seen.values()), chunksize=200)
    df = pd.DataFrame(rows)
    # dedupe: same DOI or same normalised title -> keep published version / higher score
    df["_pub"] = (df.best_oa_version == "publishedVersion").astype(int)
    df["_nt"] = df.title.map(norm_title)
    df = df.sort_values(["_pub", "score"], ascending=False)
    dup = (df.doi.ne("") & df.duplicated("doi")) | (df._nt.str.len().gt(20) & df.duplicated("_nt"))
    df["duplicate"] = dup
    df = df.drop(columns=["_pub", "_nt"])
    elig = (~df.duplicate) & df.license.isin(list(LIC_TIER)) & ~df["flags"].str.contains("low_value_publisher") \
        & df.has_abstract & (df.score > 0) & df.context
    # conference series only when strongly relevant (score in the top quartile of eligible works)
    q = df.loc[elig, "score"].quantile(0.75) if elig.any() else 0
    elig &= ~(df["flags"].str.contains("conference_series") & (df.score < q))
    df["eligible"] = elig
    df = df.sort_values("score", ascending=False)
    df["rank"] = 0
    df.loc[elig, "rank"] = range(1, int(elig.sum()) + 1)
    df["selected"] = elig & (df["rank"] <= SELECT_TOP)
    df["tier"] = df.license.map(LIC_TIER).fillna("")
    os.makedirs(CAND, exist_ok=True)
    df.to_parquet(os.path.join(CAND, "candidates.parquet"), index=False)
    df.to_json(os.path.join(CAND, "candidates.jsonl.gz"), orient="records", lines=True, force_ascii=False,
               compression="gzip")
    log(f"score: {len(df)} rows, {int(df.duplicate.sum())} duplicates, {int(elig.sum())} eligible, "
        f"{int(df.selected.sum())} selected (min score {df.loc[df.selected, 'score'].min():.2f})")
    return df


# ---------------------------------------------------------------------------------------------------------------
# 3. Full-text fetch (structured routes first). Polite: >=1 s per host (arXiv 3 s), robots.txt honoured,
#    no logins/paywalls; hosts that refuse our User-Agent (HTTP 401/403) are not retried with another identity.
import threading  # noqa: E402
from concurrent.futures import ThreadPoolExecutor, as_completed  # noqa: E402

HOST_DELAY = {"arxiv.org": 3.0, "export.arxiv.org": 3.0, "www.ebi.ac.uk": 0.5}
MDPI_SLUG = {"en": "energies", "su": "sustainability", "app": "applsci", "s": "sensors", "atmos": "atmosphere",
             "pr": "processes", "math": "mathematics", "ma": "materials", "e": "entropy", "a": "algorithms",
             "act": "actuators", "sym": "symmetry", "polym": "polymers", "ani": "animals", "w": "water",
             "cli": "climate", "info": "information", "f": "forests", "min": "minerals", "rs": "remotesensing",
             "mi": "micromachines", "met": "metals", "bios": "biosensors", "catal": "catalysts", "d": "diversity",
             "fi": "futureinternet", "cryst": "crystals", "nano": "nanomaterials", "fib": "fibers",
             "challe": "challenges", "ijerph": "ijerph", "jof": "jof", "toxics": "toxics", "asi": "asi",
             "mca": "mca", "jsan": "jsan", "bdcc": "BDCC", "make": "make", "jmse": "jmse", "ijgi": "ijgi",
             "wevj": "wevj", "jcs": "jcs", "ijtpp": "ijtpp", "jlpea": "jlpea"}
OPEN_LIC_RX = re.compile(r"creativecommons\.org/(licenses|publicdomain)/([a-z\-]+)/?([0-9.]*)|"
                         r"Creative Commons (Attribution(?:[- ]Non[- ]?Commercial)?(?:[- ]No[- ]?Derivatives?)?"
                         r"(?:[- ]Share[- ]?Alike)?)(?: License)?\s*\(?(CC[ -]BY[A-Z\- ]*)?|\bCC[ -]BY(?:[ -](?:NC|ND|SA))*\b|"
                         r"\bCC0\b|public domain", re.I)


def classify_license_text(snippets):
    """Map licence statements found in a document to an SPDX-like id; returns (id or '', evidence)."""
    found = []
    for m in OPEN_LIC_RX.finditer(snippets):
        found.append(m.group(0))
    if not found:
        return "", ""
    joined = " | ".join(dict.fromkeys(f.strip() for f in found))[:300]
    low = joined.lower()
    if re.search(r"by-nc|non[- ]?commercial|cc[ -]by[ -]nc", low):
        return "NC", joined
    if re.search(r"by-nd|no[- ]?deriv|cc[ -]by[ -]nd", low):
        return "ND", joined
    if re.search(r"by-sa|share[- ]?alike|cc[ -]by[ -]sa", low):
        return "CC-BY-SA", joined
    if re.search(r"publicdomain/zero|\bcc0\b", low):
        return "CC0", joined
    if re.search(r"licenses/by/|attribution|cc[ -]by", low):
        return "CC-BY", joined
    if "public domain" in low:
        return "PD", joined
    return "", joined


class Robots:
    """robots.txt per RFC 9309: the group for our product token (else '*'); longest matching rule wins, Allow wins ties."""

    def __init__(self, text=None, allow_all=False, disallow_all=False):
        self.allow_all, self.disallow_all, self.rules = allow_all, disallow_all, []
        if text is not None:
            self._parse(text)

    def _parse(self, text):
        groups, cur, last_was_ua = {}, None, False
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            k, v = [x.strip() for x in line.split(":", 1)]
            k = k.lower()
            if k == "user-agent":
                if not last_was_ua:
                    cur = []
                groups.setdefault(v.lower(), cur)
                last_was_ua = True
            elif k in ("allow", "disallow") and cur is not None:
                last_was_ua = False
                if v:
                    cur.append((k == "allow", v))
            else:
                last_was_ua = False
        token = UA.split("/")[0].lower()
        self.rules = groups.get(token, groups.get("*", []))

    @staticmethod
    def _match(pat, path):
        rx = re.escape(pat).replace(r"\*", ".*")
        if rx.endswith(r"\$"):
            rx = rx[:-2] + "$"
        return re.match(rx, path) is not None

    def can_fetch(self, _ua, url):
        if self.allow_all:
            return True
        if self.disallow_all:
            return False
        sp = urllib.parse.urlsplit(url)
        path = (sp.path or "/") + (("?" + sp.query) if sp.query else "")
        best = (-1, True)
        for allow, pat in self.rules:
            if self._match(pat, path):
                ln = len(pat)
                if ln > best[0] or (ln == best[0] and allow):
                    best = (ln, allow)
        return best[1]


class Polite:
    """Thread-safe per-host throttle + robots.txt cache; one requests.Session per thread (via Fetcher)."""

    def __init__(self, delay=1.0):
        self.delay = delay
        self.lock = threading.Lock()
        self.next = {}
        self.robots = {}
        self.robots_lock = defaultdict(threading.Lock)
        self.blocked = Counter()   # host -> number of 401/403 responses
        self.local = threading.local()

    def fetcher(self):
        if not hasattr(self.local, "f"):
            self.local.f = Fetcher(delay=0, timeout=90)
        return self.local.f

    def allowed(self, url):
        host = url.split("/")[2]
        with self.robots_lock[host]:
            if host not in self.robots:
                try:
                    self._wait(host)
                    r = self.fetcher().s.get(f"{url.split('/')[0]}//{host}/robots.txt", timeout=30)
                    if r.status_code in (401, 403):
                        rp = Robots(disallow_all=True)
                    elif r.status_code >= 400:
                        rp = Robots(allow_all=True)
                    else:
                        rp = Robots(r.text)
                except Exception:
                    rp = Robots(disallow_all=True)
                self.robots[host] = rp
        return self.robots[host].can_fetch(UA, url)

    def _wait(self, host):
        d = HOST_DELAY.get(host, self.delay)
        with self.lock:
            now = time.time()
            t = max(now, self.next.get(host, 0))
            self.next[host] = t + d
        if t > now:
            time.sleep(t - now)

    def get(self, url, **kw):
        host = url.split("/")[2]
        if self.blocked[host] >= 20:
            return None, "host_blocks_ua"
        if not self.allowed(url):
            return None, "robots_disallow"
        self._wait(host)
        try:
            r = self.fetcher().s.get(url, timeout=90, allow_redirects=True, **kw)
        except Exception as e:
            return None, f"error:{type(e).__name__}"
        if r.status_code in (401, 403):
            self.blocked[r.url.split("/")[2]] += 1     # count the host that refused (after redirects)
            return None, f"http_{r.status_code}"
        if r.status_code == 429:
            time.sleep(30)
            return None, "http_429"
        if r.status_code != 200:
            return None, f"http_{r.status_code}"
        # a redirect may land on a different host: check robots there too
        if r.url.split("/")[2] != host and not self.allowed(r.url):
            return None, "robots_disallow_redirect"
        return r, "ok"


def mdpi_xml_url(doi, volume):
    m = re.match(r"10\.3390/([a-z\-]+)(\d+)$", doi)
    if not m or not volume or not str(volume).isdigit():
        return None
    code, digits = m.group(1), m.group(2)
    vol = str(int(volume))
    if not digits.startswith(vol) or len(digits) < len(vol) + 3:
        return None
    art = int(digits[len(vol) + 2:])
    slug = MDPI_SLUG.get(code, code)
    stem = f"{slug}-{int(vol):02d}-{art:05d}"
    return f"https://pub.mdpi-res.com/{slug}/{stem}/article_deploy/{stem}.xml"


def routes_for(c):
    """Ordered candidate (route, url, fmt) list for one candidate row."""
    out = []
    doi = c["doi"]
    if c.get("arxiv") and (c["best_oa_host"] or "").lower().startswith("arxiv"):
        out.append(("arxiv_html", f"https://arxiv.org/html/{c['arxiv']}", "html"))
        out.append(("arxiv_pdf", f"https://arxiv.org/pdf/{c['arxiv']}", "pdf"))
    if doi.startswith("10.3390/"):
        u = mdpi_xml_url(doi, c.get("volume"))
        if u:
            out.append(("mdpi_xml", u, "xml"))
    if c.get("pmcid"):
        pmc = c["pmcid"] if c["pmcid"].upper().startswith("PMC") else "PMC" + c["pmcid"]
        out.append(("europepmc_xml", f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmc}/fullTextXML", "xml"))
    elif doi and not doi.startswith("10.3390/"):
        out.append(("europepmc_lookup", doi, "xml"))
    if doi.startswith("10.1016/") and os.environ.get("ELSEVIER_API_KEY"):
        out.append(("elsevier_api", f"https://api.elsevier.com/content/article/doi/{doi}?httpAccept=text/xml", "xml"))
    if doi.startswith("10.1038/"):
        out.append(("springer_html", f"https://www.nature.com/articles/{doi.split('/', 1)[1]}", "html"))
    elif re.match(r"10\.(1186|1007)/", doi):
        out.append(("springer_html", f"https://link.springer.com/article/{doi}", "html"))
    seen = set()
    pdfs = []
    if c.get("pdf_url"):
        pdfs.append(c["pdf_url"])
    for L in json.loads(c.get("locations") or "[]"):
        # other copies: an open licence of their own, or (when the version of record is openly licensed by the
        # publisher) a repository copy of that published version
        if L.get("p") and (L.get("lic") in LIC_TIER or (c["license_source"] == "primary_location"
                                                         and L.get("v") == "publishedVersion")):
            pdfs.append(L["p"])
    for p in pdfs:
        if p not in seen and "mdpi.com" not in p and "sciencedirect.com" not in p:
            seen.add(p)
            out.append(("oa_pdf", p, "pdf"))
    if c.get("landing_url") and not re.search(r"sciencedirect|mdpi\.com|10\.3390/|10\.1016/", c["landing_url"]):
        out.append(("landing_meta_pdf", c["landing_url"], "pdf"))
    return out


def europepmc_lookup(pol, doi):
    q = urllib.parse.quote(f'DOI:"{doi}" AND OPEN_ACCESS:Y AND HAS_FT:Y')
    r, st = pol.get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={q}&format=json&resultType=lite")
    if not r:
        return None
    for it in r.json().get("resultList", {}).get("result", []):
        if it.get("pmcid"):
            return it["pmcid"]
    return None


def landing_pdf(pol, url):
    r, st = pol.get(url)
    if not r:
        return None, None, st
    t = r.text
    m = re.search(r'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)', t, re.I) or \
        re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']citation_pdf_url', t, re.I)
    lic, ev = classify_license_text(" ".join(re.findall(r'creativecommons\.org/[^"\'\s<]+', t)[:5]) +
                                    " " + " ".join(re.findall(r'[^<>]{0,80}Creative Commons[^<>]{0,120}', t)[:3]))
    if not m:
        return None, (lic, ev), "no_citation_pdf_url"
    return urllib.parse.urljoin(r.url, html.unescape(m.group(1))), (lic, ev), "ok"


def save(content, rid, ext):
    rel = os.path.join("raw", GROUP, "files", f"{rid}.{ext}")
    dest = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest + ".part", "wb") as fh:
        fh.write(content)
    os.replace(dest + ".part", dest)
    return rel, dest


def sniff_license(fmt, content):
    try:
        if fmt == "pdf":
            import pymupdf
            doc = pymupdf.open(stream=content, filetype="pdf")
            pages = [doc[i].get_text() for i in sorted({0, 1, len(doc) - 1}) if 0 <= i < len(doc)]
            return classify_license_text(" ".join(pages))
        t = content.decode("utf-8", "ignore")
        m = re.search(r"<license[\s\S]{0,1500}?</license>", t)
        if m:
            return classify_license_text(m.group(0))
        if "<openaccessUserLicense>" in t:
            return classify_license_text(re.search(r"<openaccessUserLicense>([^<]*)", t).group(1))
        return classify_license_text(" ".join(re.findall(r'creativecommons\.org/[^"\'\s<]+', t)[:5]) + " " +
                                     " ".join(re.findall(r'[^<>]{0,80}Creative Commons[^<>]{0,120}', t)[:3]))
    except Exception:
        return "", ""


def compatible(oa_lic, doc_lic):
    if not doc_lic:
        return True
    if doc_lic in ("NC", "ND"):
        return False
    return True


def fetch_one(pol, c):
    rid = c["openalex_id"]
    tried = []
    land_ev = None
    for route, url, fmt in routes_for(c):
        if route == "europepmc_lookup":
            pmcid = europepmc_lookup(pol, url)
            if not pmcid:
                tried.append("europepmc:none")
                continue
            route, url = "europepmc_xml", f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
        if route == "landing_meta_pdf":
            purl, land_ev, st = landing_pdf(pol, url)
            if not purl:
                tried.append(f"{route}:{st}")
                continue
            url = purl
        if route == "elsevier_api":
            r, st = pol.get(url, headers={"X-ELS-APIKey": os.environ["ELSEVIER_API_KEY"]})
        else:
            r, st = pol.get(url)
        if not r:
            tried.append(f"{route}:{st}")
            continue
        body = r.content
        ctype = r.headers.get("content-type", "")
        if fmt == "pdf" and not body.startswith(b"%PDF"):
            if "html" in ctype and route == "oa_pdf":   # some pdf_url values are landing pages
                m = re.search(rb'citation_pdf_url["\'][^>]+content=["\']([^"\']+)', body)
                if m:
                    r2, st2 = pol.get(urllib.parse.urljoin(r.url, html.unescape(m.group(1).decode())))
                    if r2 is not None and r2.content.startswith(b"%PDF"):
                        body = r2.content
            if not body.startswith(b"%PDF"):
                tried.append(f"{route}:not_pdf")
                continue
        if fmt == "xml" and (b"<body" not in body and b"ce:sections" not in body):
            tried.append(f"{route}:no_body")
            continue
        if route == "arxiv_html" and b"ltx_document" not in body:
            tried.append(f"{route}:no_ltx")
            continue
        if route == "springer_html" and b"c-article-section" not in body:
            tried.append(f"{route}:no_article_body")
            continue
        doc_lic, doc_ev = sniff_license(fmt, body)
        if not doc_lic and land_ev and land_ev[0]:
            doc_lic, doc_ev = land_ev
        if not compatible(c["license"], doc_lic):
            tried.append(f"{route}:license_conflict({doc_lic})")
            return None, tried, dict(route=route, url=url, doc_license=doc_lic, evidence=doc_ev)
        rel, dest = save(body, rid, fmt)
        lic = c["license"]
        if doc_lic == "CC-BY-SA":
            lic = "cc-by-sa"
        elif doc_lic in ("CC-BY", "CC0", "PD") and lic == "cc-by-sa" and c["license_source"] != "primary_location":
            lic = {"CC-BY": "cc-by", "CC0": "cc0", "PD": "public-domain"}[doc_lic]
        ev = (f"OpenAlex {c['license_source']}.license={c['license']} (best_oa_location={c['best_oa_license']}, "
              f"{c['best_oa_version']}, {c['best_oa_host']})")
        ev += f"; document statement: {doc_ev}" if doc_ev else "; no licence statement found in the document"
        rec = Record(id=f"{GROUP}/{rid}", group=GROUP, title=c["title"], url=url, publisher=c["publisher"] or c["venue"],
                     license=LIC_SPDX.get(lic, lic), tier=LIC_TIER[lic], license_evidence=ev, path=rel,
                     sha256=__import__("hashlib").sha256(body).hexdigest(), bytes=len(body), fmt=fmt,
                     date=c["date"] or str(c["year"]), topics=[c["primary_topic"]] if c["primary_topic"] else [],
                     taxonomy=[t for t in (c["taxonomy"] or "").split(",") if t],
                     notes=json.dumps(dict(route=route, doi=c["doi"], venue=c["venue"], score=c["score"],
                                           rank=int(c["rank"]), doc_license=doc_lic, tried=tried)))
        return rec, tried, None
    return None, tried, None


def fetch(top=None, workers=16):
    import pandas as pd
    df = pd.read_parquet(os.path.join(CAND, "candidates.parquet"))
    sel = df[df.selected].sort_values("rank")
    if top:
        sel = sel.head(top)
    # volume for MDPI file names (kept in the raw OpenAlex records)
    vol = {}
    for fn in os.listdir(OA_DIR):
        if fn.endswith(".jsonl.gz"):
            try:
                for line in gzip.open(os.path.join(OA_DIR, fn), "rt"):
                    if '10.3390/' in line:
                        w = json.loads(line)
                        vol[w["id"].split("/")[-1]] = (w.get("biblio") or {}).get("volume")
            except EOFError:
                pass
    man = Manifest(GROUP)
    fail_path = os.path.join(RAW, "failures.jsonl")
    failed = set()
    if os.path.exists(fail_path):
        for line in open(fail_path):
            failed.add(json.loads(line)["id"])
    todo = [c for c in sel.to_dict("records") if not man.has(f"{GROUP}/{c['openalex_id']}")
            and f"{GROUP}/{c['openalex_id']}" not in failed]
    for c in todo:
        c["volume"] = vol.get(c["openalex_id"])
    log(f"fetch: {len(sel)} selected in scope, {len(todo)} to do, workers={workers}")
    pol = Polite(1.0)
    mlock = threading.Lock()
    n_ok = n_fail = 0
    t0 = time.time()
    # interleave publishers so the per-host throttle does not serialise the pool
    todo.sort(key=lambda c: (hash(c["publisher"]) % 7, c["rank"]))
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(fetch_one, pol, c): c for c in todo}
        for i, fu in enumerate(as_completed(futs), 1):
            c = futs[fu]
            try:
                rec, tried, conflict = fu.result()
            except Exception as e:
                rec, tried, conflict = None, [f"exception:{type(e).__name__}:{e}"[:200]], None
            with mlock:
                if rec:
                    man.add(rec)
                    n_ok += 1
                else:
                    n_fail += 1
                    with open(fail_path, "a") as fh:
                        fh.write(json.dumps(dict(id=f"{GROUP}/{c['openalex_id']}", doi=c["doi"], publisher=c["publisher"],
                                                 venue=c["venue"], tried=tried, conflict=conflict,
                                                 time=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")
            if i % 50 == 0 or i == len(todo):
                log(f"fetch: {i}/{len(todo)} ok={n_ok} fail={n_fail} {(time.time() - t0) / i:.2f}s/paper")
    return n_ok, n_fail


# ---------------------------------------------------------------------------------------------------------------
# 4. Extraction: title, abstract, body sections with headings, figure/table captions; no references,
#    affiliations, acknowledgements/funding/COI boilerplate, or image data.
DROP_SEC = re.compile(r"^\s*(\d+(\.\d+)*\.?\s*)?(references?|bibliography|literature cited|works cited|acknowledge?ments?|"
                      r"funding|author contributions?|authors?'? contributions?|conflicts? of interest|competing interests?|"
                      r"declaration of competing interest|declarations?|data availability( statement)?|"
                      r"credit authorship contribution statement|institutional review board statement|"
                      r"informed consent statement|supplementary materials?|supporting information|ethics|"
                      r"ethics approval.*|consent for publication|availability of data and materials|"
                      r"author information|additional information|rights and permissions|about this article|"
                      r"publisher'?s note|disclaimer|ethics declarations|compliance with ethical standards|abbreviations|orcid|notes|footnotes|appendix [a-z]?\s*supplementary.*)\s*:?\s*$", re.I)


def norm_ws(t):
    t = t.replace(" ", " ").replace(" ", " ").replace("​", "")
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _mml_text(el):
    alt = el.get("alttext")
    if alt:
        return alt
    toks = [x.strip() for x in el.itertext() if x.strip()]
    return " ".join(toks)


def jats_to_text(raw):
    from lxml import etree
    root = etree.fromstring(raw, parser=etree.XMLParser(recover=True, huge_tree=True, resolve_entities=False))
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]

    def txt(el):
        # inline text with math flattened, xrefs kept as text, footnote markers dropped
        parts = []

        def rec(e):
            if not isinstance(e.tag, str):
                return
            if e.tag in ("math",):
                parts.append(" " + _mml_text(e) + " ")
                if e.tail:
                    parts.append(e.tail)
                return
            if e.tag in ("alternatives",):
                tex = e.find("tex-math")
                m = e.find("math")
                parts.append(" " + ((tex.text or "") if tex is not None else (_mml_text(m) if m is not None else "")) + " ")
                if e.tail:
                    parts.append(e.tail)
                return
            if e.tag in ("graphic", "inline-graphic", "media", "fn", "object-id"):
                if e.tail:
                    parts.append(e.tail)
                return
            if e.text:
                parts.append(e.text)
            for ch in e:
                rec(ch)
            if e.tail:
                parts.append(e.tail)
        if el.text:
            parts.append(el.text)
        for ch in el:
            rec(ch)
        return re.sub(r"\s+", " ", "".join(parts)).strip()

    out = []
    tg = root.find(".//front//title-group/article-title")
    if tg is not None:
        out.append("# " + txt(tg))
    for ab in root.findall(".//front//abstract"):
        if ab.get("abstract-type") in ("graphical", "teaser"):
            continue
        out.append("## Abstract")
        ps = ab.findall(".//p")
        out.extend(txt(p) for p in ps) if ps else out.append(txt(ab))
    kw = [txt(k) for k in root.findall(".//front//kwd-group/kwd")]
    if kw:
        out.append("Keywords: " + "; ".join(kw))

    def table_text(tw):
        lines = []
        cap = tw.find("caption")
        lab = tw.find("label")
        head = ((txt(lab) + " ") if lab is not None else "") + (txt(cap) if cap is not None else "")
        if head.strip():
            lines.append(head.strip())
        rows = tw.findall(".//tr")
        if 0 < len(rows) <= 40:
            for tr in rows:
                cells = [txt(c) for c in tr if isinstance(c.tag, str) and c.tag in ("td", "th")]
                if any(cells):
                    lines.append(" | ".join(cells))
        for f in tw.findall(".//table-wrap-foot//p"):
            lines.append(txt(f))
        return "\n".join(lines)

    def walk(sec, depth):
        title = sec.find("title")
        lab = sec.find("label")
        ttl = ((txt(lab) + " ") if lab is not None else "") + (txt(title) if title is not None else "")
        if ttl.strip() and DROP_SEC.match(ttl.strip()):
            return
        if sec.get("sec-type") in ("supplementary-material", "ack", "COI-statement", "data-availability"):
            return
        if ttl.strip():
            out.append("#" * min(depth + 1, 4) + " " + ttl.strip())
        for ch in sec:
            if not isinstance(ch.tag, str):
                continue
            if ch.tag == "sec":
                walk(ch, depth + 1)
            elif ch.tag == "p":
                # tables/figures nested in paragraphs
                for tw in ch.findall(".//table-wrap"):
                    out.append(table_text(tw))
                    tw.getparent().remove(tw)
                for fg in ch.findall(".//fig"):
                    out.append(fig_text(fg))
                    fg.getparent().remove(fg)
                t = txt(ch)
                if t:
                    out.append(t)
            elif ch.tag in ("list",):
                for li in ch.findall("list-item"):
                    out.append("- " + txt(li))
            elif ch.tag == "disp-formula":
                out.append(txt(ch))
            elif ch.tag == "fig":
                out.append(fig_text(ch))
            elif ch.tag == "table-wrap":
                out.append(table_text(ch))
            elif ch.tag in ("boxed-text", "disp-quote", "statement", "def-list"):
                out.append(txt(ch))

    def fig_text(fg):
        lab = fg.find("label")
        cap = fg.find("caption")
        return (((txt(lab) + " ") if lab is not None else "") + (txt(cap) if cap is not None else "")).strip()

    body = root.find(".//body")
    if body is not None:
        walk(body, 0)
    for app in root.findall(".//back//app"):
        walk(app, 1)
    # nomenclature / glossary is useful domain vocabulary
    for gl in root.findall(".//back//glossary"):
        items = [txt(x) for x in gl.findall(".//def-item")]
        if items:
            out.append("## Nomenclature\n" + "\n".join(items))
    return norm_ws("\n\n".join(o for o in out if o and o.strip()))


def elsevier_to_text(raw):
    from lxml import etree
    root = etree.fromstring(raw, parser=etree.XMLParser(recover=True, huge_tree=True))
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    t = lambda e: re.sub(r"\s+", " ", "".join(e.itertext())).strip()  # noqa: E731
    out = []
    ti = root.find(".//coredata/title")
    if ti is not None:
        out.append("# " + t(ti))
    for ab in root.findall(".//abstract"):
        if ab.get("class") in (None, "author"):
            out.append("## Abstract")
            out.extend(t(p) for p in ab.findall(".//simple-para"))
    def walk(sec, d):
        st = sec.find("section-title")
        lab = sec.find("label")
        ttl = ((t(lab) + " ") if lab is not None else "") + (t(st) if st is not None else "")
        if ttl.strip() and DROP_SEC.match(ttl.strip()):
            return
        if ttl.strip():
            out.append("#" * min(d + 1, 4) + " " + ttl.strip())
        for ch in sec:
            if ch.tag == "section":
                walk(ch, d + 1)
            elif ch.tag == "para":
                out.append(t(ch))
            elif ch.tag in ("figure", "table"):
                cap = ch.find(".//caption")
                lab = ch.find("label")
                out.append((((t(lab) + " ") if lab is not None else "") + (t(cap) if cap is not None else "")).strip())
    secs = root.find(".//sections")
    if secs is not None:
        for s in secs:
            if s.tag == "section":
                walk(s, 1)
            elif s.tag == "para":
                out.append(t(s))
    return norm_ws("\n\n".join(o for o in out if o))


def arxiv_html_to_text(raw):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw, "lxml")
    for m in soup.find_all("math"):
        m.replace_with(" " + (m.get("alttext") or m.get_text(" ")) + " ")
    for sel in ["nav", "header", "footer", ".ltx_bibliography", ".ltx_acknowledgements", ".ltx_page_footer",
                ".ltx_authors", ".ltx_role_affiliation", ".ltx_note", "figure img", "script", "style", ".ltx_dates"]:
        for e in soup.select(sel):
            e.decompose()
    out = []
    h = soup.select_one("h1.ltx_title")
    if h:
        out.append("# " + h.get_text(" ", strip=True))
    ab = soup.select_one(".ltx_abstract")
    if ab:
        out.append("## Abstract")
        out.extend(p.get_text(" ", strip=True) for p in ab.select("p"))
        ab.decompose()
    skip = False
    for e in soup.select("h2, h3, h4, h5, .ltx_para > p, .ltx_para > .ltx_p, figcaption, .ltx_caption, li.ltx_item"):
        if e.name in ("h2", "h3", "h4", "h5"):
            ttl = e.get_text(" ", strip=True)
            skip = bool(DROP_SEC.match(re.sub(r"^[A-Z0-9.]+\s+", "", ttl))) or bool(DROP_SEC.match(ttl))
            if not skip:
                out.append("#" * (int(e.name[1]) if e.name != "h2" else 2) + " " + ttl)
        elif not skip:
            tx = e.get_text(" ", strip=True)
            if tx and (not out or tx != out[-1]):
                out.append(tx)
    return norm_ws("\n\n".join(out))


def springer_html_to_text(raw):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw, "lxml")
    for m in soup.find_all("math"):
        m.replace_with(" " + (m.get("alttext") or m.get_text(" ")) + " ")
    out = []
    h = soup.select_one("h1.c-article-title") or soup.find("h1")
    if h:
        out.append("# " + h.get_text(" ", strip=True))
    for sec in soup.select("section[data-title]"):
        ttl = sec.get("data-title", "")
        if DROP_SEC.match(ttl) or ttl.lower() in ("rights and permissions", "about this article", "change history"):
            continue
        out.append("## " + ttl)
        for e in sec.select("h3, h4, p, figcaption, .c-article-table-title, li"):
            if e.find_parent(["figure"]) and e.name == "p" and not e.find_parent("figcaption"):
                continue
            tx = e.get_text(" ", strip=True)
            if not tx:
                continue
            if e.name in ("h3", "h4"):
                out.append("### " + tx)
            elif e.name == "li":
                out.append("- " + tx)
            else:
                out.append(tx)
    return norm_ws("\n\n".join(dict.fromkeys(out)))


HEAD_RX = re.compile(r"^((\d{1,2}(\.\d{1,2}){0,3}\.?)|([IVX]{1,5}\.)|([A-Z]\.))\s+[A-Z][^\n]{1,90}$")
WORD_HEAD_RX = re.compile(r"^(abstract|introduction|background|literature review|related work|methods?|methodology|"
                          r"materials and methods|results|discussion|results and discussion|conclusions?|"
                          r"summary|nomenclature|case study|experimental setup)\s*:?$", re.I)
BOILER_RX = re.compile(r"(e-?mail|corresponding author|received:?\s*\d|accepted:?\s*\d|published:?\s*\d|"
                       r"available online|©|copyright|this article is an open access|licensee |creative commons|"
                       r"citation:|academic editor|https?://doi\.org|journal homepage|contents lists available|"
                       r"^doi:|^www\.|^\d+\s*$|^page \d+|downloaded from)", re.I)


LINE_DROP_RX = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|ORCID|orcid\.org|^\s*\d{1,3}\s*$|^\s*Page \d+ of \d+", re.I)
REF_MARK_RX = re.compile(r"\(\d{4}[a-z]?\)|\bdoi\b|\[\d{1,3}\]|https?://|\b(19|20)\d{2}[;,]\s*\d+\s*[(:,]|\bpp?\.\s*\d+|"
                         r"\b[A-Z][a-z]+,\s+[A-Z]\.(\s?[A-Z]\.)?,", re.I)
REF_LIKE_RX = re.compile(r"^\s*(\[\d{1,3}\]|\d{1,3}\.\s+[A-Z][a-z]+,?\s+[A-Z]|[A-Z][a-z]+,\s+[A-Z]\.(,| and| &))|"
                         r"\(\d{4}[a-z]?\)\.|\bdoi\.org/|\bdoi:\s*10\.|https?://\S+\s*$|et al\.,? \(?\d{4}")


PARA_DROP_RX = re.compile(r"^(all claims expressed in this article|publisher'?s note|conflicts? of interest|"
                          r"the authors? declares?|this (research|work|study) (was|is) (supported|funded)|"
                          r"this research received no|funding:?|acknowledge?ments?:?|data availability|"
                          r"author contributions|credit authorship|declaration of competing|generative ai statement|"
                          r"supplementary material|the original contributions presented|edited by|reviewed by|"
                          r"\*?correspondence:?|received:? |accepted:? |published:? |citation:? |"
                          r"the images or other third party material|to view a copy of this licen[cs]e|"
                          r"open access\.? this article is|this article is licensed under|this is an open access article|"
                          r"copyright:? ?©|© \d{4} the authors?)", re.I)


ACK_RX = re.compile(r"gratefully acknowledge|thankfully acknowledged|gratefully acknowledged|acknowledges? (the )?(financial )?"
                    r"support|(was|is|were) (partially |partly )?(funded|supported) by|grant (no\.?|number|agreement)|"
                    r"the authors (would like to )?thank", re.I)


def pdf_to_text(raw, title=""):
    import pymupdf
    doc = pymupdf.open(stream=raw, filetype="pdf")
    if len(doc) > 80:   # whole proceedings volumes / theses bundles: not a single paper
        raise ValueError("too_many_pages")
    pages = []
    for pg in doc:
        blocks = pg.get_text("blocks", flags=pymupdf.TEXT_DEHYPHENATE | pymupdf.TEXT_PRESERVE_WHITESPACE, sort=True)
        h = pg.rect.height
        bl = []
        for b in blocks:
            if b[6] != 0:      # image block
                continue
            t = b[4].strip()
            if not t:
                continue
            bl.append((b[1] / h, t))
        pages.append(bl)
    # repeated headers/footers: short blocks in the top/bottom 8% recurring on many pages
    key = lambda t: re.sub(r"\d+", "#", t.lower())[:60]  # noqa: E731
    cnt = Counter()
    for bl in pages:
        for y, t in {(round(y, 2), t) for y, t in bl}:
            if (y < 0.08 or y > 0.92) and len(t) < 200:
                cnt[key(t)] += 1
    rep = {k for k, v in cnt.items() if v >= max(3, 0.3 * len(pages))}
    paras = []
    for bl in pages:
        for y, t in bl:
            if (y < 0.08 or y > 0.92) and (key(t) in rep or len(t) < 6):
                continue
            t = re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", t)
            lines = [l.strip() for l in t.split("\n") if l.strip() and not LINE_DROP_RX.search(l)]
            if not lines:
                continue
            if len(lines[0]) < 80 and (DROP_SEC.match(lines[0]) or re.match(
                    r"^(references|bibliography|literature cited)\s*:?$", lines[0], re.I)) and len(lines) > 1:
                paras.append("## " + lines[0])
                lines = lines[1:]
            if len(lines) == 1 and (HEAD_RX.match(lines[0]) or WORD_HEAD_RX.match(lines[0])) and len(lines[0]) < 100:
                paras.append("## " + lines[0])
                continue
            paras.append(" ".join(lines))
    # cut at the last references heading in the back half
    cut = None
    for i, p in enumerate(paras):
        q = re.sub(r"^#+\s*", "", p).strip()
        if re.match(r"^(\d+\.?\s*)?(references|bibliography|literature cited|reference list)\s*:?$", q, re.I) and i > 0.4 * len(paras):
            cut = i
    if cut is not None:
        paras = paras[:cut]
    # drop a trailing block of reference-like paragraphs (also catches two-column interleaving after the cut)
    def ref_like(p):
        if p.startswith("## "):
            return False
        dens = len(REF_MARK_RX.findall(p)) / max(1.0, len(p) / 250)
        return dens >= 1.0 or bool(REF_LIKE_RX.match(p[:120]))
    flags = [ref_like(p) for p in paras]
    best, refs = None, 0
    for i in range(len(paras) - 1, int(0.5 * len(paras)) - 1, -1):
        refs += flags[i]
        if flags[i] and refs >= 4 and refs / (len(paras) - i) >= 0.7:
            best = i
    if best is not None:
        paras = paras[:best]
    out, skip = [], False
    for p in paras:
        if p.startswith("## "):
            skip = bool(DROP_SEC.match(p[3:]))
            if not skip:
                out.append(p)
            continue
        if skip:
            continue
        if len(p) < 250 and BOILER_RX.search(p):
            continue
        if len(p) < 800 and (PARA_DROP_RX.match(p) or ACK_RX.search(p)):
            continue
        out.append(p)
    text = "\n\n".join(out)
    if title and not text.lower().startswith("# "):
        text = "# " + title + "\n\n" + text
    return norm_ws(text)


def extract_one(args):
    rec, cand = args
    path = os.path.join(ROOT, rec["path"])
    raw = open(path, "rb").read()
    route = json.loads(rec["notes"]).get("route", "")
    try:
        if rec["fmt"] == "xml":
            text = elsevier_to_text(raw) if route == "elsevier_api" else jats_to_text(raw)
        elif rec["fmt"] == "pdf":
            text = pdf_to_text(raw, cand.get("title", ""))
        elif route == "arxiv_html":
            text = arxiv_html_to_text(raw)
        elif route == "springer_html":
            text = springer_html_to_text(raw)
        else:
            return None, "unknown_format"
    except Exception as e:
        return None, f"parse_error:{type(e).__name__}"
    # abstract fallback from OpenAlex if the document had none
    if "## Abstract" not in text[:5000] and cand.get("abstract") and rec["fmt"] != "pdf":
        text = text.replace("\n\n", f"\n\n## Abstract\n\n{cand['abstract']}\n\n", 1) if text.startswith("# ") else \
            f"# {cand['title']}\n\n## Abstract\n\n{cand['abstract']}\n\n{text}"
    if not text.startswith("# "):
        text = f"# {cand['title']}\n\n{text}"
    n = len(text)
    alpha = sum(ch.isalpha() for ch in text[:20000]) / max(1, min(n, 20000))
    if n < 3000:
        return None, "too_short"
    if alpha < 0.55:
        return None, "garbled_text"
    authors = json.loads(cand.get("authors") or "[]")
    lic = rec["license"]
    attribution = (f"{', '.join(a for a in authors[:10] if a)}{' et al.' if cand.get('n_authors', 0) > 10 else ''} "
                   f"({cand.get('year')}). {cand.get('title')}. {cand.get('venue')}. "
                   f"{'https://doi.org/' + cand['doi'] if cand.get('doi') else rec['url']}. Licence: {lic}.")
    return dict(id=rec["id"], title=cand.get("title") or rec["title"], doi=cand.get("doi", ""), url=rec["url"],
                license=lic, tier=rec["tier"], venue=cand.get("venue", ""), publisher=cand.get("publisher", ""),
                year=cand.get("year"), authors=authors[:10], text=text, n_chars=n,
                taxonomy=[t for t in (cand.get("taxonomy") or "").split(",") if t],
                relevance=dict(score=cand.get("score"), rank=int(cand.get("rank") or 0),
                               primary_topic=cand.get("primary_topic"), top_terms=cand.get("top_terms")),
                route=route, license_evidence=rec["license_evidence"], attribution=attribution), "ok"


def extract(workers=32, max_rank=None):
    import pandas as pd
    from multiprocessing import Pool
    df = pd.read_parquet(os.path.join(CAND, "candidates.parquet"))
    cand = {r["openalex_id"]: r for r in df.to_dict("records")}
    man = os.path.join(RAW, "manifest.jsonl")
    recs = {}
    for line in open(man):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:      # a line still being written by a concurrent fetch
            continue
        recs[r["id"]] = r
    # only papers that are still eligible under the current scoring (re-scoring can demote fetched papers)
    jobs = [(r, cand[k]) for r in recs.values() if (k := r["id"].split("/")[-1]) in cand and cand[k]["eligible"]
            and (max_rank is None or cand[k]["rank"] <= max_rank)]
    ok, bad = [], Counter()
    with Pool(workers) as pool:
        for res, st in pool.imap_unordered(extract_one, jobs, chunksize=4):
            if res:
                ok.append(res)
            else:
                bad[st] += 1
    ok.sort(key=lambda r: r["relevance"]["rank"] or 10 ** 9)
    from common import write_text
    write_text(GROUP, ok)
    with open(os.path.join(RAW, "extract_failures.json"), "w") as fh:
        json.dump(dict(bad), fh)
    log(f"extract: {len(ok)} texts, {sum(r['n_chars'] for r in ok):,} chars; rejected {dict(bad)}")
    return ok, bad


# ---------------------------------------------------------------------------------------------------------------
# 5. Stats for REPORT_papers.md
def stats():
    import pandas as pd
    df = pd.read_parquet(os.path.join(CAND, "candidates.parquet"))
    out = {}
    out["candidates"] = len(df)
    out["duplicates"] = int(df.duplicate.sum())
    out["by_license_all"] = df.license.fillna("none").value_counts().to_dict()
    out["eligible"] = int(df.eligible.sum())
    sel = df[df.selected]
    out["selected"] = len(sel)
    out["min_selected_score"] = float(sel.score.min())
    out["selected_by_license"] = sel.license.value_counts().to_dict()
    out["selected_top_venues"] = sel.venue.replace("", "(none)").value_counts().head(30).to_dict()
    out["selected_by_publisher"] = sel.publisher.replace("", "(none)").value_counts().head(15).to_dict()
    out["candidates_top_venues"] = df.venue.replace("", "(none)").value_counts().head(30).to_dict()
    out["flags_all"] = df["flags"].str.split(",").explode().replace("", "(none)").value_counts().to_dict()
    out["conference_series_all"] = int(df["flags"].str.contains("conference_series").sum())
    out["conference_series_selected"] = int(sel["flags"].str.contains("conference_series").sum())
    out["low_value_excluded"] = int(df["flags"].str.contains("low_value_publisher").sum())
    out["selected_taxonomy"] = sel.taxonomy.str.split(",").explode().replace("", "(none)").value_counts().to_dict()
    man = [json.loads(l) for l in open(os.path.join(RAW, "manifest.jsonl"))] if os.path.exists(os.path.join(RAW, "manifest.jsonl")) else []
    out["fetched"] = len(man)
    out["fetched_by_route"] = dict(Counter(json.loads(r["notes"])["route"] for r in man))
    out["fetched_doc_license_statement"] = dict(Counter(json.loads(r["notes"]).get("doc_license") or "(none found)" for r in man))
    out["fetched_bytes"] = sum(r["bytes"] for r in man)
    fails = [json.loads(l) for l in open(os.path.join(RAW, "failures.jsonl"))] if os.path.exists(os.path.join(RAW, "failures.jsonl")) else []
    out["failed"] = len(fails)
    out["failed_by_publisher"] = dict(Counter(f["publisher"] or "(none)" for f in fails).most_common(12))
    out["failed_last_reason"] = dict(Counter((f["tried"][-1].split(":")[0] + ":" + f["tried"][-1].split(":")[-1]) if f["tried"] else "no_route" for f in fails).most_common(12))
    out["license_conflicts"] = sum(1 for f in fails if f.get("conflict"))
    if os.path.exists(TEXT):
        n = c = 0
        tier, route, lic = Counter(), Counter(), Counter()
        for line in open(TEXT):
            r = json.loads(line)
            n += 1
            c += r["n_chars"]
            tier[r["tier"]] += 1
            route[r["route"]] += r["n_chars"]
            lic[r["license"]] += 1
        out["texts"] = n
        out["chars"] = c
        out["est_tokens_chars_div_4"] = c // 4
        out["texts_by_tier"] = dict(tier)
        out["texts_by_license"] = dict(lic)
        out["chars_by_route"] = dict(route)
    p = os.path.join(RAW, "stats.json")
    json.dump(out, open(p, "w"), indent=1)
    print(json.dumps(out, indent=1))
    return out


# ---------------------------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["harvest", "score", "fetch", "extract", "stats"])
    ap.add_argument("--only", nargs="*", help="harvest: job-name prefixes")
    ap.add_argument("--top", type=int, default=None, help="fetch: only the top-N ranked selected papers")
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    if a.stage == "harvest":
        sys.exit(0 if harvest(a.only) else 3)
    elif a.stage == "score":
        score()
    elif a.stage == "fetch":
        fetch(a.top, a.workers)
    elif a.stage == "extract":
        extract(a.workers, a.top)
    elif a.stage == "stats":
        stats()


if __name__ == "__main__":
    main()
