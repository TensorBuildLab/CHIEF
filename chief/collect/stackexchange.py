"""CHIEF collector: Stack Exchange Q&A (tier A-SA, CC BY-SA 2.5/3.0/4.0 per post).

Source: community re-upload of the Stack Exchange data dump 2025-12-31 on archive.org
  https://archive.org/details/stackexchange_20251231   (per-site .7z, LICENSE.txt, README.md)
The official, login-gated download (whose clickwrap forbids LLM training) is NOT used.

Per site: stream Posts.xml (lxml iterparse), keep questions with a relevant tag set and score >= 0,
not closed, plus the accepted answer and the top answers with score >= 1 (max MAX_ANSWERS).
Watermark / fabricated rows (2025-06-30 dumps: Ids 1000000001 / 1000000010, OwnerUserId -1,
CreationDate 2025-06-01T01:0x) are removed and counted.

Usage: python stackexchange.py [site ...]     (default: all SITES; downloads missing archives)
"""
from __future__ import annotations

import collections
import html
import json
import os
import re
import subprocess
import sys

from bs4 import BeautifulSoup, NavigableString
from lxml import etree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, Fetcher, Manifest, Record, sha256_file, write_text  # noqa: E402

DUMP = "2025-12-31"
MIRROR = "https://archive.org/download/stackexchange_20251231/stackexchange_20251231"
RAW = os.path.join(ROOT, "raw", "stackexchange")
FILES = os.path.join(RAW, "files")
MAX_ANSWERS = 3

