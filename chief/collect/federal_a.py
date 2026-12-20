"""CHIEF corpus v2, Phase A collector: public-domain US federal sources that corpus v1 listed but did not collect.

Group "federal_a" (kept apart from the v1 "federal" group so v1 stays reproducible):
    data/chief/raw/federal_a/api/<source>.jsonl      raw listing records exactly as the publisher's API/index gave them
    data/chief/raw/federal_a/catalog/<source>.jsonl  one line per candidate document, with the screening decision
    data/chief/raw/federal_a/files/<source>/...      downloaded originals
    data/chief/raw/federal_a/extract/<name>.json     per-document extraction cache (text + page statistics)
    data/chief/raw/federal_a/status.jsonl            every failure, block or skip, with the reason
    data/chief/raw/federal_a/manifest.jsonl          provenance + licence record per accepted document
    data/chief/text/federal_a.jsonl                  extracted text

Rules (same as v1, see chief/collect/federal.py):
  - identified crawler User-Agent, robots.txt respected, >= 1.2 s between requests to one host (10 s where the host
    asks for it). A host that refuses the crawler is logged as "blocked" and left alone: no browser impersonation.
  - tier A only when the document itself carries a public-release / not-subject-to-copyright statement (quote stored);
    other federal documents are tier B "PD-USGov-unverified" until agency-level evidence is reviewed.
  - pages that flag third-party copyrighted material are dropped and listed in the record's notes.
  - screening is recorded, not silent: every listed document gets screen = "keep" or "out:<reason>" in the catalogue.

Usage:
    python federal_a.py discover <source>        build the catalogue (network: listing pages / APIs only)
    python federal_a.py download <source>        fetch the kept documents (resumable)
    python federal_a.py run <source>[,<source>]  discover + download
    python federal_a.py extract [--workers N]    extract every downloaded file, write manifest and text
    python federal_a.py stats                    counts per source
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import quote, unquote, urljoin, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import federal as fed  # noqa: E402
from common import ROOT, Fetcher, Manifest, Record, sha256_file  # noqa: E402

GROUP = "federal_a"
RAW = os.path.join(ROOT, "raw", GROUP)
FILES = os.path.join(RAW, "files")
STATUS = os.path.join(RAW, "status.jsonl")
fed.GROUP, fed.RAW, fed.FILES, fed.STATUS = GROUP, RAW, FILES, STATUS   # reuse fed.log_status / fed.allowed
F = fed.F
SLOW = Fetcher(delay=10.0, timeout=180)        # hosts whose robots.txt asks for Crawl-delay: 10
log_status, allowed, slug = fed.log_status, fed.allowed, fed.slug


@dataclasses.dataclass
class Doc:
    rid: str
    source: str
    title: str
    url: str
    publisher: str
    kind: str = "pdf"            # pdf | html | ecfr
    authorship: str = "fed"      # fed | contractor | law
    date: str = ""
    topics: list = dataclasses.field(default_factory=list)
    notes: str = ""
    screen: str = "keep"         # keep | out:<reason>
    landing: str = ""            # human-readable page for the document
    meta: dict = dataclasses.field(default_factory=dict)


def cat_path(source):
    return os.path.join(RAW, "catalog", source + ".jsonl")


def save_catalog(source, docs):
    os.makedirs(os.path.dirname(cat_path(source)), exist_ok=True)
    seen, out = set(), []
    for d in docs:
        if d.rid not in seen:
            seen.add(d.rid)
            out.append(d)
    tmp = cat_path(source) + ".tmp"
    with open(tmp, "w") as f:
        for d in out:
            f.write(json.dumps(dataclasses.asdict(d), ensure_ascii=False) + "\n")
    os.replace(tmp, cat_path(source))
    c = collections.Counter(d.screen.split(":")[0] for d in out)
    print(f"[catalog] {source}: {len(out)} listed, {c['keep']} kept, {c['out']} screened out", flush=True)
    return out


def load_catalog(source):
    p = cat_path(source)
    return [Doc(**json.loads(l)) for l in open(p)] if os.path.exists(p) else []


def save_api(source, rows):
    os.makedirs(os.path.join(RAW, "api"), exist_ok=True)
    with open(os.path.join(RAW, "api", source + ".jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def local_path(d):
    ext = {"pdf": ".pdf", "html": ".html", "ecfr": ".xml"}[d.kind]
    return os.path.join(FILES, d.source, d.rid.split("/", 1)[1] + ext)


# ============================================================================= WBDG (Whole Building Design Guide)
# The site was rebuilt in 2026; /api/documents lists every hosted federal criteria document with its files.
# WBDG's own articles are NIBS copyright and are not collected; only the hosted federal documents are.

WBDG = "https://www.wbdg.org"
# libraries (first two path segments of the document's page) that are not text about running buildings
WBDG_OUT_LIB = {
    "dha/mhs-space-templates": "room layout templates", "dha/mhs-dod-space-planning-criteria": "space planning",
    "dha/dha-fac-examples": "example drawings", "airforce/ifs": "installation architectural style guides",
    "airforce/prototypes-standard-designs": "prototype drawings", "navy/cad": "CAD files",
    "navy/ffe-criteria-templates": "furniture templates", "navy/ndbm": "design-build contract templates",
    "navy/project-information-form-specifications-cover-sheet": "forms", "navy/nfgs": "regional spec forms",
    "nibs/criteria": "NIBS copyright", "dod/non-cos-standards": "non-government standards (copyright)",
    "nist/voluntary-product-standards": "product standards (lumber, plywood)",
    "army/other-transaction-authority-specifications": "contract forms", "army/standards": "concrete test methods",
    "army-cw/resource-library": "civil works", "usab/aba-standards": "accessibility standard",
}
# UFGS divisions kept: general requirements (commissioning, O&M data, training), envelope items an operator
# maintains, conveying, fire, plumbing, HVAC, automation, electrical, communications, safety/security, utilities,
# process/water/power equipment. Out: site work, structure, finishes, furnishings, marine, transportation.
UFGS_KEEP_DIV = {"01", "07", "08", "11", "13", "14", "21", "22", "23", "25", "26", "27", "28", "33",
                 "40", "41", "42", "43", "44", "46", "48"}
# UFC/FC/UFS/UFM: kept when the series is general O&M/sustainability, roofing/coatings, water, mechanical, electrical,
# fire protection or control-system cybersecurity, or when the title names a building system or O&M activity; then
# titles about facility types and disciplines outside building operations are removed.
UFC_KEEP_SERIES = re.compile(r"\b(1-200|1-300|3-110|3-190|3-230|3-240|3-280|3-4\d\d|3-5\d\d|3-6\d\d|3-8\d\d|"
                             r"4-010-06|4-030|4-510|4-826)")
OPS_TITLE = re.compile(
    r"hvac|heating|cooling|chiller|boiler|ventilat|air.condition|mechanical|electric|power|lighting|energy|meter|"
    r"commission|control|\bddc\b|umcs|bacnet|cyber|fire|sprinkler|alarm|plumbing|water|legionella|mold|mildew|"
    r"indoor air|\biaq\b|radon|asbestos|\blead\b|refriger|elevator|roof|envelope|air barrier|sustainab|leed|"
    r"maintenance|operation|o&m|safety|arc.flash|generator|\bups\b|batter|solar|photovoltaic|utilit|steam|corrosion|"
    r"cathodic|humid|moisture|insulation|transformer|motor|pump|\bfans?\b|duct|piping|valve|facility condition|"
    r"building|resilien|emergency|hazard|inspection|reliab|medical gas|compressed air|natural gas|fuel oil", re.I)
UFC_OUT_TITLE = re.compile(
    r"airfield|pavement|runway|waterfront|pier|wharf|dredg|railroad|seismic|structural|geotech|soil|foundation|"
    r"blast|antiterrorism|landscape|housing|child development|chapel|fitness|range|dockside|masonry|concrete|"
    r"aircraft|hangar|ammunition|explosive|bridge|dam\b|surveying|master planning|installation planning|"
    r"cost engineering|programming cost|dining|lodging|training facilit|brig|kennel|museum|bowling|"
    r"vehicle maintenance|tactical|parachute|magazine|fuel(ing)? (facilit|system)|petroleum|nuclear weapon|"
    r"shock isolation|play area|berthing|small craft|entry control|forced entry|arresting|dust control|"
    r"security engineering|\(FOUO\)|heliport|drainage|dry ?dock|mooring", re.I)
FFC_OUT_TITLE = re.compile(r"superfund|cercla|remediation|treatability|ground.?water|solid waste|pcb spill|"
                           r"incinerat|stack height|stormwater|historic propert|accessib", re.I)
# USACE Engineering and Construction Bulletins are mostly administrative notices: kept only on a building-systems title
WBDG_TITLE_SCREENED = {"airforce/design-guides-standards", "dod/ecb", "dod/supp-tech-documents", "army/resource-library", "airforce/guidance-documents",
                       "airforce/policies-guidance", "ang/etl", "ang/instructions", "navy/itg"}


def wbdg_publisher(d):
    try:
        return d["federalAgencies"][0]["federalAgency"]["name"]
    except Exception:
        return d.get("ffcAgency") or "U.S. federal agency (via WBDG)"


def wbdg_screen(d, lib, pdfs):
    title, status, typ = d.get("title") or "", d.get("status") or "", d.get("type") or ""
    if not pdfs:
        return "out:no PDF file"
    if lib in WBDG_OUT_LIB:
        return "out:" + WBDG_OUT_LIB[lib]
    if typ == "UFGS" or lib.endswith("/ufgs") or lib == "nasa/master-specifications":
        if status != "ACTIVE":
            return "out:retired guide specification"
        m = re.search(r"UFGS[ -](\d\d)", title) or re.search(r"ufgs-(\d\d)", d.get("urlAlias") or "")
        if not m:
            return "out:division index page"
        if m.group(1) not in UFGS_KEEP_DIV:
            return f"out:UFGS division {m.group(1)}"
        return "keep"
    if lib == "dod/ufc":
        if not (UFC_KEEP_SERIES.search(title) or OPS_TITLE.search(title)):
            return "out:UFC series outside building operations"
        if UFC_OUT_TITLE.search(title):
            return "out:UFC facility type or discipline outside building operations"
    if lib.startswith("dhs/") and (FEMA_OUT.search(re.sub(r"[-_.]+", " ", title)) or
                                   re.search(r"earthquake|seismic|tsunami|P-58|steel|collapse|rapid visual", title, re.I)):
        return "out:structural or residential design provisions"
    if lib in ("dot/fhwa-criteria", "nps/criteria", "whs/building-code"):
        return "out:traffic, historic-preservation or local code document"
    if lib.startswith("ffc/") and (not OPS_TITLE.search(title) or FFC_OUT_TITLE.search(title)):
        return "out:environmental remediation or other topic outside building operations"
    if lib in WBDG_TITLE_SCREENED and not OPS_TITLE.search(title):
        return "out:title names no building system or operations activity"
    return "keep"


def discover_wbdg():
    rows, page = [], 1
    while True:
        u = f"{WBDG}/api/documents?limit=50&page={page}"
        if not allowed(u):
            log_status(f"{GROUP}/<wbdg>", "robots_disallowed", u)
            break
        j = F.get(u).json()
        rows += j["data"]
        tot = j["meta"]["pagination"]["totalPages"]
        print(f"[wbdg] list page {page}/{tot}", flush=True)
        if page >= tot:
            break
        page += 1
    keep_keys = ("id", "type", "title", "summary", "publishDate", "urlAlias", "status", "publishState", "ffcAgency",
                 "ufcSubType", "documentNumber", "archivedRescindedDate", "externalUrl", "mediaFiles")
    save_api("wbdg", [{k: r.get(k) for k in keep_keys} | {"publisher": wbdg_publisher(r)} for r in rows])
    return catalog_wbdg()


def catalog_wbdg():
    """Screening only (no network): rebuilds the catalogue from the saved API listing."""
    docs = []
    for line in open(os.path.join(RAW, "api", "wbdg.jsonl")):
        d = json.loads(line)
        alias = (d.get("urlAlias") or "").strip("/")
        if not alias or d.get("publishState") != "PUBLISHED":
            continue
        lib = "/".join(alias.split("/")[:2])
        media = d.get("mediaFiles") or []
        pdfs = [m for m in media if (m.get("fileName") or "").lower().endswith(".pdf") and m.get("id")]
        cur = [m for m in pdfs if m.get("isCurrent") and not m.get("isArchived")]
        if not cur and pdfs:                       # archived documents: newest version
            cur = sorted(pdfs, key=lambda m: m.get("createdAt") or "")[-1:]
        screen = wbdg_screen(d, lib, cur)
        summary = re.sub(r"<[^>]+>", " ", d.get("summary") or "")
        summary = re.sub(r"\s+", " ", summary).strip()
        seen_url = set()
        for i, m in enumerate(cur or [{}]):
            url = f"{WBDG}/api/documents/media/{m['id']}/file" if m.get("id") else ""   # list API omits fileUrl
            if url in seen_url:
                continue
            seen_url.add(url)
            docs.append(Doc(
                rid=f"{GROUP}/wbdg_{slug(alias)}" + (f"_f{i + 1}" if i else ""), source="wbdg_" + slug(lib),
                title=d.get("title") or alias, url=url, publisher=d["publisher"],
                date=(d.get("publishDate") or "")[:10], topics=[d.get("title") or ""], screen=screen,
                landing=f"{WBDG}/{alias}",
                notes="" if d.get("status") == "ACTIVE" else f"status on WBDG: {d.get('status')}",
                meta=dict(library=lib, type=d.get("type"), status=d.get("status"), file=m.get("fileName"),
                          summary=summary[:600])))
    return save_catalog("wbdg", docs)



# ============================================================================= eCFR (regulation text)
# (title, query, heading, topics). Whole subparts where the subpart is about building plant, safety or environment.
ECFR = [
    ("29", "part=1910&subpart=D", "29 CFR 1910 Subpart D Walking-Working Surfaces", ["ladders", "fall protection"]),
    ("29", "part=1910&subpart=E", "29 CFR 1910 Subpart E Exit Routes and Emergency Planning", ["egress", "emergency action plan"]),
    ("29", "part=1910&subpart=F", "29 CFR 1910 Subpart F Powered Platforms, Manlifts, and Vehicle-Mounted Work Platforms", ["building maintenance platforms"]),
    ("29", "part=1910&subpart=G", "29 CFR 1910 Subpart G Occupational Health and Environmental Control", ["ventilation", "noise"]),
    ("29", "part=1910&subpart=H", "29 CFR 1910 Subpart H Hazardous Materials", ["compressed gases", "flammable liquids", "process safety"]),
    ("29", "part=1910&subpart=I", "29 CFR 1910 Subpart I Personal Protective Equipment", ["PPE"]),
    ("29", "part=1910&subpart=J", "29 CFR 1910 Subpart J General Environmental Controls", ["confined space", "lockout/tagout", "sanitation"]),
    ("29", "part=1910&subpart=K", "29 CFR 1910 Subpart K Medical and First Aid", ["first aid"]),
    ("29", "part=1910&subpart=L", "29 CFR 1910 Subpart L Fire Protection", ["fire protection", "extinguishers", "sprinklers", "alarms"]),
    ("29", "part=1910&subpart=M", "29 CFR 1910 Subpart M Compressed Gas and Compressed Air Equipment", ["compressed air"]),
    ("29", "part=1910&subpart=N", "29 CFR 1910 Subpart N Materials Handling and Storage", ["materials handling"]),
    ("29", "part=1910&subpart=O", "29 CFR 1910 Subpart O Machinery and Machine Guarding", ["machine guarding"]),
    ("29", "part=1910&subpart=P", "29 CFR 1910 Subpart P Hand and Portable Powered Tools", ["tools"]),
    ("29", "part=1910&subpart=Q", "29 CFR 1910 Subpart Q Welding, Cutting and Brazing", ["hot work"]),
    ("29", "part=1910&subpart=R", "29 CFR 1910 Subpart R Special Industries (electric power generation, transmission, distribution)", ["electric power"]),
    ("29", "part=1910&section=1910.1001", "29 CFR 1910.1001 Asbestos", ["asbestos"]),
    ("29", "part=1910&section=1910.1025", "29 CFR 1910.1025 Lead", ["lead"]),
    ("29", "part=1910&section=1910.1030", "29 CFR 1910.1030 Bloodborne pathogens", ["bloodborne pathogens"]),
    ("29", "part=1910&section=1910.1053", "29 CFR 1910.1053 Respirable crystalline silica", ["silica"]),
    ("29", "part=1904", "29 CFR Part 1904 Recording and Reporting Occupational Injuries and Illnesses", ["injury records"]),
    ("29", "part=1926&subpart=K", "29 CFR 1926 Subpart K Electrical (construction)", ["electrical safety"]),
    ("29", "part=1926&subpart=M", "29 CFR 1926 Subpart M Fall Protection (construction)", ["fall protection"]),
    ("29", "part=1926&subpart=X", "29 CFR 1926 Subpart X Stairways and Ladders", ["ladders"]),
    ("29", "part=1926&subpart=AA", "29 CFR 1926 Subpart AA Confined Spaces in Construction", ["confined space"]),
    ("29", "part=1926&section=1926.1101", "29 CFR 1926.1101 Asbestos (construction and maintenance work)", ["asbestos"]),
    ("29", "part=1926&section=1926.62", "29 CFR 1926.62 Lead (construction and maintenance work)", ["lead"]),
    ("40", "part=84", "40 CFR Part 84 Phasedown of Hydrofluorocarbons (incl. refrigerant management)", ["refrigerant management", "HFC"]),
    ("40", "part=82&subpart=A", "40 CFR Part 82 Subpart A Production and Consumption Controls (ozone-depleting substances)", ["refrigerants"]),
    ("40", "part=82&subpart=G", "40 CFR Part 82 Subpart G Significant New Alternatives Policy Program", ["refrigerant alternatives"]),
    ("40", "part=61&subpart=M", "40 CFR Part 61 Subpart M National Emission Standard for Asbestos", ["asbestos"]),
    ("40", "part=63&subpart=JJJJJJ", "40 CFR Part 63 Subpart JJJJJJ Area Source Boilers", ["boilers", "boiler tune-up"]),
    ("40", "part=63&subpart=DDDDD", "40 CFR Part 63 Subpart DDDDD Major Source Boilers and Process Heaters", ["boilers"]),
    ("40", "part=63&subpart=ZZZZ", "40 CFR Part 63 Subpart ZZZZ Stationary Reciprocating Internal Combustion Engines", ["emergency generators"]),
    ("40", "part=60&subpart=Dc", "40 CFR Part 60 Subpart Dc Small Industrial-Commercial-Institutional Steam Generating Units", ["boilers"]),
    ("40", "part=60&subpart=IIII", "40 CFR Part 60 Subpart IIII Stationary Compression Ignition Engines", ["emergency generators"]),
    ("40", "part=60&subpart=JJJJ", "40 CFR Part 60 Subpart JJJJ Stationary Spark Ignition Engines", ["generators"]),
    ("40", "part=112", "40 CFR Part 112 Oil Pollution Prevention (SPCC)", ["fuel oil storage", "SPCC"]),
    ("40", "part=280", "40 CFR Part 280 Underground Storage Tanks", ["underground storage tanks"]),
    ("40", "part=273", "40 CFR Part 273 Universal Waste (lamps, batteries, mercury equipment)", ["universal waste", "lamps", "batteries"]),
    ("40", "part=262", "40 CFR Part 262 Hazardous Waste Generators", ["hazardous waste"]),
    ("40", "part=745&subpart=E", "40 CFR Part 745 Subpart E Lead-Based Paint Renovation, Repair and Painting", ["lead paint"]),
    ("40", "part=761&subpart=B", "40 CFR Part 761 Subpart B PCBs: Manufacturing, Processing, Distribution and Use", ["PCB transformers"]),
    ("40", "part=141&subpart=I", "40 CFR Part 141 Subpart I Control of Lead and Copper (drinking water)", ["drinking water"]),
    ("40", "part=370", "40 CFR Part 370 Hazardous Chemical Reporting: Community Right-to-Know", ["chemical inventory reporting"]),
    ("10", "part=433", "10 CFR Part 433 Energy Efficiency Standards for New Federal Commercial and Multi-Family High-Rise Buildings", ["energy standards"]),
    ("10", "part=436", "10 CFR Part 436 Federal Energy Management and Planning Programs (life-cycle cost, ESPC)", ["life-cycle cost", "ESPC"]),
    ("10", "part=431&subpart=B", "10 CFR Part 431 Subpart B Electric Motors", ["motor efficiency"]),
    ("10", "part=431&subpart=E", "10 CFR Part 431 Subpart E Commercial Packaged Boilers", ["boiler efficiency"]),
    ("10", "part=431&subpart=F", "10 CFR Part 431 Subpart F Commercial Air Conditioners and Heat Pumps", ["HVAC equipment efficiency"]),
    ("10", "part=431&subpart=Y", "10 CFR Part 431 Subpart Y Pumps", ["pump efficiency"]),
    ("41", "part=102-74", "41 CFR Part 102-74 Facility Management (federal buildings)", ["facility management"]),
    ("41", "part=102-80", "41 CFR Part 102-80 Safety and Environmental Management (federal buildings)", ["safety", "environment"]),
    ("41", "part=102-76", "41 CFR Part 102-76 Design and Construction (federal buildings)", ["design and construction"]),
]


def discover_ecfr():
    r = F.get("https://www.ecfr.gov/api/versioner/v1/titles.json")
    dates = {str(t["number"]): t["up_to_date_as_of"] for t in r.json()["titles"]}
    docs = []
    for t, q, title, topics in ECFR:
        u = f"https://www.ecfr.gov/api/versioner/v1/full/{dates[t]}/title-{t}.xml?{q}"
        docs.append(Doc(f"{GROUP}/ecfr_{slug(t + '_' + q.replace('part=', 'p').replace('subpart=', 'sub').replace('section=', 's'))}",
                        "ecfr", title, u, "Office of the Federal Register / GPO (eCFR)", kind="ecfr", authorship="law",
                        date=dates[t], topics=topics, landing=f"https://www.ecfr.gov/current/title-{t}"))
    return save_catalog("ecfr", docs)


# ============================================================================= NIST technical series (via OpenAlex)
# NIST reports carry DOIs with prefix 10.6028; OpenAlex is used as the search index, the PDF comes from nvlpubs.nist.gov.
NIST_QUERIES = [
    "HVAC", "building automation", "fault detection diagnostics", "indoor air quality", "ventilation building",
    "commissioning building", "building energy", "heat pump", "chiller", "BACnet", "building controls",
    "air conditioning", "refrigerant", "boiler", "building envelope airtightness", "contaminant transport building",
    "industrial control systems security", "operational technology security", "smart grid building", "fire alarm",
    "sprinkler", "smoke control", "life-cycle cost building", "building commissioning", "lighting controls",
    "water heater", "legionella", "community resilience buildings", "building economics", "net-zero energy",
    "emergency power", "elevator", "building information", "metering", "air filtration", "humidity building",
]


def discover_nist():
    rows, seen = [], set()
    for q in NIST_QUERIES:
        cursor, pages = "*", 0
        while cursor and pages < 3:
            r = F.get("https://api.openalex.org/works", params={
                "filter": f"doi_starts_with:10.6028,title_and_abstract.search:{q}", "per-page": 200, "cursor": cursor,
                "select": "id,doi,title,publication_year,type,open_access"})
            if r.status_code != 200:
                log_status(f"{GROUP}/<nist>", "openalex_error", f"{q}: {r.status_code} {r.text[:200]}")
                break
            j = r.json()
            for w in j["results"]:
                if w.get("doi") and w["doi"] not in seen:
                    seen.add(w["doi"])
                    rows.append(w | {"query": q})
            cursor, pages = j["meta"].get("next_cursor"), pages + 1
            if len(j["results"]) < 200:
                break
        print(f"[nist] '{q}': {len(rows)} unique so far", flush=True)
    save_api("nist", rows)
    return catalog_nist()


NIST_OUT = re.compile(r"800-53|800-171|privacy|cryptograph|proceedings|annual report|bibliograph|publications? of the|directory|catalog|abstracts|"
                      r"journal of research|technical news|newsletter|program (plan|summary)|index of", re.I)


NIST_KEEP = re.compile(
    r"hvac|heating|cooling|air.condition|ventilat|indoor air|building|boiler|chiller|heat pump|refriger|controls?\b|"
    r"bacnet|commission|fault|energy|lighting|sprinkler|fire (alarm|protection|safety)|smoke|elevator|life.cycle|"
    r"water heat|legionella|filtration|humidity|thermal comfort|contam|cyber|industrial control|"
    r"operational technology|resilien|envelope|airtight|insulation|window|thermostat|duct|plumbing|submeter|"
    r"facilit|maintenance|economic|occupan|air (flow|quality|clean|leak)|smart grid|demand response|"
    r"photovoltaic|solar|emergency|egress|evacuat", re.I)


def catalog_nist():
    docs = []
    for line in open(os.path.join(RAW, "api", "nist.jsonl")):
        w = json.loads(line)
        doi = w["doi"].replace("https://doi.org/", "").lower()
        title = re.sub(r"\s+", " ", w.get("title") or "").strip()
        screen = "keep"
        if not title:
            screen = "out:no title"
        elif NIST_OUT.search(title):
            screen = "out:proceedings, bibliography or administrative report"
        elif re.match(r"10\.6028/(jres|bulletin|nbs\.lcirc|nbs\.circ|nbs\.cs|nist\.nsrds|nbs\.mono)", doi):
            screen = "out:journal article, circular or reference-data series (search-term noise)"
        elif str(w.get("publication_year") or "0") < "1970":
            screen = "out:published before 1970"
        elif not NIST_KEEP.search(title):
            screen = "out:title names no building system or operations topic"
        gcr = ".gcr." in doi
        docs.append(Doc(f"{GROUP}/nist_{slug(doi.split('/', 1)[1])}", "nist", title, "https://doi.org/" + doi,
                        "National Institute of Standards and Technology", date=str(w.get("publication_year") or ""),
                        authorship="contractor" if gcr else "fed", topics=[title, w["query"]], screen=screen,
                        landing="https://doi.org/" + doi,
                        notes="NIST Grant/Contractor Report (not a NIST staff work)" if gcr else "",
                        meta=dict(query=w["query"], openalex=w["id"], type=w.get("type"))))
    return save_catalog("nist", docs)


# ============================================================================= FEMA building science library
FEMA_LIST = "https://www.fema.gov/emergency-managers/risk-management/building-science/publications"
FEMA_KEEP = re.compile(r"utilit|critical facilit|hospital|school|emergency power|generator|nonstructural|safe room|"
                       r"existing building|facilit|building systems|mechanical|electrical|hvac|elevator|power outage|"
                       r"high.?rise|commercial|flood.?proof|continuity|shelter|wildfire|recovery advisor|"
                       r"risk management series|non.?residential|building safety evaluation|public building", re.I)
FEMA_OUT = re.compile(r"nehrp|provisions|homeowner|home ?builder|coastal construction|manufactured hom|"
                      r"wood.?frame|masonry|steel moment|building codes?|hazus|substantial damage|"
                      r"elevation certificate|one and two family|dwelling|seismic design|design examples|"
                      r"infographic|poster|flyer|request form|huracan|region \d|fact sheet \d{4}|at home|"
                      r"earthquake resistant design|adoption", re.I)


def discover_fema():
    from bs4 import BeautifulSoup
    rows, seen, page = [], set(), 0
    while page < 60:
        u = FEMA_LIST + f"?page={page}"
        html = fed.get_html(u)
        if not html:
            break
        s = BeautifulSoup(html, "lxml")
        new = 0
        for a in s.find_all("a", href=re.compile(r"/sites/default/files/.+\.pdf", re.I)):
            href = urljoin(u, a["href"])
            if href in seen:
                continue
            seen.add(href)
            new += 1
            box, title, desc = a, "", ""
            for _ in range(8):
                box = box.parent
                if box is None:
                    break
                h = box.find(["h2", "h3", "h4", "h5"])
                if h and h.get_text(strip=True):
                    title = h.get_text(" ", strip=True)
                    p = box.find("p")
                    desc = p.get_text(" ", strip=True)[:500] if p else ""
                    break
            rows.append(dict(url=href, title=title or unquote(href.rsplit("/", 1)[-1]), description=desc, page=page))
        print(f"[fema] page {page}: {new} new files", flush=True)
        if not new:
            break
        page += 1
    save_api("fema", rows)
    return catalog_fema()


def catalog_fema():
    docs = []
    for line in open(os.path.join(RAW, "api", "fema.jsonl")):
        r = json.loads(line)
        t = re.sub(r"[-_.]+", " ", r["title"] + " " + r["description"][:200])
        screen = "keep" if (FEMA_KEEP.search(t) and not FEMA_OUT.search(t)) else \
            "out:not about existing facilities or building systems (structural/residential design, outreach material)"
        docs.append(Doc(f"{GROUP}/fema_{slug(unquote(r['url'].rsplit('/', 1)[-1])[:-4])}", "fema", r["title"], r["url"],
                        "Federal Emergency Management Agency", topics=[r["title"]], screen=screen, landing=FEMA_LIST,
                        meta=dict(description=r["description"])))
    return save_catalog("fema", docs)


# ============================================================================= VA Technical Information Library
# The library's index is now a JavaScript application, so file addresses are taken from the Internet Archive's
# index of cfm.va.gov/til/ (CDX API) and each file is then requested from the VA server itself.
VA_KEEP_SEC = {"dmanual": "design manual", "cx-rcx": "commissioning manual", "commissioning": "commissioning manual",
               "inspmanual": "inspection manual", "studies": "study", "sustain": "sustainable design",
               "dalert": "design alert", "salert": "standards alert", "telecom": "telecom/data centre standard",
               "etc": "other criteria", "fire": "fire and safety"}
VA_OUT_NAME = re.compile(r"summ\d?\.pdf$|idx\.pdf$|index[^/]*\.pdf$|\?|dmst|dmstruct|dmsite|dmparking|dmsignage|dmcost|"
                         r"dmcpm|dmid|dmar|dmasb|bubblediag|guideplates|projrmcontents|-pfd\.pdf|barrfree|adaag|"
                         r"mou|memo|charter|dmat", re.I)


def discover_va():
    r = F.get("http://web.archive.org/cdx/search/cdx", params={
        "url": "cfm.va.gov/til/*", "filter": ["mimetype:application/pdf", "statuscode:200"], "collapse": "urlkey",
        "fl": "original,timestamp", "output": "json", "limit": 20000})
    rows = [dict(original=o, timestamp=t) for o, t in r.json()[1:]]
    save_api("va", rows)
    docs, seen = [], set()
    for x in rows:
        m = re.search(r"/til/([^/]+)/([^/]+\.pdf.*)$", x["original"], re.I)
        if not m:
            continue
        sec, name = m.group(1).lower(), m.group(2)
        key = (sec, name.lower())
        if key in seen:
            continue
        seen.add(key)
        if sec not in VA_KEEP_SEC:
            screen = f"out:VA section {sec} (drawings, space/equipment lists, specification summaries)"
        elif VA_OUT_NAME.search(name):
            screen = "out:summary/index sheet or outside building operations"
        else:
            screen = "keep"
        docs.append(Doc(f"{GROUP}/va_{slug(sec + '_' + name[:-4])}", "va_til", f"VA {VA_KEEP_SEC.get(sec, sec)}: {name[:-4]}",
                        f"https://www.cfm.va.gov/til/{m.group(1)}/{name}", "U.S. Department of Veterans Affairs",
                        date=x["timestamp"][:4], screen=screen, landing="https://www.cfm.va.gov/til/",
                        notes="title to be refined from the PDF", meta=dict(section=sec, wayback=x["timestamp"])))
    return save_catalog("va", docs)


# ============================================================================= FEMP (energy.gov) and fixed lists
FEMP_START = "https://www.energy.gov/femp/federal-energy-management-program"


def discover_femp(cap=450):
    """Breadth-first crawl of the FEMP section of energy.gov; every linked PDF on energy.gov becomes a candidate."""
    seen, queue, pdfs = set(), [FEMP_START, "https://www.energy.gov/femp/operations-and-maintenance-federal-facilities",
                                "https://www.energy.gov/femp/federal-energy-management-tools-and-resources"], {}
    while queue and len(seen) < cap:
        u = queue.pop(0)
        if u in seen:
            continue
        seen.add(u)
        try:
            html = fed.get_html(u)
        except Exception as e:
            log_status(f"{GROUP}/<femp>", "page_error", f"{u}: {e!r}"[:300])
            continue
        if not html:
            continue
        tm = re.search(r"<title>([^<]+)</title>", html)
        ptitle = re.sub(r"\s*\|.*$", "", tm.group(1)).strip() if tm else ""
        for h in re.findall(r'href="([^"#]+)"', html):
            v = urljoin(u, h.replace("&amp;", "&"))
            pu = urlparse(v)
            if pu.netloc not in ("www.energy.gov", "energy.gov"):
                continue
            if re.search(r"\.pdf($|\?)", pu.path, re.I):
                pdfs.setdefault(v.split("?")[0], dict(url=v.split("?")[0], page=u, page_title=ptitle))
            elif "/femp/" in pu.path and not re.search(r"\.(jpg|png|docx?|xlsx?|pptx?|zip|css|js)$", pu.path, re.I) \
                    and "/events/" not in pu.path and "?" not in v:
                v = v.rstrip("/")
                if v not in seen and v not in queue:
                    queue.append(v)
        if len(seen) % 25 == 0:
            print(f"[femp] pages {len(seen)} queue {len(queue)} pdfs {len(pdfs)}", flush=True)
    save_api("femp", list(pdfs.values()))
    return catalog_femp()


FEMP_OUT = [
    (r"fupwg|working group|open.?house|presentation|seminar|webinar|slides|agenda|workshop|summit|exchange",
     "meeting slides (often by non-federal speakers)"),
    (r"fleet|vehicle|\bev\b|charging", "vehicle fleet"),
    (r"state-impact|investment highlights|award|winner|success.?stor|newsletter|flyer|brochure|press|annual.?report|"
     r"report.?to.?congress|budget|org.?chart", "programme publicity or administrative report"),
]


def catalog_femp():
    docs = []
    for line in open(os.path.join(RAW, "api", "femp.jsonl")):
        x = json.loads(line)
        name = unquote(x["url"].rsplit("/", 1)[-1])[:-4]
        t = name + " " + x["page_title"]
        screen = next(("out:" + why for rx, why in FEMP_OUT if re.search(rx, t, re.I)), "keep")
        docs.append(Doc(f"{GROUP}/femp_{slug(name)}", "femp", x["page_title"] or name, x["url"],
                        "U.S. DOE Federal Energy Management Program", topics=[x["page_title"], name], screen=screen,
                        landing=x["page"], notes="title is that of the linking page; refine from the PDF"))
    return save_catalog("femp", docs)


FIXED = [  # (source, slug, title, url, publisher, topics)
    ("gsa", "p100_2024", "GSA P100 Facilities Standards for the Public Buildings Service (2024)",
     "https://www.gsa.gov/system/files/P100%202024%20Final%2010012024.pdf", "U.S. General Services Administration",
     ["facilities standards", "HVAC", "commissioning"]),
    ("gsa", "core_building_standards_2026", "GSA PBS Core Building Standards (2026)",
     "https://www.gsa.gov/system/files/2026%20PBS%20Core%20Building%20Standards%20%28CBS%29%20with%20memorandum_0_0.pdf",
     "U.S. General Services Administration", ["facilities standards"]),
    ("cdc_niosh", "cdc_environmental_infection_control", "CDC Guidelines for Environmental Infection Control in Health-Care Facilities",
     "https://www.cdc.gov/infection-control/media/pdfs/Guideline-Environmental-H.pdf",
     "Centers for Disease Control and Prevention", ["ventilation", "water systems", "Legionella", "health-care facilities"]),
    ("cdc_niosh", "niosh_2003_136", "NIOSH 2003-136 Guidance for Filtration and Air-Cleaning Systems to Protect Building Environments",
     "https://www.cdc.gov/niosh/docs/2003-136/pdfs/2003-136.pdf", "National Institute for Occupational Safety and Health",
     ["air filtration", "HVAC"]),
    ("cdc_niosh", "niosh_2002_139", "NIOSH 2002-139 Guidance for Protecting Building Environments from Airborne Chemical, Biological, or Radiological Attacks",
     "https://www.cdc.gov/niosh/docs/2002-139/pdfs/2002-139.pdf", "National Institute for Occupational Safety and Health",
     ["HVAC", "emergency"]),
]


def discover_fixed():
    docs = []
    for src, sl, title, url, pub, topics in FIXED:
        ok = fed.probe(url)
        if not ok:
            log_status(f"{GROUP}/{sl}", "blocked_or_missing", url)
        docs.append(Doc(f"{GROUP}/{sl}", src, title, url, pub, topics=topics,
                        screen="keep" if ok else "out:not reachable with the project crawler"))
    return save_catalog("fixed", docs)


# Hosts that refused the identified crawler or forbid AI crawlers; recorded so the paper can report them.
NOT_COLLECTED = [
    ("osha.gov", "HTTP 403 to the project crawler (also to robots.txt)", "OSHA Technical Manual, publications"),
    ("static.e-publishing.af.mil", "HTTP 403 to the project crawler", "Air Force 32-series manuals"),
    ("www.publications.usace.army.mil", "HTTP 403 to the project crawler (also to robots.txt)", "USACE engineer manuals"),
    ("erdc-library.erdc.dren.mil", "robots.txt disallows AI crawlers by name (ClaudeBot, GPTBot, CCBot, ...) and "
     "offline downloaders; not crawled out of respect for that policy", "ERDC/CERL technical reports"),
    ("apps.dtic.mil", "site under maintenance on 2026-12-03", "DTIC Distribution A technical reports"),
    ("vatilms.va.gov", "JavaScript application whose data routes need an application key; not used", "VA TIL index"),
    ("www.energystar.gov", "robots.txt disallows ClaudeBot for the whole site and /buildings/tools-and-resources for "
     "all crawlers; this collection is run by a Claude agent, so the site is left alone", "ENERGY STAR buildings guidance"),
    ("sftool.gov", "retired: redirects to gsa.gov; content moved to a NIBS (copyright) guide", "GSA SFTool"),
]


# ============================================================================= CDC / NIOSH guidance pages (HTML)
def crawl_html(source, host, starts, prefixes, publisher, cap=250):
    """Breadth-first crawl limited to path prefixes on one host; pages are saved as they are read."""
    seen, queue, docs = set(), list(starts), []
    while queue and len(seen) < cap:
        u = queue.pop(0)
        if u in seen:
            continue
        seen.add(u)
        if not allowed(u):
            log_status(f"{GROUP}/<{source}>", "robots_disallowed", u)
            continue
        try:
            r = F.get(u)
        except Exception as e:
            log_status(f"{GROUP}/<{source}>", "page_error", f"{u}: {e!r}"[:300])
            continue
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            continue
        html = r.text
        path = urlparse(u).path
        stem = re.sub(r"(/index)?\.html?$", "", path)
        d = Doc(f"{GROUP}/{source}_{slug(stem)}", source, "", u, publisher, kind="html", landing=u)
        os.makedirs(os.path.dirname(local_path(d)), exist_ok=True)
        with open(local_path(d), "w", encoding="utf-8") as f:
            f.write(html)
        tm = re.search(r"<title>([^<]+)</title>", html)
        d.title = re.sub(r"\s*\|.*$", "", tm.group(1)).strip() if tm else path
        d.topics = [d.title]
        docs.append(d)
        for h in re.findall(r'href="([^"#?]+)"', html):
            v = urljoin(u, h)
            pv = urlparse(v)
            if pv.netloc != host or not any(pv.path.startswith(px) for px in prefixes):
                continue
            if re.search(r"\.pdf$", pv.path, re.I):
                pd = Doc(f"{GROUP}/{source}_{slug(unquote(pv.path.rsplit('/', 1)[-1])[:-4])}", source,
                         unquote(pv.path.rsplit("/", 1)[-1])[:-4], v, publisher, landing=u,
                         notes="title is the file name; refine from the PDF")
                if all(x.rid != pd.rid for x in docs):
                    docs.append(pd)
            elif re.search(r"\.html?$|/$", pv.path) and "/es/" not in pv.path and "/spanish/" not in pv.path:
                if v not in seen and v not in queue:
                    queue.append(v)
    return docs


def discover_cdc():
    docs = crawl_html("cdc_niosh", "www.cdc.gov",
                      ["https://www.cdc.gov/control-legionella/site.html", "https://www.cdc.gov/niosh/ventilation/site.html",
                       "https://www.cdc.gov/mold-health/site.html", "https://www.cdc.gov/niosh/mold/site.html",
                       "https://www.cdc.gov/niosh/heat-stress/site.html", "https://www.cdc.gov/niosh/noise/site.html"],
                      ["/control-legionella/", "/niosh/ventilation/", "/mold-health/", "/niosh/mold/", "/niosh/heat-stress/",
                       "/niosh/noise/", "/niosh/docs/"],
                      "Centers for Disease Control and Prevention / NIOSH")
    for d in docs:
        if d.title == "Site Index":
            d.screen = "out:site index page"
        elif re.search(r"_esp_|spanish|_es_508|-sp\b", d.url, re.I):
            d.screen = "out:Spanish edition of a kept document"
    return save_catalog("cdc", docs)


# ============================================================================= registry

DISCOVER = {"wbdg": discover_wbdg, "ecfr": discover_ecfr, "nist": discover_nist, "fema": discover_fema,
            "va": discover_va, "femp": discover_femp, "fixed": discover_fixed, "cdc": discover_cdc}


def catalog_sources():
    d = os.path.join(RAW, "catalog")
    return sorted(f[:-6] for f in os.listdir(d) if f.endswith(".jsonl")) if os.path.isdir(d) else []


# ============================================================================= download

def fetcher_for(url):
    return SLOW if "erdc-library" in url else F


def download(source):
    docs = [d for d in load_catalog(source) if d.screen == "keep"]
    n_ok = n_fail = n_have = 0
    for k, d in enumerate(docs):
        p = local_path(d)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            n_have += 1
            continue
        if not d.url or not allowed(d.url):
            log_status(d.rid, "robots_disallowed" if d.url else "no_url", d.url)
            n_fail += 1
            continue
        try:
            res = fetcher_for(d.url).download(d.url, p)
        except Exception as e:
            res = None
            log_status(d.rid, "download_error", repr(e)[:300])
        if res is None and d.meta.get("wayback"):          # file gone from the agency server: archived copy
            wb = f"https://web.archive.org/web/{d.meta['wayback']}id_/{d.url}"
            try:
                res = F.download(wb, p)
            except Exception as e:
                log_status(d.rid, "download_error", repr(e)[:300])
            if res is not None:
                log_status(d.rid, "from_wayback", wb)
        if res is None:
            log_status(d.rid, "http_error", d.url)
            n_fail += 1
            continue
        if d.kind == "pdf":
            with open(p, "rb") as fh:
                head = fh.read(1024)
            if b"%PDF-" not in head:
                os.remove(p)
                log_status(d.rid, "not_pdf", d.url)
                n_fail += 1
                continue
        n_ok += 1
        if n_ok % 25 == 0 or res["bytes"] > 5e7:
            print(f"[dl] {source} {k + 1}/{len(docs)} ok {n_ok} fail {n_fail}  last {d.rid} {res['bytes'] / 1e6:.1f} MB",
                  flush=True)
    print(f"[dl-done] {source}: {n_have} already present, {n_ok} downloaded, {n_fail} failed, of {len(docs)}", flush=True)


# ============================================================================= extract

def ex_path(d):
    return os.path.join(RAW, "extract", d.rid.split("/", 1)[1] + ".json")


def extract_one(args):
    kind, path, out = args
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(path):
        return out
    r = fed.extract((kind, path))
    tmp = out + f".{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(r, f, ensure_ascii=False)
    os.replace(tmp, out)
    return out


AGENCY_POLICY = [   # used only in the evidence text of tier-B records
    (r"nist", "NIST: staff works are subject to 17 USC 105"),
    (r"cdc|niosh", "CDC: most material is not subject to copyright, with contractor/third-party exceptions"),
    (r"epa", "EPA policy: content generally public domain, individual documents may differ"),
    (r"nasa", "NASA material is generally not copyrighted"),
    (r"va_|veterans", "VA-authored work (17 USC 105)"),
    (r"gsa", "GSA-authored work (17 USC 105)"),
    (r"fema|dhs", "FEMA/DHS work (17 USC 105); contractor-prepared editions may hold third-party figures"),
]


CONTRACTOR = re.compile(r"contract\s+(no\.?\s*)?DE-AC\d\d|national laboratory|battelle|alliance for sustainable energy|"
                        r"ut-battelle|regents of the university of california|prepared (by|for)[^.]{0,80}"
                        r"(inc\.|llc|corporation|associates|university)", re.I)


def license_for(d, ex):
    """In-document statement first (v1 rule); otherwise the front-matter review in licence_rules.py."""
    import licence_rules
    q = ex.get("lic_quote")
    if d.authorship == "law":
        return ("A", "PD-USGov", "US federal regulation text (eCFR); federal works and edicts of government are not "
                                 "subject to copyright (17 U.S.C. 105).", "law")
    if licence_rules.NOT_FEDERAL.search(d.publisher):
        return ("C", "copyright-third-party", f"Publisher '{d.publisher}' is not a US federal agency.", "not federal")
    if q and d.authorship != "contractor":
        return ("A", "PD-USGov", f"p.{q[0]}: \"{q[1]}\"", "statement in document")
    tier, lic, ev, basis = licence_rules.review(d.source, d.publisher, d.title, ex.get("text", ""),
                                                ex.get("dropped_copyright"), d.authorship == "contractor")
    if q:
        ev += f" Document text p.{q[0]}: \"{q[1]}\""
    return (tier, lic, ev, basis)


LANG_FILE = re.compile(r"arabic|chamorro|chinese|chuukese|french|creole|japanese|korean|marshallese|samoan|tagalog|"
                       r"tongan|vietnamese|spanish|portuguese|russian|somali|_esp_|_sp_", re.I)


def non_english(d, text):
    sample = text[:4000]
    letters = sum(c.isalpha() for c in sample)
    ascii_letters = sum(c.isascii() and c.isalpha() for c in sample)
    return (letters > 200 and ascii_letters / letters < 0.7) or bool(LANG_FILE.search(d.url.rsplit("/", 1)[-1]))


def extract_all(workers):
    os.makedirs(os.path.join(RAW, "extract"), exist_ok=True)
    docs = [d for s in catalog_sources() for d in load_catalog(s) if d.screen == "keep"]
    have = [d for d in docs if os.path.exists(local_path(d)) and os.path.getsize(local_path(d)) > 0]
    print(f"[extract] {len(have)} files of {len(docs)} kept catalogue entries", flush=True)
    with ProcessPoolExecutor(workers) as ex:
        outs = list(ex.map(extract_one, [(d.kind, local_path(d), ex_path(d)) for d in have], chunksize=1))
    # documents already in the v1 federal group are not repeated
    seen_hash = {}
    v1 = os.path.join(ROOT, "raw", "federal", "manifest.jsonl")
    if os.path.exists(v1):
        for l in open(v1):
            r = json.loads(l)
            seen_hash[r["sha256"]] = r["id"]
    done_status = set()
    if os.path.exists(STATUS):
        done_status = {(json.loads(l)["id"], json.loads(l)["status"]) for l in open(STATUS)}

    def note(rid, status, detail=""):
        if (rid, status) not in done_status:
            log_status(rid, status, detail)

    man_path = os.path.join(RAW, "manifest.jsonl")
    if os.path.exists(man_path):
        os.remove(man_path)                      # rebuilt in full on every extract run
    man = Manifest(GROUP)
    n = chars = 0
    tiers = collections.Counter()
    tmp = os.path.join(ROOT, "text", GROUP + ".jsonl.tmp")
    with open(tmp, "w") as fout:
        for d, o in zip(have, outs):
            ex_ = json.load(open(o))
            if "error" in ex_:
                note(d.rid, "extract_error", ex_["error"][:300])
                continue
            if len(ex_["text"]) < 500:
                note(d.rid, "too_little_text", f"{len(ex_['text'])} chars")
                continue
            if non_english(d, ex_["text"]):
                note(d.rid, "non_english", d.url)
                continue
            p = local_path(d)
            h = sha256_file(p)
            if h in seen_hash:
                note(d.rid, "duplicate", seen_hash[h])
                continue
            seen_hash[h] = d.rid
            title = d.title or ex_.get("title") or ex_.get("meta_title") or d.rid
            notes = [d.notes] if d.notes else []
            if ex_.get("ocr"):
                notes.append("text from OCR (scanned PDF, RapidOCR, conf >= 0.6)")
            if ex_["dropped_copyright"]:
                notes.append("dropped pages (copyright flags): " +
                             "; ".join(f"p{k}: {s}" for k, s in ex_["dropped_copyright"]))
            if ex_["dropped_toc"] or ex_["dropped_index"]:
                notes.append(f"dropped TOC pages {len(ex_['dropped_toc'])}, index pages {len(ex_['dropped_index'])}")
            tier, lic, ev, basis = license_for(d, ex_)
            if tier == "C":
                note(d.rid, "excluded_not_federal", ev[:200])
                continue
            notes.append("licence basis: " + basis)
            tax = fed.taxonomy(d, title)
            man.add(Record(id=d.rid, group=GROUP, title=title, url=d.url, publisher=d.publisher, license=lic, tier=tier,
                           license_evidence=ev, path=os.path.relpath(p, ROOT), sha256=h, bytes=os.path.getsize(p),
                           fmt={"ecfr": "xml"}.get(d.kind, d.kind), date=d.date, topics=d.topics, taxonomy=tax,
                           notes=" | ".join(notes)))
            fout.write(json.dumps(dict(
                id=d.rid, title=title, url=d.url, landing=d.landing, license=lic, tier=tier, publisher=d.publisher,
                date=d.date, source=d.source, license_evidence=ev, licence_basis=basis, n_pages=ex_["n_pages"],
                pages_kept=ex_["pages_kept"],
                n_dropped_copyright=len(ex_["dropped_copyright"]),
                n_dropped_toc_index=len(ex_["dropped_toc"]) + len(ex_["dropped_index"]),
                notes=" | ".join(notes), taxonomy=tax, text=ex_["text"], n_chars=len(ex_["text"])),
                ensure_ascii=False) + "\n")
            n += 1
            chars += len(ex_["text"])
            tiers[tier] += 1
    os.replace(tmp, os.path.join(ROOT, "text", GROUP + ".jsonl"))
    print(f"[done] {n} records, {chars / 1e6:.1f}M chars (~{chars / 4e6:.1f}M tokens), tiers {dict(tiers)}", flush=True)


def stats():
    for s in catalog_sources():
        docs = load_catalog(s)
        keep = [d for d in docs if d.screen == "keep"]
        have = [d for d in keep if os.path.exists(local_path(d))]
        size = sum(os.path.getsize(local_path(d)) for d in have)
        print(f"{s:12s} listed {len(docs):5d}  kept {len(keep):5d}  downloaded {len(have):5d}  {size / 1e9:.2f} GB")
        for k, v in collections.Counter(d.screen for d in docs if d.screen != "keep").most_common(8):
            print(f"             {v:5d}  {k}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["discover", "catalog", "download", "run", "extract", "stats"])
    ap.add_argument("sources", nargs="?", default="")
    ap.add_argument("--workers", type=int, default=40)
    a = ap.parse_args()
    os.makedirs(FILES, exist_ok=True)
    srcs = [s for s in a.sources.split(",") if s]
    if a.cmd in ("discover", "run"):
        for s in srcs:
            try:
                DISCOVER[s]()
            except Exception as e:
                log_status(f"{GROUP}/<{s}>", "discover_error", repr(e)[:400])
                print(f"[discover-error] {s}: {e!r}", flush=True)
    if a.cmd == "catalog":
        for s in srcs:
            globals()["catalog_" + s]()
    if a.cmd in ("download", "run"):
        for s in srcs:
            download(s)
    if a.cmd == "extract":
        extract_all(a.workers)
    if a.cmd == "stats":
        stats()


if __name__ == "__main__":
    main()
