"""CHIEF collector: US federal public-domain facility / O&M publications ("federal" group).

Sources (see chief/sources/01_federal_manuals.md):
  Army TM 5-6xx, DoD UFC/UFM (current, legacy.wbdg.org index) + inactive/archived O&M UFCs,
  NAVFAC MO manuals, NASA facility guides, DOE Fundamentals Handbooks, NIST HVAC FDD (APAR) reports,
  EPA Building Air Quality + asbestos O&M, ENERGY STAR BUM + Portfolio Manager technical references,
  EPA IAQ Tools for Schools / Section 608 web pages, CDC Legionella toolkit, eCFR regulation text,
  and (tier B, research-only) DOE-lab/contractor documents (FEMP O&M guide, AMO sourcebooks).

Tier rule: A only when the document text itself carries a public-release / not-subject-to-copyright /
US-government-work statement (quote stored in license_evidence). Federal documents without such a
statement are tier B ("PD-USGov-unverified"); contractor-authored lab documents are tier B
("unspecified-USG-funded"). eCFR regulation text is A (edicts of government).

Pages that flag third-party copyrighted material are dropped and logged in notes.

Usage:  python federal.py [--only SOURCE[,SOURCE]] [--no-download] [--workers N]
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
import urllib.robotparser
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import urljoin, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, Fetcher, Manifest, Record, write_text  # noqa: E402

GROUP = "federal"
RAW = os.path.join(ROOT, "raw", GROUP)
FILES = os.path.join(RAW, "files")
STATUS = os.path.join(RAW, "status.jsonl")
WBDG = "https://www.wbdg.org"
LEGACY = "https://legacy.wbdg.org"

# ----------------------------------------------------------------------------- polite fetching

F = Fetcher(delay=1.2, timeout=120)
_ROBOTS: dict = {}


def allowed(url):
    host = urlparse(url).scheme + "://" + urlparse(url).netloc
    if host not in _ROBOTS:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = F.get(host + "/robots.txt", tries=2)
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        except Exception:
            rp.parse([])
        _ROBOTS[host] = rp
    return _ROBOTS[host].can_fetch(F.s.headers["User-Agent"], url)


def probe(url):
    """True if url serves a real (non-error) file. S3 'missing' answers are 403/404 with tiny bodies."""
    if not allowed(url):
        return False
    try:
        r = F.get(url, stream=True, tries=2)
        ok = r.status_code == 200 and "html" not in r.headers.get("content-type", "")
        r.close()
        return ok
    except Exception:
        return False


def get_html(url):
    if not allowed(url):
        return None
    r = F.get(url)
    return r.text if r.status_code == 200 else None


# ----------------------------------------------------------------------------- item catalogue

@dataclasses.dataclass
class Item:
    rid: str
    source: str
    title: str
    url: str
    publisher: str
    kind: str = "pdf"          # pdf | html | ecfr
    authorship: str = "fed"    # fed | contractor | law
    date: str = ""
    topics: list = dataclasses.field(default_factory=list)
    notes: str = ""


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:80]


def legacy_table(path):
    """Parse a legacy.wbdg.org index table -> list of (title, date, pdf_url)."""
    from bs4 import BeautifulSoup
    html = get_html(LEGACY + path)
    out = []
    if not html:
        return out
    s = BeautifulSoup(html, "lxml")
    for tr in s.find_all("tr"):
        tds = tr.find_all("td")
        pdfs = [a["href"] for a in tr.find_all("a", href=True) if a["href"].lower().endswith(".pdf")]
        if not tds or not pdfs:
            continue
        title = tds[0].get_text(" ", strip=True)
        date = tds[1].get_text(strip=True) if len(tds) > 1 else ""
        m = re.match(r"(\d\d)/(\d\d)/(\d{4})", date)
        date = f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else date
        out.append((title, date, urljoin(WBDG, pdfs[0].replace("//", "/"))))
    return out


# Current UFC/FC/UFM numbers relevant to building operations
UFC_KEEP = [
    "1-200-02", "3-110-03", "3-401-01", "3-401-02N", "3-410-01", "3-410-02", "3-410-04", "3-420-01",
    "3-420-02", "3-430-05", "3-430-09", "3-430-11", "3-440-01", "3-470-01", "3-490-06", "3-501-01",
    "3-520-01", "3-520-02", "3-520-05", "3-530-01", "3-540-01", "3-550-01", "3-550-04", "3-575-01",
    "3-600-01", "3-601-02", "4-010-06", "4-021-01",
    # UFM O&M series
    "3-230-02", "3-230-13", "3-240-03", "3-460-03", "3-540-07", "3-550-07", "3-560-01", "3-570-06",
]


def items_ufc():
    out = []
    for title, date, url in legacy_table("/dod/ufc"):
        m = re.match(r"(UFC|UFM|UFS|FC)\s+(\d-\d{3}-\d{2}[A-Z]*)", title)
        if not m or m.group(2) not in UFC_KEEP:
            continue
        src = "dod_ufm_om" if m.group(1) == "UFM" else "dod_ufc_current"
        out.append(Item(f"{GROUP}/{slug(m.group(1) + '_' + m.group(2))}", src, title, url, "U.S. Department of Defense",
                        date=date, topics=[title]))
    return out


# Inactive / archived O&M UFCs: (number-slug, title guess); file names probed under INACTIVE/ and ARCHIVES/
UFC_INACTIVE = [
    ("ufc_3_410_05n", "UFC 3-410-05N Heating Systems Operation and Maintenance", ["2004", "2003", "2005"]),
    ("ufc_3_410_06n", "UFC 3-410-06N Operation and Maintenance: Central Heating Plants", ["2004", "2003", "2005"]),
    ("ufc_3_430_07", "UFC 3-430-07 O&M: Inspection and Certification of Boilers and Unfired Pressure Vessels",
     ["2003_c5", "2003_c4", "2003"]),
    ("ufc_3_430_08n", "UFC 3-430-08N Central Heating Plants", ["2004", "2003", "2005"]),
    ("ufc_3_430_02fa", "UFC 3-430-02FA Central Steam Boiler Plants", ["2003_c1", "2003"]),
    ("ufc_3_430_04fa", "UFC 3-430-04FA (heating plant O&M)", ["2003"]),
    ("ufc_3_430_01fa", "UFC 3-430-01FA Heating and Cooling Distribution Systems", ["2003", "2003_c1"]),
    ("ufc_3_410_03fa", "UFC 3-410-03FA Heating, Ventilating, and Air Conditioning of Hazardous Locations",
     ["2003_c1", "2003"]),
    ("ufc_3_540_04n", "UFC 3-540-04N Diesel Electric Generating Plants", ["2004", "2003"]),
    ("ufc_3_550_03n", "UFC 3-550-03N Power Distribution Systems", ["2004", "2003"]),
    ("ufc_3_560_01", "UFC 3-560-01 Electrical Safety, O&M (2017, superseded by UFM 3-560-01)", ["2017_c2", "2017_c1"]),
    ("ufc_3_560_10n", "UFC 3-560-10N Safety of Electrical Transmission and Distribution Systems", ["2004", "2005"]),
    ("ufc_3_501_03n", "UFC 3-501-03N Electrical Engineering Preliminary Considerations", ["2004"]),
    ("ufc_3_440_04n", "UFC 3-440-04N Solar Heating of Buildings and Domestic Hot Water", ["2004"]),
    ("ufc_3_430_09n", "UFC 3-430-09N Exterior Mechanical Utility Distribution", ["2004"]),
]


def items_ufc_inactive():
    out = []
    for stem, title, variants in UFC_INACTIVE:
        hit = None
        for d in ("INACTIVE", "ARCHIVES"):
            for v in variants:
                u = f"{WBDG}/FFC/DOD/UFC/{d}/{stem}_{v}.pdf"
                if probe(u):
                    hit = (u, v, d)
                    break
            if hit:
                break
        if hit:
            out.append(Item(f"{GROUP}/{stem}", "dod_ufc_inactive_om", title, hit[0], "U.S. Department of Defense",
                            date=hit[1][:4], topics=[title], notes=f"historical: {hit[2].lower()} UFC"))
        else:
            log_status(f"{GROUP}/{stem}", "not_found", f"probed INACTIVE/ARCHIVES variants {variants}")
    return out


ARMY_TM = {
    "tm_5_692_1": "TM 5-692-1 Maintenance of Mechanical and Electrical Equipment at C4ISR Facilities: Recommended Maintenance Practices",
    "tm_5_692_2": "TM 5-692-2 Maintenance of Mechanical and Electrical Equipment at C4ISR Facilities: System Design Features",
    "tm_5_693": "TM 5-693 Uninterruptible Power Supply System Selection, Installation, and Maintenance",
    "tm_5_694": "TM 5-694 Commissioning of Electrical Systems for C4ISR Facilities",
    "tm_5_697": "TM 5-697 Commissioning of Mechanical Systems for C4ISR Facilities",
    "tm_5_698_1": "TM 5-698-1 Reliability/Availability of Electrical & Mechanical Systems for C4ISR Facilities",
    "tm_5_698_2": "TM 5-698-2 Reliability-Centered Maintenance (RCM) for C4ISR Facilities",
    "tm_5_698_3": "TM 5-698-3 Reliability Primer for C4ISR Facilities",
    "tm_5_698_4": "TM 5-698-4 Failure Modes, Effects and Criticality Analyses (FMECA) for C4ISR Facilities",
    "tm_5_698_5": "TM 5-698-5 Survey of Reliability and Availability Information for Power Distribution, Power Generation and HVAC Components",
    "tm_5_698_6": "TM 5-698-6 Reliability Data Collection Manual",
    "tm_5_686": "TM 5-686 Power Transformer Maintenance and Acceptance Testing",
    "tm_5_690": "TM 5-690 Grounding and Bonding in Command, Control, Communications, Computer, Intelligence, Surveillance, and Reconnaissance (C4ISR) Facilities",
    "tm_5_682": "TM 5-682 Facilities Engineering: Electrical Facilities Safety",
    "tm_5_650": "TM 5-650 Repairs and Utilities: Central Boiler Plants",
    "tm_5_642": "TM 5-642 Small Power Plants: Operation and Maintenance",
    "tm_5_610": "TM 5-610 Preventive Maintenance for Facilities",
    "tm_5_688": "TM 5-688 Foreign Voltages and Frequencies Guide",
    "tm_5_689": "TM 5-689 (Army facilities engineering manual)",
    "tm_5_815_1": "TM 5-815-1 Air Pollution Control Systems for Boilers and Incinerators",
    "tm_5_684": "TM 5-684 Facilities Engineering: Electrical Exterior Facilities",
    "tm_5_685": "TM 5-685 Operation, Maintenance and Repair of Auxiliary Generators",
    "tm_5_683": "TM 5-683 Facilities Engineering: Electrical Interior Facilities",
    "tm_5_691": "TM 5-691 Utility Systems Design Requirements for C4ISR Facilities",
    "tm_5_811_1": "TM 5-811-1 Electric Power Supply and Distribution",
    "tm_5_813_1": "TM 5-813-1 Water Supply: Sources and General Considerations",
}
ARMY_SKIP_TOPIC = {"tm_5_688", "tm_5_689"}  # off-topic / unknown title -> keep but low priority


def items_army():
    out = []
    for stem, title in ARMY_TM.items():
        hit = None
        for u in (f"{WBDG}/FFC/ARMYCOE/COETM/{stem}.pdf", f"{WBDG}/FFC/ARMYCOE/COETM/ARCHIVES/{stem}.pdf"):
            if probe(u):
                hit = u
                break
        if hit:
            out.append(Item(f"{GROUP}/{stem}", "army_tm_5_6xx", title, hit, "U.S. Department of the Army",
                            topics=[title]))
        else:
            log_status(f"{GROUP}/{stem}", "not_found", "COETM and COETM/ARCHIVES")
    return out


MO_KEEP = {"mo201", "mo206", "mo321", "mo327", "mo405", "mo911"}


def items_navfac():
    out = []
    for title, date, url in legacy_table("/navy/mo-manuals"):
        stem = url.rsplit("/", 1)[-1][:-4].lower()
        if stem in MO_KEEP:
            url = url.replace("https://www.wbdg.org/NAVFAC/", "https://legacy.wbdg.org/NAVFAC/")   # www is a JS app shell
            out.append(Item(f"{GROUP}/navfac_{stem}", "navfac_mo_manuals", "NAVFAC " + title, url,
                            "U.S. Navy, Naval Facilities Engineering Command", date=date, topics=[title]))
    for stem, title in (("mo209", "NAVFAC MO-209 Maintenance of Steam, Hot Water and Compressed Air Distribution Systems"),
                        ("mo322_1", "NAVFAC MO-322 Inspection of Shore Facilities, Vol. 1"),
                        ("mo322_2", "NAVFAC MO-322 Inspection of Shore Facilities, Vol. 2")):
        u = f"https://legacy.wbdg.org/NAVFAC/OPER/ARCHIVES/{stem}.pdf"
        if probe(u):
            out.append(Item(f"{GROUP}/navfac_{stem}", "navfac_mo_manuals", title, u,
                            "U.S. Navy, Naval Facilities Engineering Command", topics=[title]))
        else:
            log_status(f"{GROUP}/navfac_{stem}", "not_found", u)
    return out


NASA_KEEP = ("RCMGuide", "RCBEAcceptance", "cx_guide", "POEGuidebook", "BusinessCase", "SustainablePolicy",
             "Std_10002")


def items_nasa():
    out = []
    for title, date, url in legacy_table("/nasa/guides-handbooks"):
        if any(k.lower() in url.lower() for k in NASA_KEEP):
            out.append(Item(f"{GROUP}/nasa_{slug(url.rsplit('/', 1)[-1][:-4])}", "nasa_facilities", title, url,
                            "National Aeronautics and Space Administration", date=date, topics=[title]))
    return out


DOE_HDBK = [  # (article slug, title)
    ("10111-92", "DOE-HDBK-1011/1-92 Electrical Science, Vol. 1"),
    ("10112-92", "DOE-HDBK-1011/2-92 Electrical Science, Vol. 2"),
    ("10113-92", "DOE-HDBK-1011/3-92 Electrical Science, Vol. 3"),
    ("10114-92", "DOE-HDBK-1011/4-92 Electrical Science, Vol. 4"),
    ("10121-92", "DOE-HDBK-1012/1-92 Thermodynamics, Heat Transfer, and Fluid Flow, Vol. 1"),
    ("10122-92", "DOE-HDBK-1012/2-92 Thermodynamics, Heat Transfer, and Fluid Flow, Vol. 2"),
    ("10123-92", "DOE-HDBK-1012/3-92 Thermodynamics, Heat Transfer, and Fluid Flow, Vol. 3"),
    ("10131-92", "DOE-HDBK-1013/1-92 Instrumentation and Control, Vol. 1"),
    ("10132-92", "DOE-HDBK-1013/2-92 Instrumentation and Control, Vol. 2"),
    ("10151-93", "DOE-HDBK-1015/1-93 Chemistry, Vol. 1"),
    ("10152-93", "DOE-HDBK-1015/2-93 Chemistry, Vol. 2"),
    ("10161-93", "DOE-HDBK-1016/1-93 Engineering Symbology, Prints, and Drawings, Vol. 1"),
    ("10162-93", "DOE-HDBK-1016/2-93 Engineering Symbology, Prints, and Drawings, Vol. 2"),
    ("10181-93", "DOE-HDBK-1018/1-93 Mechanical Science, Vol. 1"),
    ("10182-93", "DOE-HDBK-1018/2-93 Mechanical Science, Vol. 2"),
]


def items_doe_hdbk():
    out = []
    for s, title in DOE_HDBK:
        page = f"https://www.energy.gov/ehss/articles/doe-hdbk-{s}"
        html = get_html(page)
        m = re.search(r'href="([^"]+\.pdf)"', html or "")
        if not m:
            log_status(f"{GROUP}/doe_hdbk_{s}", "not_found", page)
            continue
        out.append(Item(f"{GROUP}/doe_hdbk_{s.replace('-', '_')}", "doe_fundamentals_hdbk", "DOE Fundamentals Handbook: " + title,
                        urljoin(page, m.group(1)), "U.S. Department of Energy", date="19" + s[-2:],
                        topics=[title], notes="cancelled DOE standard (1992-93), nuclear-facility training framing"))
    return out


NIST = [  # NIST-staff APAR/VPACC reports (verified numbers; other guesses returned unrelated reports)
    ("nistir6964", "NISTIR 6964: Simulation and laboratory evaluation of AHU/VAV-box fault detection (APAR, VPACC) on the Virtual Cybernetic Building Testbed"),
    ("nistir6994", "NISTIR 6994: Field testing of automated fault detection tools for air handlers and VAV boxes (APAR, VPACC)"),
    ("nistir7036", "NISTIR 7036: Laboratory testing of embedded AHU (APAR) and VAV box (VPACC) fault detection tools"),
    ("nistir7365", "NISTIR 7365: Multi-site field demonstration of APAR and VPACC embedded in commercial controllers"),
]


def items_nist():
    out = []
    for stem, title in NIST:
        u = f"https://nvlpubs.nist.gov/nistpubs/Legacy/IR/{stem}.pdf"
        if probe(u):
            out.append(Item(f"{GROUP}/nist_{stem}", "nist_building_pubs", title, u,
                            "National Institute of Standards and Technology", topics=["HVAC fault detection"],
                            notes="title refined from PDF first page" if "(" in title else ""))
        else:
            log_status(f"{GROUP}/nist_{stem}", "not_found", u)
    return out


def items_epa():
    out = []
    keep = {"epa402f91102": ["IAQ"], "epa_20t2003": ["asbestos O&M"], "epa_560585024": ["asbestos"]}
    for title, date, url in legacy_table("/epa/criteria"):
        stem = url.rsplit("/", 1)[-1][:-4].lower()
        if stem in keep:
            out.append(Item(f"{GROUP}/{stem}", "epa_iaq", title, url, "U.S. Environmental Protection Agency",
                            date=date, topics=[title] + keep[stem]))
    u = f"{WBDG}/FFC/EPA/ENERGYSTAR/EPA_BUM.pdf"
    if probe(u):
        out.append(Item(f"{GROUP}/energystar_bum", "epa_energystar_bum_pm", "ENERGY STAR Building Upgrade Manual",
                        u, "U.S. Environmental Protection Agency (ENERGY STAR)", date="2008",
                        topics=["energy upgrades", "retrocommissioning", "benchmarking"]))
    base = "https://portfoliomanager.energystar.gov/pdf/reference/"
    for name in ("ENERGY STAR Score", "Source Energy", "Climate and Weather", "Greenhouse Gas Emissions",
                 "Thermal Energy Conversions", "Data Center", "Performance Metrics", "Glossary",
                 "Water Score", "Data Quality Checker", "Energy Use Intensity"):
        u = base + name.replace(" ", "%20") + ".pdf"
        if probe(u):
            out.append(Item(f"{GROUP}/energystar_pm_{slug(name)}", "epa_energystar_bum_pm",
                            f"ENERGY STAR Portfolio Manager Technical Reference: {name}", u,
                            "U.S. Environmental Protection Agency (ENERGY STAR)",
                            topics=["Portfolio Manager", "benchmarking", name]))
        else:
            log_status(f"{GROUP}/energystar_pm_{slug(name)}", "not_found", u)
    # CDC Legionella toolkit
    u = "https://www.cdc.gov/control-legionella/media/pdfs/Toolkit.pdf"
    if probe(u):
        out.append(Item(f"{GROUP}/cdc_legionella_toolkit", "cdc_niosh",
                        "CDC Toolkit: Developing a Legionella Water Management Program", u,
                        "Centers for Disease Control and Prevention", topics=["Legionella", "water management"]))
    else:
        log_status(f"{GROUP}/cdc_legionella_toolkit", "blocked_or_missing", u)
    return out


def items_web():
    """Small same-section crawls of EPA HTML guidance (one record per page)."""
    out = []
    for src, start, prefix, cap in (("epa_iaq", "https://www.epa.gov/iaq-schools", "/iaq-schools", 40),
                                    ("epa_section608", "https://www.epa.gov/section608", "/section608", 40)):
        seen, queue = set(), [start]
        while queue and len(seen) < cap:
            u = queue.pop(0)
            if u in seen:
                continue
            seen.add(u)
            out.append(Item(f"{GROUP}/web_{slug(urlparse(u).path)}", src, "", u,
                            "U.S. Environmental Protection Agency", kind="html"))
            html = get_html(u)
            if not html:
                continue
            for h in re.findall(r'href="(/[^"#?]+)"', html):
                if h.startswith(prefix) and not re.search(r"\.(pdf|jpg|png|docx?|xlsx?|zip)$", h, re.I):
                    v = "https://www.epa.gov" + h.rstrip("/")
                    if v not in seen and v not in queue:
                        queue.append(v)
    return out


ECFR = [
    ("29", "part=1910&section=1910.146", "29 CFR 1910.146 Permit-required confined spaces", ["confined space"]),
    ("29", "part=1910&section=1910.147", "29 CFR 1910.147 The control of hazardous energy (lockout/tagout)", ["LOTO"]),
    ("29", "part=1910&section=1910.1200", "29 CFR 1910.1200 Hazard communication", ["hazcom"]),
    ("29", "part=1910&subpart=S", "29 CFR 1910 Subpart S Electrical (incl. safety-related work practices 1910.331-335)",
     ["electrical safety"]),
    ("29", "part=1910&section=1910.134", "29 CFR 1910.134 Respiratory protection", ["respirators"]),
    ("40", "part=82&subpart=F", "40 CFR Part 82 Subpart F Recycling and Emissions Reduction (refrigerant management)",
     ["refrigerant management", "Section 608"]),
]


def items_ecfr():
    import requests  # noqa
    r = F.get("https://www.ecfr.gov/api/versioner/v1/titles.json")
    dates = {str(t["number"]): t["up_to_date_as_of"] for t in r.json()["titles"]}
    out = []
    for t, q, title, topics in ECFR:
        u = f"https://www.ecfr.gov/api/versioner/v1/full/{dates[t]}/title-{t}.xml?{q}"
        out.append(Item(f"{GROUP}/ecfr_{slug(title.split(' ', 3)[2] if 'Subpart' not in title else title[:40])}",
                        "ecfr_regs", title, u, "Office of the Federal Register / GPO (eCFR)", kind="ecfr",
                        authorship="law", date=dates[t], topics=topics))
    return out


def items_contractor():
    out = []
    for title, date, url in legacy_table("/doe/criteria"):
        stem = url.rsplit("/", 1)[-1][:-4]
        if stem in ("femp_omguide", "commissioning_fed_facilities", "epa_fed_energy_benchmarking"):
            out.append(Item(f"{GROUP}/{slug(stem)}", "femp_om_bp_guide" if stem == "femp_omguide" else "femp_guides",
                            title, url, "U.S. DOE Federal Energy Management Program", date=date,
                            authorship="contractor" if stem != "epa_fed_energy_benchmarking" else "fed",
                            topics=[title]))
    for name, title, cands in (
        ("steam", "Improving Steam System Performance: A Sourcebook for Industry",
         ["2014/05/f16/steamsourcebook.pdf", "2014/05/f15/steamsourcebook.pdf"]),
        ("motors", "Improving Motor and Drive System Performance: A Sourcebook for Industry",
         ["2014/04/f15/amo_motors_sourcebook_web.pdf"]),
        ("fan", "Improving Fan System Performance: A Sourcebook for Industry", ["2014/05/f16/fan_sourcebook.pdf"]),
        ("pump", "Improving Pumping System Performance: A Sourcebook for Industry", ["2014/05/f16/pump.pdf"]),
    ):
        hit = next((f"https://www.energy.gov/sites/prod/files/{c}" for c in cands
                    if probe(f"https://www.energy.gov/sites/prod/files/{c}")), None)
        if hit:
            out.append(Item(f"{GROUP}/amo_{name}_sourcebook", "doe_amo_sourcebooks", title, hit,
                            "U.S. DOE Advanced Manufacturing Office", authorship="contractor", topics=[title]))
        else:
            log_status(f"{GROUP}/amo_{name}_sourcebook", "not_found", str(cands))
    return out


BUILDERS = {
    "army": items_army, "ufc": items_ufc, "ufc_inactive": items_ufc_inactive, "navfac": items_navfac,
    "nasa": items_nasa, "doe_hdbk": items_doe_hdbk, "nist": items_nist, "epa": items_epa, "web": items_web,
    "ecfr": items_ecfr, "contractor": items_contractor,
}


def log_status(rid, status, detail=""):
    os.makedirs(RAW, exist_ok=True)
    with open(STATUS, "a") as f:
        f.write(json.dumps(dict(id=rid, status=status, detail=detail, t=time.strftime("%Y-%m-%dT%H:%M:%S"))) + "\n")


# ----------------------------------------------------------------------------- extraction

LIC_PATTERNS = [
    r"approved\s+for\s+public\s+release[^.\n]{0,60}",
    r"distribution\s+(statement\s+a[^.\n]{0,80}|is\s+unlimited|unlimited)",
    r"public\s+property\s+and\s+not\s+subject\s+to\s+copyright",
    r"not\s+subject\s+to\s+copyright(\s+protection)?(\s+in\s+the\s+united\s+states)?",
    r"official\s+contribution\s+of\s+the\s+national\s+institute\s+of\s+standards",
    r"(work|works)\s+of\s+the\s+(u\.?\s?s\.?|united\s+states)\s+government",
    r"in\s+the\s+public\s+domain",
    r"no\s+releasability\s+restrictions",
]
LIC_RE = re.compile("|".join(LIC_PATTERNS), re.I)

# boilerplate that mentions copyright but does not mark the page as containing third-party material
BOILER = re.compile(
    r"(any\s+copyrighted\s+material\s+included\s+in\s+this[^.]*\.|"
    r"use\s+of\s+the\s+copyrighted\s+material\s+apart\s+from[^.]*\.|"
    r"[^.]{0,80}not\s+subject\s+to\s+copyright[^.]*\.|"
    r"except\s+to\s+the\s+extent\s+indicated\s+below[^.]*\.|"
    r"copyright\s+holder[^.]{0,40}\.|"
    r"copyrighted\s+material\s+(is|are)\s+identified[^.]*\.)", re.I | re.S)
GOV_OWNER = re.compile(r"(u\.?\s?s\.?\s+government|united\s+states|department\s+of|national\s+institute|"
                       r"nasa|environmental\s+protection|army|navy|air\s+force|federal)", re.I)
COPY_RE = re.compile(
    r"(reprinted\s+(\w+\s+){0,3}(with|by)\s+(the\s+)?(express\s+)?permission|used\s+(by|with)\s+(the\s+)?permission|"
    r"courtesy\s+of|all\s+rights\s+reserved|\bcopyrighted\b|copyright\s*(©|\(c\))?\s*(19|20)\d\d|"
    r"©\s*(?:(?:19|20)\d\d[,\s]*)?(?P<owner>[A-Za-z][^\n]{0,50}))", re.I)


def copyright_flag(text):
    t = BOILER.sub(" ", text)
    for m in COPY_RE.finditer(t):
        owner = m.group("owner")
        if owner is not None and GOV_OWNER.search(owner):
            continue
        s = t[max(0, m.start() - 60): m.end() + 60]
        return re.sub(r"\s+", " ", s).strip()
    return None


PAGENUM = re.compile(r"^\s*(page\s+)?([-–]\s*)?([0-9ivxlcdm]{1,6}|[A-Z]?-?\d{1,3}(-\d{1,3})?|"
                     r"[0-9]{1,3}\s+of\s+[0-9]{1,4})(\s*[-–])?\s*$", re.I)
TOC_LINE = re.compile(r"(\.\s?){4,}\s*[A-Z]?[-\d]{1,8}\s*$|\s{2,}[A-Z]?-?\d{1,3}(-\d{1,3})?\s*$")
INDEX_LINE = re.compile(r",\s*[A-Z]?-?\d{1,4}(-\d{1,4})?(,\s*[A-Z]?-?\d{1,4}(-\d{1,4})?)*\s*$")


def norm(s):
    return re.sub(r"\d+", "#", re.sub(r"\s+", " ", s.strip().lower()))


def page_blocks(page):
    h = page.rect.height or 792
    out = []
    for b in page.get_text("blocks", sort=True):
        if b[6] != 0:
            continue
        txt = b[4].strip()
        if txt:
            out.append((b[1] / h, b[3] / h, txt))
    return out


def is_toc(lines, first):
    head = " ".join(first).lower()
    n = len(lines)
    if n < 4:
        return False
    toc = sum(bool(TOC_LINE.search(l)) for l in lines) / n
    if re.search(r"\b(table\s+of\s+)?contents\b", head) and toc > 0.2:
        return True
    return toc > 0.45


def is_index(lines, first):
    head = " ".join(first).lower()
    n = len(lines)
    if n < 6:
        return False
    frac = sum(bool(INDEX_LINE.search(l)) for l in lines) / n
    return (re.search(r"\bindex\b", head) is not None and frac > 0.25) or frac > 0.55


def clean_block(t):
    t = re.sub(r"(\w)[-­]\n(\w)", r"\1\2", t)        # hyphenation across lines
    t = re.sub(r"[ \t]*\n[ \t]*", " ", t)                   # join lines inside a block
    t = re.sub(r"[•]\s*", "- ", t)
    return re.sub(r"\s{2,}", " ", t).strip()


_OCR = None


def ocr_pdf(path, meta_title="", dpi=200):
    """OCR a scanned PDF page by page (RapidOCR, ONNX, CPU). Same copyright-page filter as text PDFs."""
    global _OCR
    import pymupdf
    if _OCR is None:
        from rapidocr_onnxruntime import RapidOCR
        _OCR = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    doc = pymupdf.open(path)
    npages = doc.page_count
    page_txt = []
    for p in doc:
        pix = p.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
        import numpy as np
        img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width)
        res, _ = _OCR(np.stack([img] * 3, -1))
        lines = []
        for box, txt, conf in (res or []):
            if conf >= 0.6:
                lines.append((box[0][1], box[0][0], txt))
        lines.sort(key=lambda z: (round(z[0] / 12), z[1]))     # reading order: rows, then left to right
        rows, cur, cur_y = [], [], None
        for y, x, t in lines:
            if cur_y is not None and abs(y - cur_y) > 12:
                rows.append(" ".join(cur)); cur = []
            cur.append(t); cur_y = y
        if cur:
            rows.append(" ".join(cur))
        page_txt.append("\n".join(rows))
    doc.close()
    kept, dropped_copy, empty, lic_quote = [], [], 0, None
    for i, t in enumerate(page_txt):
        body = [l for l in t.splitlines() if l.strip() and not (PAGENUM.match(l) and len(l) < 12)]
        if not body:
            empty += 1
            continue
        if lic_quote is None and (i < 8 or i >= npages - 3):
            m = LIC_RE.search(t)
            if m:
                lic_quote = (i + 1, re.sub(r"\s+", " ", t[max(0, m.start() - 80): m.end() + 160]).strip())
        flag = copyright_flag("\n".join(body))
        if flag:
            dropped_copy.append((i + 1, flag[:160]))
            continue
        kept.append("\n".join(body))
    text = re.sub(r"\n{3,}", "\n\n", "\n\n".join(kept))
    return dict(text=text, n_pages=npages, pages_kept=len(kept), dropped_copyright=dropped_copy, dropped_toc=[],
                dropped_index=[], empty_pages=empty, lic_quote=lic_quote,
                chars_per_page=len(text) / max(1, npages), meta_title=meta_title.strip(),
                first_page=re.sub(r"\s+", " ", " ".join(page_txt[:2]))[:600], ocr=True)


def extract_pdf(path):
    import pymupdf
    doc = pymupdf.open(path)
    meta_title = (doc.metadata or {}).get("title", "") or ""
    npages = doc.page_count
    pages = [page_blocks(p) for p in doc]
    raw_text = [doc[i].get_text() for i in range(npages)]
    if sum(len(t) for t in raw_text) / max(1, npages) < 150:      # scanned: OCR every page
        doc.close()
        return ocr_pdf(path, meta_title)
    doc.close()
    # running headers/footers: margin blocks whose normalised text repeats across pages
    cnt = collections.Counter()
    for bl in pages:
        seen = set()
        for y0, y1, t in bl:
            if y0 < 0.1 or y1 > 0.9:
                k = norm(t)
                if k not in seen:
                    cnt[k] += 1
                    seen.add(k)
    rep = {k for k, c in cnt.items() if c >= max(3, 0.2 * npages) and len(k) < 200}
    kept, dropped_copy, dropped_toc, dropped_index, empty = [], [], [], [], 0
    lic_quote = None
    for i, bl in enumerate(pages):
        if lic_quote is None and (i < 8 or i >= npages - 3):
            m = LIC_RE.search(raw_text[i])
            if m:
                s = raw_text[i][max(0, m.start() - 80): m.end() + 160]
                lic_quote = (i + 1, re.sub(r"\s+", " ", s).strip())
        body = []
        for y0, y1, t in bl:
            k = norm(t)
            if (y0 < 0.1 or y1 > 0.9) and (k in rep or PAGENUM.match(t)):
                continue
            if PAGENUM.match(t) and len(t) < 12:
                continue
            body.append(t)
        if not body:
            empty += 1
            continue
        lines = [l for t in body for l in t.splitlines() if l.strip()]
        first = lines[:3]
        if is_toc(lines, first):
            dropped_toc.append(i + 1)
            continue
        if is_index(lines, first):
            dropped_index.append(i + 1)
            continue
        flag = copyright_flag("\n".join(body))
        if flag:
            dropped_copy.append((i + 1, flag[:160]))
            continue
        kept.append("\n".join(clean_block(t) for t in body))
    text = "\n\n".join(kept)
    text = re.sub(r"\n{3,}", "\n\n", text)
    chars_per_page = sum(len(t) for t in raw_text) / max(1, npages)
    return dict(text=text, n_pages=npages, pages_kept=len(kept), dropped_copyright=dropped_copy,
                dropped_toc=dropped_toc, dropped_index=dropped_index, empty_pages=empty,
                lic_quote=lic_quote, chars_per_page=chars_per_page, meta_title=meta_title.strip(),
                first_page=re.sub(r"\s+", " ", " ".join(raw_text[:2]))[:600])


def extract_html(path):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(open(path, encoding="utf-8", errors="replace").read(), "lxml")
    title = (s.find("h1") or s.find("title"))
    title = title.get_text(" ", strip=True) if title else ""
    main = s.find("main") or s.find("article") or s.body
    for t in main.find_all(["script", "style", "nav", "footer", "header", "aside", "form"]):
        t.decompose()
    for cls in ("usa-breadcrumb", "pagination", "l-sidebar", "js-share", "disclaimer"):
        for t in main.find_all(class_=re.compile(cls)):
            t.decompose()
    parts = []
    for el in main.find_all(["h1", "h2", "h3", "h4", "p", "li", "td", "th"]):
        if el.find(["p", "li", "td"]):
            continue
        t = el.get_text(" ", strip=True)
        if t:
            parts.append(("## " if el.name in ("h2", "h3", "h4") else "") + t)
    text = "\n".join(parts)
    text = re.sub(r"(Contact Us to ask a question.*$)", "", text, flags=re.S)
    if len(text) < 200:                      # EPA templates nest content so the element walk finds nothing
        import trafilatura
        raw = open(path, encoding="utf-8", errors="replace").read()
        text = trafilatura.extract(raw, include_tables=True, include_comments=False) or text
        parts = text.split("\n")
    flags = [copyright_flag(p) for p in parts]
    dropped = [f for f in flags if f]
    if dropped:
        text = "\n".join(p for p, f in zip(parts, flags) if not f)
    return dict(text=text, title=title, n_pages=1, pages_kept=1, dropped_copyright=[(1, d[:160]) for d in dropped],
                dropped_toc=[], dropped_index=[], empty_pages=0, lic_quote=None, chars_per_page=len(text),
                first_page=text[:600])


def extract_ecfr(path):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(open(path, encoding="utf-8").read(), "lxml-xml")
    parts = []
    for el in s.find_all(["HEAD", "HD1", "HD2", "HD3", "HED", "P", "FP", "NOTE", "CITA", "PSPACE"]):
        if el.find(["P", "FP"]):
            continue
        t = el.get_text(" ", strip=True)
        if not t:
            continue
        parts.append(("## " if el.name in ("HEAD", "HD1", "HD2", "HD3", "HED") else "") + t)
    text = re.sub(r" ([,.;:)])", r"\1", "\n".join(parts))
    return dict(text=text, n_pages=1, pages_kept=1, dropped_copyright=[], dropped_toc=[], dropped_index=[],
                empty_pages=0, lic_quote=None, chars_per_page=len(text), first_page=text[:600])


def extract(args):
    kind, path = args
    try:
        if kind == "pdf":
            return extract_pdf(path)
        if kind == "html":
            return extract_html(path)
        return extract_ecfr(path)
    except Exception as e:  # corrupt file etc.
        return dict(error=f"{type(e).__name__}: {e}")


# ----------------------------------------------------------------------------- taxonomy

TAX_RULES = [
    ("T10", r"commission|acceptance\s+test|\bcx\b|re-?tuning"),
    ("T5", r"fault|diagnos|troubleshoot|\bfdd\b|apar"),
    ("T2", r"controls?\b(?! of hazardous)|digital\s+control|\bddc\b|umcs|instrumentation|automation|\bbas\b|monitoring"),
    ("T4", r"maint|\brcm\b|reliab|fmeca|o&m|preventive|inspection|repair|cathodic"),
    ("T8", r"safety|lockout|confined|hazard|asbestos|legionella|refrigerant|recycling and emissions|respirat|"
           r"fire\s+protection|pressure\s+vessel|grounding|lightning"),
    ("T6", r"air\s+quality|\biaq\b|ventilat|comfort|radon"),
    ("T7", r"(?<!hazardous )energy|benchmark|portfolio\s+manager|metering|source\s+energy|score|sourcebook|upgrade"),
    ("T9", r"emergency|resilien|generator|microgrid|mass\s+notification|uninterruptible|batter"),
    ("T13", r"sustainab|high\s+performance|renewable|greenhouse|solar"),
    ("T11", r"business\s+case|facilities\s+management|real\s+estate|contract\s+quality|post\s+occupancy|planning"),
    ("T14", r"cyber|\bbim\b|data\s+collection|data\s+center"),
    ("T3", r"operation|plant|rounds"),
    ("T1", r"hvac|heating|boiler|steam|chiller|plumbing|electrical|mechanical|power|water|compressed\s+air|"
           r"elevator|lighting|roof|pump|fan|motor|thermodynamic|fluid|chemistry|prints|transformer|"
           r"distribution|fuel|wastewater|utilit"),
]
SOURCE_DEFAULT = {
    "army_tm_5_6xx": "T4", "dod_ufm_om": "T4", "dod_ufc_current": "T1", "dod_ufc_inactive_om": "T3",
    "navfac_mo_manuals": "T4", "nasa_facilities": "T4", "doe_fundamentals_hdbk": "T1", "nist_building_pubs": "T5",
    "epa_iaq": "T6", "epa_energystar_bum_pm": "T7", "cdc_niosh": "T8", "ecfr_regs": "T8", "epa_section608": "T8",
    "femp_om_bp_guide": "T4", "femp_guides": "T10", "doe_amo_sourcebooks": "T7",
}


def taxonomy(item, title):
    s = (title + " " + " ".join(item.topics)).lower()
    codes = [c for c, rx in TAX_RULES if re.search(rx, s)]
    d = SOURCE_DEFAULT.get(item.source)
    if d:
        codes = [d] + [c for c in codes if c != d]
    return codes[:3]


# ----------------------------------------------------------------------------- licence / tier

def license_for(item, ex):
    q = ex.get("lic_quote")
    if item.authorship == "law":
        return ("A", "PD-USGov",
                "US federal regulation text (eCFR, official OFR/GPO compilation); government edicts and US "
                "federal works are not subject to copyright (17 U.S.C. 105).")
    if item.authorship == "contractor":
        ev = "DOE-sponsored document prepared by a national laboratory/contractor; no licence statement"
        if q:
            ev += f"; document text: p.{q[0]}: \"{q[1]}\""
        return ("B", "unspecified-USG-funded", ev + ". Research-only.")
    if q:
        return ("A", "PD-USGov", f"p.{q[0]}: \"{q[1]}\"")
    pol = {
        "epa": "EPA policy: content generally public domain, individual documents may differ",
        "nist": "NIST: staff works subject to 17 USC 105; no statement found in this document",
        "cdc": "CDC: most material not subject to copyright, contractor/third-party exceptions",
        "nasa": "NASA material generally not copyrighted; no statement found in this document",
    }
    key = next((k for k in pol if k in item.source), None)
    return ("B", "PD-USGov-unverified",
            (pol[key] if key else "US federal agency publication") +
            "; no public-release/not-copyrighted statement found in the document (A requires one).")


# ----------------------------------------------------------------------------- main

def local_path(item):
    ext = {"pdf": ".pdf", "html": ".html", "ecfr": ".xml"}[item.kind]
    return os.path.join(FILES, item.source, item.rid.split("/", 1)[1] + ext)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--no-download", action="store_true")
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args()
    os.makedirs(FILES, exist_ok=True)
    cat_path = os.path.join(RAW, "catalog.jsonl")
    only = [s for s in a.only.split(",") if s]

    # 1) catalogue (cached so re-runs with --no-download skip discovery)
    items = []
    if a.no_download and os.path.exists(cat_path):
        items = [Item(**json.loads(l)) for l in open(cat_path)]
    else:
        old = {}
        if os.path.exists(cat_path):
            old = {json.loads(l)["rid"]: json.loads(l) for l in open(cat_path)}
        for name, fn in BUILDERS.items():
            if only and name not in only:
                continue
            try:
                got = fn()
            except Exception as e:
                log_status(f"{GROUP}/<{name}>", "builder_error", repr(e))
                got = []
            print(f"[catalog] {name}: {len(got)} items", flush=True)
            items += got
        for it in items:
            old[it.rid] = dataclasses.asdict(it)
        with open(cat_path, "w") as f:
            for v in old.values():
                f.write(json.dumps(v) + "\n")
        items = [Item(**v) for v in old.values()]

    # 2) download
    ok_items = []
    for it in items:
        p = local_path(it)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            ok_items.append(it)
            continue
        if a.no_download:
            continue
        if not allowed(it.url):
            log_status(it.rid, "robots_disallowed", it.url)
            continue
        try:
            res = F.download(it.url, p)
        except Exception as e:
            res = None
            log_status(it.rid, "download_error", repr(e))
        if res is None:
            log_status(it.rid, "http_error", it.url)
            print(f"[fail] {it.rid}", flush=True)
            continue
        if it.kind == "pdf":
            with open(local_path(it), "rb") as fh:
                if fh.read(5) != b"%PDF-":                 # an HTML shell saved under a .pdf name
                    os.remove(local_path(it))
                    log_status(it.rid, "not_pdf", it.url)
                    print(f"[not-pdf] {it.rid}", flush=True)
                    continue
        print(f"[dl] {it.rid} {res['bytes']/1e6:.1f} MB", flush=True)
        ok_items.append(it)

    # 3) extract in parallel
    with ProcessPoolExecutor(a.workers) as ex:
        results = list(ex.map(extract, [(it.kind, local_path(it)) for it in ok_items], chunksize=1))

    man = Manifest(GROUP)
    out, seen_hash = [], {}
    for it, ex_ in zip(ok_items, results):
        if "error" in ex_:
            log_status(it.rid, "extract_error", ex_["error"])
            continue
        title = it.title or ex_.get("title", "") or it.rid
        if it.kind == "html":
            title = (ex_.get("title") or title) + " (EPA web page)"
        notes = [it.notes] if it.notes else []
        if ex_.get("ocr"):
            notes.append("text from OCR (scanned PDF, RapidOCR, conf >= 0.6)")
        if it.kind == "pdf" and ex_["chars_per_page"] < 150 and not ex_.get("ocr"):
            log_status(it.rid, "scanned_no_text", f"{ex_['chars_per_page']:.0f} chars/page; no OCR engine available")
            print(f"[scanned] {it.rid}", flush=True)
            continue
        if "(" in it.title and it.title.endswith(")") and len(ex_.get("meta_title", "")) > 8:
            title = it.title.split(" (")[0] + " " + ex_["meta_title"]
        if len(ex_["text"]) < 500:
            log_status(it.rid, "too_little_text", f"{len(ex_['text'])} chars")
            continue
        p = local_path(it)
        from common import sha256_file
        h = sha256_file(p)
        if h in seen_hash:
            log_status(it.rid, "duplicate", seen_hash[h])
            continue
        seen_hash[h] = it.rid
        tier, lic, ev = license_for(it, ex_)
        if ex_["dropped_copyright"]:
            notes.append("dropped pages (copyright flags): " + "; ".join(f"p{n}: {s}" for n, s in ex_["dropped_copyright"]))
        if ex_["dropped_toc"] or ex_["dropped_index"]:
            notes.append(f"dropped TOC pages {len(ex_['dropped_toc'])}, index pages {len(ex_['dropped_index'])}")
        tax = taxonomy(it, title)
        rec = Record(id=it.rid, group=GROUP, title=title, url=it.url, publisher=it.publisher, license=lic, tier=tier,
                     license_evidence=ev, path=os.path.relpath(p, ROOT), sha256=h, bytes=os.path.getsize(p),
                     fmt={"ecfr": "xml"}.get(it.kind, it.kind), date=it.date, topics=it.topics, taxonomy=tax,
                     notes=" | ".join(notes))
        man.add(rec)
        out.append(dict(id=it.rid, title=title, url=it.url, license=lic, tier=tier, publisher=it.publisher,
                        date=it.date, source=it.source, license_evidence=ev, n_pages=ex_["n_pages"],
                        pages_kept=ex_["pages_kept"], n_dropped_copyright=len(ex_["dropped_copyright"]),
                        n_dropped_toc_index=len(ex_["dropped_toc"]) + len(ex_["dropped_index"]),
                        notes=" | ".join(notes), taxonomy=tax, text=ex_["text"], n_chars=len(ex_["text"])))
    write_text(GROUP, out)
    print(f"[done] {len(out)} records, {sum(r['n_chars'] for r in out)/1e6:.1f}M chars", flush=True)


if __name__ == "__main__":
    main()