# Tag selection. A question is kept if it has any tag in `core`, or (for `paired`) a paired tag
# together with any tag in `pair_with`. Everything else on the site is skipped.
SITES = {
    "diy.stackexchange.com": dict(
        core={
            # HVAC / heating / cooling
            "hvac", "heating", "air-conditioning", "furnace", "thermostat", "thermostat-c-wire",
            "heat-pump", "mini-split", "central-air", "central-heating", "boiler", "radiator",
            "water-circulating-heating", "radiant-heating", "radiant-floor-heating", "baseboard-heater",
            "heater", "cooling", "heat", "temperature", "ducts", "vent", "venting", "exhaust-fan",
            "exhaust-vent", "ventilation", "blower", "air-filter", "filter", "compressor",
            "refrigerant", "refrigerator", "freezer", "evaporative-cooler", "geothermal",
            "nest", "ecobee", "zoning", "humidity", "humidifier", "dehumidifier", "condensation",
            "moisture", "vapor-barrier", "mold", "air-quality", "radon", "carbon-monoxide",
            "insulation", "energy-efficiency", "energy-audit", "solar", "solar-panels", "attic",
            "crawlspace", "weatherstripping", "freezing", "winterizing",
            # water / plumbing
            "plumbing", "water-heater", "hot-water", "tankless", "water-pressure", "pump",
            "sump-pump", "well-pump", "well", "drain", "drain-waste-vent", "pipe", "pex", "copper",
            "valve", "shutoff", "leak", "leaking", "water-damage", "sewer", "septic", "backflow",
            "water-softener", "water-treatment", "p-trap", "clog", "plumbing-fixture", "toilet",
            "water-hammer", "expansion-tank", "recirculation", "gas", "natural-gas", "propane",
            "gas-piping", "chimney", "flue", "combustion",
            # electrical distribution / motors / safety
            "electrical-panel", "circuit-breaker", "subpanel", "electrical-grounding",
            "grounding-and-bonding", "gfci", "afci", "nec", "240v", "120-240v", "208v", "transformer",
            "electric-motor", "generator", "low-voltage", "load", "voltage", "neutral", "3-phase",
            "three-phase", "contactor", "relay", "surge-protection", "transfer-switch",
            "smoke-detectors", "fire-hazard", "fire-sprinkler", "fire-protection",
            "home-automation", "motion-sensor", "timer", "meter", "energy-monitor", "asbestos",
            "sound-proofing", "noise-reduction",
        },
        paired={"electrical", "wiring", "appliances"},
        pair_with={"motor", "electric-motor", "hvac", "heating", "air-conditioning", "furnace",
                   "thermostat", "water-heater", "heat-pump", "pump", "well-pump", "boiler",
                   "dryer", "compressor", "generator", "electrical-panel", "subpanel"},
    ),
    "engineering.stackexchange.com": dict(
        core={
            "hvac", "thermodynamics", "heat-transfer", "fluid-mechanics", "fluid", "fluid-dynamics",
            "pumps", "valves", "piping", "pipelines", "compressors", "compressed-air", "compressed-gases",
            "pneumatic", "hydraulics", "heating-systems", "cooling", "refrigeration", "heat-exchanger",
            "building-design", "building-physics", "energy-efficiency", "energy", "thermal-insulation",
            "thermal-conduction", "convection", "thermal-radiation", "airflow", "air", "air-quality",
            "fan", "boilers", "steam", "combustion", "motors", "power", "power-electronics",
            "electrical", "power-engineering", "generator", "control-engineering", "control-theory",
            "pid-control", "sensors", "instrumentation", "measurements", "calibration", "actuator",
            "feedback-loop", "flow-control", "maintenance", "mechanical-failure", "failure-analysis",
            "vibration", "bearings", "corrosion", "water-pressure", "pressure", "pressure-vessel",
            "temperature", "acoustics", "noise", "sound-isolation", "evaporation", "mass-transfer",
            "heat", "safety", "fire", "lighting", "solar-energy", "renewable-energy", "energy-storage",
            "battery", "turbomachinery", "ac", "electrical-grid", "power-generation",
            "power-transmission", "cryogenics", "vacuum", "vacuum-pumps", "seals", "liquid",
            "hydrostatics", "bernoulli", "turbulence", "multiphase-flow", "open-channel-flow",
            "thermal-expansion", "photovoltaics", "solar", "waste-water-treatment",
            "fluid-filtration", "home-improvement", "stepper-motor", "servo", "current", "wire",
            "electrical-engineering", "linear-motors", "pi-diagram", "metrology", "waterproofing",
        },
        paired=set(), pair_with=set(),
    ),
    "physics.stackexchange.com": dict(
        core={
            "thermodynamics", "heat", "heat-conduction", "heat-transfer", "temperature",
            "fluid-dynamics", "humidity", "heat-engine", "refrigeration", "thermal-radiation",
            "evaporation", "condensation", "phase-transition", "vapor-pressure", "convection",
            "thermal-conductivity", "air", "pressure", "fluid-statics", "bernoulli-equation",
            "flow", "viscosity", "turbulence", "carnot-cycle", "adiabatic", "ideal-gas",
            "gas", "water", "boiling", "ice", "heat-pump", "air-conditioning", "insulation",
            "electric-motor", "induction", "power", "electrical-resistance", "ac", "transformers",
            "thermal-expansion", "latent-heat", "specific-heat", "enthalpy", "acoustics",
            "laminar-flow", "drag", "pipe-flow", "thermal-conduction", "electrical-engineering",
            "humidity", "potential-flow", "thermoelectricity", "infrared-radiation",
        },
        exclude={"quantum-mechanics", "quantum-field-theory", "general-relativity", "cosmology",
                 "black-holes", "black-hole-thermodynamics", "hawking-radiation", "string-theory",
                 "condensed-matter", "superconductivity", "superfluidity", "bose-einstein-condensate",
                 "astrophysics", "particle-physics", "quantum-information", "entanglement-entropy",
                 "topological-insulators", "topological-phase", "lattice-model", "lattice-gauge-theory",
                 "dirac-equation", "special-relativity", "spacetime", "aircraft", "astronomy",
                 "quantum-statistics", "path-integral", "renormalization", "conformal-field-theory",
                 "information", "holographic-principle", "ads-cft", "frame-dragging"},
        # generic tags only count together with a thermal/fluid tag
        paired={"air", "pressure", "gas", "water", "ice", "flow", "drag", "acoustics", "power",
                "electric-motor", "transformers", "electrical-engineering"},
        pair_with={"thermodynamics", "heat", "heat-conduction", "heat-transfer", "temperature",
                   "fluid-dynamics", "humidity", "evaporation", "condensation", "convection",
                   "thermal-conductivity", "thermal-conduction", "fluid-statics", "viscosity",
                   "turbulence", "pipe-flow", "bernoulli-equation", "ideal-gas", "adiabatic",
                   "heat-engine", "refrigeration", "air-conditioning", "heat-pump", "insulation",
                   "everyday-life"},
    ),
    "electronics.stackexchange.com": dict(
        core={
            "motor", "induction-motor", "ac-motor", "dc-motor", "bldc", "brushless-dc-motor",
            "motor-controller", "vfd", "variable-frequency-drive", "three-phase", "3-phase",
            "transformer", "relay", "contactor", "power-factor-correction", "power-factor",
            "thermostat", "plc", "hvac", "mains", "circuit-breaker", "grounding", "earth",
            "electrical-safety", "safety", "power-distribution", "power-grid", "ground-fault",
            "rcd", "gfci", "generator", "alternator", "ups", "inverter", "power-electronics",
            "temperature", "temperature-sensor", "thermocouple", "rtd", "thermistor",
            "humidity", "humidity-sensor", "pressure-sensor", "flow-sensor", "4-20ma",
            "current-loop", "modbus", "bacnet", "rs485", "industrial", "solenoid", "solid-state-relay",
            "triac", "heater", "heating", "energy-meter", "power-meter", "electricity-meter",
            "current-transformer", "lighting", "ballast", "fluorescent", "surge-protection",
            "lightning", "electrical", "wiring", "cable", "wire", "high-voltage", "ac",
            "home-automation", "building-automation", "stepper-motor", "servo-motor", "pump",
            "fan", "compressor", "capacitor-start", "start-capacitor", "soft-start",
            "electric-machine", "solenoid-valve", "inrush-current", "pid-controller", "ground-loop",
            "heat", "cooling", "thermal", "insulation", "rs485",
        },
        # generic electronics tags (ac, wire, cable, electrical, wiring, temperature, safety,...)
        # must co-occur with a power/building tag to count
        paired={"ac", "wire", "cable", "electrical", "wiring", "temperature", "safety", "lighting",
                "inverter", "power-electronics", "heater", "heating", "high-voltage", "fan",
                "industrial", "solenoid", "triac", "home-automation", "heat", "cooling", "thermal",
                "insulation", "rs485"},
        pair_with={"motor", "induction-motor", "ac-motor", "vfd", "three-phase", "3-phase",
                   "transformer", "relay", "contactor", "mains", "circuit-breaker", "grounding",
                   "earth", "power-distribution", "power-factor-correction", "power-factor",
                   "thermostat", "plc", "hvac", "generator", "electrical-safety", "rcd", "gfci",
                   "pump", "compressor", "heater", "heating", "ups", "lighting", "ballast",
                   "temperature-sensor", "thermocouple", "rtd", "humidity", "energy-meter",
                   "current-transformer", "4-20ma", "modbus", "bacnet", "industrial",
                   "building-automation", "surge-protection", "high-voltage"},
    ),
    "sustainability.stackexchange.com": dict(
        core={"energy-efficiency", "heating", "cooling", "insulation", "air-conditioning",
              "water-heating", "heat-pump", "building-physics", "building-materials", "energy-use",
              "energy-management", "solar-thermal", "ventilation", "air-quality", "glazing",
              "thermal-regulation", "zero-energy", "green-roof", "woodstove", "fireplace",
              "embodied-energy", "greywater", "water-conservation", "appliance", "electricity",
              "decarbonisation", "natural-gas", "home", "apartment", "refrigerant", "geothermal",
              "energy-storage", "solar-power", "photovoltaics"},
        paired=set(), pair_with=set(),
    ),
}
# electronics: tags in `paired` must NOT count alone, so remove them from core
SITES["electronics.stackexchange.com"]["core"] -= SITES["electronics.stackexchange.com"]["paired"]
SITES["physics.stackexchange.com"]["core"] -= (SITES["physics.stackexchange.com"]["paired"]
                                               | {"induction", "ac", "electrical-resistance"})

TAX = [
    ("T2", {"thermostat", "thermostat-c-wire", "nest", "ecobee", "home-automation", "plc",
            "control-engineering", "control-theory", "pid-control", "sensors", "modbus", "bacnet",
            "4-20ma", "building-automation", "temperature-sensor", "actuator", "feedback-loop",
            "zoning", "timer", "motion-sensor", "instrumentation"}),
    ("T5", {"repair", "troubleshooting", "leak", "leaking", "mechanical-failure", "failure-analysis",
            "water-damage", "clog", "noise", "vibration", "corrosion", "freezing"}),
    ("T4", {"maintenance", "cleaning", "filter", "air-filter", "bearings", "inspection"}),
    ("T6", {"humidity", "humidifier", "dehumidifier", "air-quality", "ventilation", "mold",
            "radon", "condensation", "noise-reduction", "sound-proofing", "acoustics", "lighting"}),
    ("T7", {"energy-efficiency", "energy", "energy-audit", "meter", "energy-monitor", "energy-use",
            "energy-management", "energy-meter", "power-factor-correction", "power-factor"}),
    ("T8", {"safety", "code-compliance", "nec", "gfci", "afci", "electrical-grounding",
            "grounding-and-bonding", "fire-hazard", "smoke-detectors", "carbon-monoxide",
            "asbestos", "electrical-safety", "fire", "fire-protection", "grounding", "earth"}),
    ("T13", {"solar", "solar-panels", "heat-pump", "geothermal", "renewable-energy",
             "decarbonisation", "zero-energy", "photovoltaics", "solar-energy", "sustainability"}),
]

LIC = {"CC BY-SA 2.5": "CC-BY-SA-2.5", "CC BY-SA 3.0": "CC-BY-SA-3.0", "CC BY-SA 4.0": "CC-BY-SA-4.0"}


def lic_by_date(d):
    if d < "2011-04-08":
        return "CC-BY-SA-2.5"
    if d < "2018-05-02":
        return "CC-BY-SA-3.0"
    return "CC-BY-SA-4.0"


def parse_tags(s):
    if not s:
        return []
    if s.startswith("|"):
        return [t for t in s.split("|") if t]
    return re.findall(r"<([^>]+)>", s)


def is_watermark(a):
    try:
        if int(a.get("Id")) >= 1_000_000_000:
            return True
    except (TypeError, ValueError):
        return True
    return a.get("OwnerUserId") == "-1" and a.get("CreationDate", "").startswith("2025-06-01T01:0")


# ----------------------------------------------------------------------------------------------
BLOCK = {"p", "div", "pre", "blockquote", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6",
         "table", "tr", "hr"}


def html_to_text(body):
    soup = BeautifulSoup(body or "", "lxml")
    for img in soup.find_all("img"):
        alt = (img.get("alt") or "").strip()
        img.replace_with(f"[image{': ' + alt if alt and alt.lower() not in ('enter image description here', 'image') else ''}]")
    for pre in soup.find_all("pre"):
        code = pre.get_text()
        pre.replace_with(NavigableString("\n```\n" + code.rstrip("\n") + "\n```\n"))
    for c in soup.find_all("code"):
        c.replace_with(NavigableString("`" + c.get_text() + "`"))
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for li in soup.find_all("li"):
        li.insert(0, NavigableString("\n- "))
    for bq in soup.find_all("blockquote"):
        t = bq.get_text().strip()
        bq.replace_with(NavigableString("\n" + "\n".join("> " + l for l in t.split("\n")) + "\n"))
    for h in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        h.insert(0, NavigableString("\n### "))
        h.append(NavigableString("\n"))
    for tr in soup.find_all("tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
        tr.replace_with(NavigableString("\n" + " | ".join(cells)))
    for p in soup.find_all(["p", "div", "ul", "ol", "table", "hr"]):
        p.insert(0, NavigableString("\n\n"))
        p.append(NavigableString("\n\n"))
    t = soup.get_text()
    t = html.unescape(t)
    t = re.sub(r"[ \t ]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def ensure_archive(site, fetcher):
    dest = os.path.join(FILES, f"{site}.7z")
    if not (os.path.exists(dest) and os.path.getsize(dest) > 0):
        print("downloading", site)
        fetcher.download(f"{MIRROR}/{site}.7z", dest)
    return dest


def extract(site, arch):
    out = os.path.join(FILES, "x", site.split(".")[0])
    os.makedirs(out, exist_ok=True)
    for fn in ("Posts.xml", "Users.xml", "Tags.xml"):
        if not os.path.exists(os.path.join(out, fn)):
            subprocess.run(["7z", "x", "-y", f"-o{out}", arch, fn], check=True,
                           stdout=subprocess.DEVNULL)
    return out


def rows(path):
    for _, el in etree.iterparse(path, events=("end",), tag="row", huge_tree=True):
        yield dict(el.attrib)
        el.clear()
        while el.getprevious() is not None:
            del el.getparent()[0]


def collect_site(site, stats):
    cfg = SITES[site]
    arch = ensure_archive(site, Fetcher(delay=0.5, timeout=600))
    d = extract(site, arch)
    users = {}
    for u in rows(os.path.join(d, "Users.xml")):
        users[u["Id"]] = u.get("DisplayName", "")
    qs, answers = {}, collections.defaultdict(list)
    st = collections.Counter()
    for r in rows(os.path.join(d, "Posts.xml")):
        pt = r.get("PostTypeId")
        if pt not in ("1", "2"):
            continue
        if is_watermark(r):
            st["watermark_rows"] += 1
            continue
        if pt == "2":
            st["answers_total"] += 1
        if pt == "1":
            st["questions_total"] += 1
            tags = parse_tags(r.get("Tags", ""))
            ts = set(tags)
            ok = bool(ts & cfg["core"]) or (bool(ts & cfg["paired"]) and bool(ts & cfg["pair_with"]))
            if ok and ts & cfg.get("exclude", set()):
                st["drop_excluded_tag"] += 1; continue
            if not ok:
                continue
            st["questions_tag_match"] += 1
            if int(r.get("Score", 0)) < 0:
                st["drop_neg_score"] += 1; continue
            if r.get("ClosedDate"):
                st["drop_closed"] += 1; continue
            qs[r["Id"]] = dict(id=r["Id"], title=html.unescape(r.get("Title", "")), body=r.get("Body", ""),
                               score=int(r.get("Score", 0)), tags=tags, date=r["CreationDate"],
                               accepted=r.get("AcceptedAnswerId"), owner=r.get("OwnerUserId"),
                               owner_name=r.get("OwnerDisplayName"),
                               lic=LIC.get(r.get("ContentLicense"), lic_by_date(r["CreationDate"])),
                               views=int(r.get("ViewCount", 0) or 0))
    # answers are not ordered after their questions in the dump: second pass
    for r in rows(os.path.join(d, "Posts.xml")):
        if r.get("PostTypeId") != "2" or is_watermark(r):
            continue
        if True:
            pid = r.get("ParentId")
            if pid in qs:
                answers[pid].append(dict(id=r["Id"], body=r.get("Body", ""), score=int(r.get("Score", 0)),
                                         date=r["CreationDate"], owner=r.get("OwnerUserId"),
                                         owner_name=r.get("OwnerDisplayName"),
                                         lic=LIC.get(r.get("ContentLicense"), lic_by_date(r["CreationDate"]))))
    out = []
    for qid, q in qs.items():
        ans = answers.get(qid, [])
        acc = [a for a in ans if a["id"] == q["accepted"] and a["score"] >= 0]
        rest = sorted([a for a in ans if a["id"] != q["accepted"] and a["score"] >= 1],
                      key=lambda a: -a["score"])
        keep = (acc + rest)[:MAX_ANSWERS]
        if not keep:
            st["drop_no_good_answer"] += 1
            continue
        out.append(make_record(site, q, keep, users))
        st["kept_questions"] += 1
        st["kept_answers"] += len(keep)
    stats[site] = dict(st)
    print(site, dict(st), flush=True)
    return out


def who(p, users):
    return users.get(p["owner"]) or p.get("owner_name") or "anonymous"


def make_record(site, q, ans, users):
    qtext = html_to_text(q["body"])
    parts = [f"# {q['title']}", f"Site: {site} | Tags: {', '.join(q['tags'])}", "",
             "## Question", qtext]
    attrib = [f"Question {q['id']} by {who(q, users)} ({q['lic']}, {q['date'][:10]}): https://{site}/q/{q['id']}"]
    lics = {q["lic"]}
    for a in ans:
        head = "Accepted answer" if a["id"] == q["accepted"] else "Answer"
        parts += ["", f"## {head} (score {a['score']})", html_to_text(a["body"])]
        attrib.append(f"Answer {a['id']} by {who(a, users)} ({a['lic']}, {a['date'][:10]}): https://{site}/a/{a['id']}")
        lics.add(a["lic"])
    text = "\n".join(parts).strip()
    ts = set(q["tags"])
    tax = ["T1"] + [k for k, s in TAX if ts & s]
    if site.startswith("physics"):
        tax = ["T1"]
    lic = " AND ".join(sorted(lics))
    return dict(id=f"stackexchange/{site.split('.')[0]}/{q['id']}", title=q["title"],
                url=f"https://{site}/questions/{q['id']}", license=lic, tier="A-SA",
                attribution="; ".join(attrib) + f". From the Stack Exchange data dump {DUMP} "
                "(community mirror archive.org/details/stackexchange_20251231); HTML converted to text.",
                text=text, n_chars=len(text), taxonomy=tax, tags=q["tags"], score=q["score"],
                site=site, n_answers=len(ans), answer_scores=[a["score"] for a in ans],
                accepted=any(a["id"] == q["accepted"] for a in ans), date=q["date"])


def main(sites):
    stats, recs = {}, []
    for s in sites:
        recs += collect_site(s, stats)
    man = Manifest("stackexchange")
    for s in sites:
        arch = os.path.join(FILES, f"{s}.7z")
        rid = f"stackexchange/{s}"
        man.add(Record(id=rid, group="stackexchange", title=f"Stack Exchange data dump {DUMP}: {s}",
                       url=f"{MIRROR}/{s}.7z", publisher="Stack Exchange, Inc. / contributors",
                       license="CC-BY-SA-2.5 OR CC-BY-SA-3.0 OR CC-BY-SA-4.0 (per post, ContentLicense)",
                       tier="A-SA",
                       license_evidence="Mirror LICENSE.txt: 'Each item is distributed under a Creative "
                       "Commons Attribution-ShareAlike license ... depends on the date' (2.5 < 2011-04-08 <= 3.0 "
                       "< 2018-05-01 <= 4.0); per-post ContentLicense attribute in Posts.xml",
                       path=os.path.relpath(arch, ROOT), sha256=sha256_file(arch),
                       bytes=os.path.getsize(arch), fmt="7z/xml", date=DUMP,
                       topics=sorted(SITES[s]["core"])[:40],
                       notes=json.dumps(stats.get(s, {}))))
    recs.sort(key=lambda r: r["id"])
    write_text("stackexchange", recs)
    with open(os.path.join(RAW, "stats.json"), "w") as f:
        json.dump(stats, f, indent=1)
    n = sum(r["n_chars"] for r in recs)
    print(f"wrote {len(recs):,} Q&A records, {n:,} chars (~{n/4/1e6:.1f}M tokens)")


if __name__ == "__main__":
    main(sys.argv[1:] or list(SITES))
