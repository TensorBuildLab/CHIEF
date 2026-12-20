"""SkillsCommons library crawl (US Department of Labor TAACCCT grant materials, CC BY).

robots.txt of library.skillscommons.org (read 2026-12-04) asks for Crawl-delay: 10, allows item pages and
/server/api/core/bitstreams/, and disallows the rest of /server/api/ (search, bundles, metadata) and /server/oai/.
So this crawler:
  1. takes the item list from the sitemap (sitemap0.xml, 16,174 items),
  2. reads each item page once and takes metadata and file addresses from the page's embedded state,
  3. for items that pass the topic and type screen, downloads the repository's own plain-text rendition of each
     file (bundle TEXT) from the allowed bitstream path; no search or metadata API call is made.
One request every 10 seconds, identified User-Agent, TLS verification on (the server omits its intermediate
certificate; it was fetched from the CA and verified against the trusted roots, see raw/open_b/certs/).

Resumable: items.jsonl is append-only and keyed by uuid; files are skipped when present.
    python skillscommons.py crawl [--limit N]
    python skillscommons.py stats
    python skillscommons.py build     second screen and text -> data/chief/text/open_b_skillscommons.jsonl
Output: data/chief/raw/open_b/skillscommons/items.jsonl, files/<uuid>/<name>, build_decisions.jsonl
"""
import argparse
import collections
import json
import os
import re
import sys
import time

import requests

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief/raw/open_b"
D = os.path.join(ROOT, "skillscommons")
BUNDLE = os.path.join(ROOT, "certs", "bundle_skillscommons.pem")
UA = "CHIEF-corpus-research-crawler/0.1 (academic research; building-operations corpus)"
HOST = "https://library.skillscommons.org"
DELAY = 10.0

TOPIC = re.compile(
    r"hvac|heating|ventilat|air.condition|refriger|boiler|steam|chiller|heat pump|"
    r"building (automation|operat|maintenance|systems?|engineer|science|performance|controls?)|facilit|"
    r"energy (management|efficien|audit|technolog|systems)|weatheriz|motor controls?|electric motors?|\bPLCs?\b|"
    r"programmable logic|industrial maintenance|mechanical maintenance|maintenance (technician|mechanic)|mechatronic|"
    r"electrical|electricity|instrumentation|process control|pneumatic|hydraulic|\bpumps?\b|compressor|plumbing|"
    r"pipefitting|blueprint|schematic|troubleshoot|preventive maintenance|predictive maintenance|bearings|"
    r"lubrication|alignment|stationary engineer|power plant|water treatment|wastewater|solar|photovoltaic|"
    r"lockout|NFPA 70E|arc flash|confined space|commissioning|fluid power|thermodynamic|combustion|"
    r"\bOSHA\b|workplace safety|industrial safety|\bcontrols\b|automation|sensors|\bDC\b|\bAC\b circuits?", re.I)
PAPERWORK = re.compile(r"^program\b|syllab|planning|outreach|evaluation|marketing|recruit|grant|career|advis|articulation|"
                       r"budget|report|sustainab.* plan|employer|partnership|job description|press", re.I)

_last = [0.0]
S = requests.Session()
S.headers["User-Agent"] = UA
S.verify = BUNDLE


def get(url, stream=False):
    # SC_TRIES=2 for a later pass over items the server keeps refusing (5 tries cost 15 minutes per item)
    for k in range(int(os.environ.get("SC_TRIES", "5"))):
        wait = DELAY - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            r = S.get(url, timeout=180, stream=stream)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(str(r.status_code))
            return r
        except requests.RequestException as e:
            print(f"[retry {k}] {url[-60:]} {e!r}"[:200], flush=True)
            time.sleep(60 * (k + 1))
    return None


def md(meta, key):
    return [v.get("value", "") for v in meta.get(key, [])]


def parse_item(html, uuid):
    m = re.search(r'<script id="dspace-angular-state" type="application/json">(.*?)</script>', html, re.S)
    if not m:
        return None
    u = m.group(1).replace("&q;", '"').replace("&a;", "&").replace("&l;", "<").replace("&g;", ">").replace("&s;", "'")
    try:
        state = json.loads(u)
    except Exception:
        return None
    item, files = None, {}

    def walk(o):
        nonlocal item
        if isinstance(o, dict):
            if o.get("type") == "item" and o.get("uuid") == uuid and "metadata" in o:
                item = o
            elif "bundleName" in o and "sizeBytes" in o and o.get("uuid"):
                nm = o.get("name") or ((o.get("metadata") or {}).get("dc.title") or [{}])[0].get("value", "")
                files[o["uuid"]] = dict(uuid=o["uuid"], name=nm, size=o.get("sizeBytes"),
                                        bundle=o.get("bundleName"),
                                        url=(o.get("_links", {}).get("content", {}) or {}).get("href", ""))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(state)
    if not item:
        return None
    meta = item["metadata"]
    return dict(uuid=uuid, handle=item.get("handle"), title=item.get("name") or (md(meta, "dc.title") or [""])[0],
                type=md(meta, "dc.type"),
                license=md(meta, "dcterms.license") + md(meta, "taaccct.license.secondary"),
                abstract=" ".join(md(meta, "dc.description.abstract"))[:3000], subject=md(meta, "dc.subject"),
                author=md(meta, "dc.contributor.author"), publisher=md(meta, "dc.publisher"),
                date=(md(meta, "dc.date.issued") or [""])[0], industry=md(meta, "taaccct.industry"),
                occupation=md(meta, "taaccct.occupation"), level=md(meta, "taaccct.level"),
                quality=md(meta, "taaccct.quality"), files=list(files.values()))


def screen(it):
    lic = " ".join(it["license"])
    if not re.search(r"CC BY\b(?!-N)|Attribution", lic) or re.search(r"NC|ND|NonCommercial|NoDeriv", lic):
        return "out:licence is not CC BY (" + (lic[:40] or "none stated") + ")"
    if any(PAPERWORK.search(t) for t in it["type"]):
        return "out:programme paperwork (" + ", ".join(it["type"])[:40] + ")"
    text = " ".join([it["title"], it["abstract"], " ".join(it["subject"]), " ".join(it["occupation"])])
    if not TOPIC.search(text):
        return "out:topic outside building systems and maintenance trades"
    return "keep"


def crawl(limit):
    os.makedirs(os.path.join(D, "files"), exist_ok=True)
    sm = os.path.join(D, "sitemap0.xml")
    if not os.path.exists(sm):
        open(sm, "w").write(get(HOST + "/sitemap0.xml").text)
    uuids = re.findall(r"<loc>https://library\.skillscommons\.org/items/([0-9a-f-]{36})</loc>", open(sm).read())
    ipath = os.path.join(D, "items.jsonl")
    done = {}
    if os.path.exists(ipath):
        for l in open(ipath):
            r = json.loads(l)
            if "error" in r:                 # unreadable on an earlier pass (server errors): read again
                done.pop(r["uuid"], None)
                continue
            done[r["uuid"]] = r
    print(f"{len(uuids)} items in sitemap, {len(done)} already read", flush=True)
    n = 0
    for uuid in uuids:
        if os.path.exists(os.path.join(D, "STOP")):
            print("STOP file found", flush=True)
            break
        it = done.get(uuid)
        if it is None:
            r = get(f"{HOST}/items/{uuid}")
            if r is None or r.status_code != 200:
                it = dict(uuid=uuid, error=f"http {getattr(r, 'status_code', 'none')}", files=[], screen="out:page not readable")
            else:
                it = parse_item(r.text, uuid) or dict(uuid=uuid, error="no embedded state", files=[],
                                                      screen="out:page not readable")
                if "screen" not in it:
                    it["screen"] = screen(it)
            with open(ipath, "a") as f:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
            done[uuid] = it
            n += 1
            if n % 25 == 0:
                c = collections.Counter(x["screen"].split(":")[0] for x in done.values())
                print(f"[{time.strftime('%m-%d %H:%M')}] read {len(done)}/{len(uuids)}  kept {c['keep']}  last: {it.get('title', '')[:60]}",
                      flush=True)
        if it.get("screen") == "keep":
            for b in it["files"]:
                if b["bundle"] != "TEXT" or not b["url"].startswith(HOST + "/server/api/core/bitstreams/"):
                    continue
                dest = os.path.join(D, "files", uuid, re.sub(r"[^\w.\- ]", "_", b["name"])[:150] or b["uuid"])
                if os.path.exists(dest):
                    continue
                r = get(b["url"])
                if r is not None and r.status_code == 200:
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    with open(dest + ".part", "wb") as f:
                        f.write(r.content)
                    os.replace(dest + ".part", dest)
        if limit and n >= limit:
            break
    print("crawl pass finished", flush=True)


def stats():
    rows = list({r["uuid"]: r for r in (json.loads(l) for l in open(os.path.join(D, "items.jsonl")))}.values())
    print(len(rows), "items read")
    print(collections.Counter(r["screen"][:70] for r in rows).most_common(12))
    print("types:", collections.Counter(t for r in rows for t in r.get("type", [])).most_common(25))
    nfiles = nbytes = 0
    for dp, _, fs in os.walk(os.path.join(D, "files")):
        for f in fs:
            nfiles += 1
            nbytes += os.path.getsize(os.path.join(dp, f))
    print(f"text files downloaded: {nfiles}, {nbytes / 4e6:.2f} M tokens (bytes / 4)")


# ---------------------------------------------------------------------------------------------------------------
# build: second, stricter screen and the text file. Decided after reading the first pass (2026-12-07):
#   - the topic words must be in the title, subject or occupation field (the abstract alone let in nursing, IT,
#     diesel and agriculture courses that mention "electrical" or "automation" once);
#   - items issued in 2023 or later are set aside: they are not TAACCCT grant products, carry no statement on how
#     they were written, and the corpus takes no text that may be machine-written;
#   - quizzes and tests are not knowledge text (most have no answer key);
#   - per file: spreadsheets, course paperwork (by file name or by content), files with a copyright notice of a
#     third party, and files without enough running text are left out.
#   Third reading (same day): the text renditions still held a resume, a disability-services handbook, internship
#   forms and career modules. So: the topic words must be in the title or subject (not the occupation code), the
#   title must not name another field, each file must itself use the vocabulary of building plant (CORE, at least
#   8 hits per 1,000 words), lists of learning objectives are treated as course outlines, and e-mail addresses and
#   telephone numbers are removed from kept text.
CORE = re.compile(
    r"hvac|heating|ventilat|air.condition|refriger|boiler|steam|chiller|heat pump|furnace|thermostat|damper|duct|"
    r"building (automation|operat|maintenance|systems?|science|performance|controls?)|energy (management|efficien|audit)|"
    r"weatheriz|motor controls?|electric motors?|\bmotors?\b|\bPLCs?\b|programmable logic|ladder logic|"
    r"industrial maintenance|maintenance (technician|mechanic)|electrical|electricity|voltage|current|circuit|"
    r"instrumentation|process control|control loop|\bPID\b|transmitter|controller|sensor|valve|pneumatic|hydraulic|"
    r"\bpumps?\b|compressor|plumbing|piping|schematic|preventive maintenance|predictive maintenance|bearing|"
    r"lubricat|alignment|stationary engineer|water treatment|photovoltaic|lockout|arc flash|confined space|"
    r"commissioning|fluid power|thermodynamic|combustion|\bOSHA\b|hazard|multimeter|transformer|relay|breaker", re.I)
OFF = re.compile(r"hazardous waste|anatom|physiolog|nurs|medical|health ?care|biomanufactur|pharma|avionic|aviation|aircraft|aerospace|"
                 r"network|comput|\bPC\b|\bIT\b|cyber|software|\bCNC\b|machin(ing|ist)|lathe|weld|diesel|automotive|"
                 r"truck|\bagri|optics|photonic|\bESL\b|english|mathemat|physics|chemistry|drilling|robot|composite|"
                 r"logistic|supply chain|mining|large file makeover|quality|leadership|harness|solder|wind (power|tech)|"
                 r"\bWTG\b|engine\b|\bMRI\b|imaging|acid|media|server|selling|wireless|cellular|\bBIOT\b|"
                 r"review templates|education plan|curriculum plan|course flow|outline of records|facilitator|"
                 r"instructional materials|performance based objectives|practicum|electric vehicle|\\bauto\\b|"
                 r"heavy duty|heavy equipment|mobile hydraulic|membrane|sleep|prosthe|statistical process|food|"
                 r"plastic|marine|hydropower", re.I)
OUTLINE = re.compile(r"^(?:[\divxIVXa-z]{1,4}[.)]\s+|[•·\-]\s*)?(?:the student will|students? will|explain|identify|"
                     r"describe|demonstrate|define|list|understand|calculate|analyze|differentiate|evaluate|diagram|"
                     r"discuss|compare|perform|apply|interpret|recognize|select|use|determine|state|complete|read)\b", re.I)
PII = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")
OUT = os.path.join(os.path.dirname(os.path.dirname(ROOT)), "text", "open_b_skillscommons.jsonl")
ITEM_OUT = re.compile(r"career|pathway|strategy \d|program (development|overview)|comprehensive.overview|flyer|poster|"
                      r"brochure|newsletter|educator guide|integration guide|curriculum (map|guide|crosswalk)|"
                      r"course (map|outline|guide)|lesson plans?$", re.I)
TYPE_OUT = {"Quiz/Test", "Assessment Tool", "Illustration/Graphic", "Video - Instructional", "Animation",
            "Serious Game", "Learning Object Repository", "Development Tool"}
NAME_OUT = re.compile(r"review|\bSME\b|plan\b|course.?(flow|design)|table.?of.?contents|prospect|selection|SLOs?\b|"
                      r"\bSEP\b|\bBP\b|resume|handbook|intern|teaching.?plan|template|objective|blueprint(?!.?read)|overview|"
                      r"curriculum|competenc|advis|program|career|employ|eval|task.?sheet|homework|assignment|worksheet|"
                      r"syllab|schedule|rubric|outline|calendar|lesson.?plan|cover|flyer|brochure|agenda|survey|roster|"
                      r"sign.?in|crosswalk|review.?form|checklist|transcript|caption|course.?map|quiz|test|exam|"
                      r"answer|grade|assessment|evaluation|instructor.?guide|integration.?guide|written.?final|final.?(written|"
                      r"practical)|mid.?term|(?<![a-z])key(?![a-z])|to.?do.?list|outcome.?summary|(?<![a-z])qz|(?<![a-z])hw(?![a-z])|welcome|"
                      r"orientation|lesson.?sequence|summary.?of.?cou|\bSDS\b|\bMSDS\b|application|tax.?credit", re.I)
PAPER = re.compile(r"Ellucian|ADA statement|office hours|grading (scale|policy|criteria)|academic (integrity|honesty)|"
                   r"attendance policy|required text|course offered at|credit hours?|prerequisites?:|"
                   r"students? with disabilities|course description|learning outcomes|ISBN", re.I)
NOTICE = re.compile(r"all rights reserved|©|\(c\) ?(?:19|20)\d\d|copyright (?:©|\(c\))? ?(?:19|20)\d\d|"
                    r"(?:reprinted|used|reproduced) (?:with|by) permission", re.I)
OWN = re.compile(r"college|university|consortium|district|TAACCCT|department of labor", re.I)
# files inside packages: names in the document properties or page furniture that mark someone else's material
PUBLISHER = re.compile(r"Delmar|Cengage|Pearson|Prentice|McGraw|Goodheart|Wiley|Elsevier|American Technical Publishers|"
                       r"NCCER|Jones (?:&|&amp;|and) Bartlett|Amatrol|Festo|Lab.?Volt|Mike Holt|\bInc\b|\bLLC\b|\bCorp\b|"
                       r"\bOSHA\b|\bEPA\b|Department of Energy|National Laborator|HowStuffWorks|Safety Institute|PLTW|"
                       r"Y-?12", re.I)
GRANT = re.compile(r"funded by a grant awarded by the U\.?S\.? Department of Labor|TAACCCT|"
                   r"Trade Adjustment Assistance Community College", re.I)
THIRD = re.compile(r"en\.wikipedia\.org|From Wikipedia, the free encyclopedia|howstuffworks|"
                   r"Posted by [^\n]{3,40} on (?:January|February|March|April|May|June|July|August|September|October|"
                   r"November|December)", re.I)
FEDHEAD = re.compile(r"www\.osha\.gov|OSHA \d{4}-\d\d|OSHA Training Institute|Occupational Safety and Health "
                     r"Administration\s*\n|U\.S\. Environmental Protection Agency|U\.S\. Department of Energy|"
                     r"EPA[- ]\d{3}-", re.I)
SHAREALIKE = re.compile(r"Creative Commons Attribution[- ]?\s?Share[- ]?\s?Alike|licenses/by-sa/", re.I)
AUTHORING = re.compile(r"word|powerpoint|publisher|latex|pdfmaker", re.I)
CC = re.compile(r"Creative Commons Attribution(?! ?-? ?Non)[^.\n]{0,60}|creativecommons\.org/licenses/by/\d\.\d", re.I)


LMS = re.compile(r"Type: (?:Weblink|Forum|Folder|Test|Glossary|File|Learning Module|Exercise|Survey|Session|Wiki)\b|"
                 r"This LM is not available from this page|Click on the item below to download|Discussion Board$|"
                 r"Assignments? and Labs$|.{0,60}\(\d+(?:\.\d+)? [KM]B\)$", re.I)


def clean_text(t):
    """Text renditions come from the repository's own extraction of docx/pdf/pptx files."""
    t = t.replace("\xa0", " ").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in t.split("\n")]
    lines = [l for l in lines if l and not re.fullmatch(r"[\d\W_]{1,6}", l)]        # slide numbers, bullets
    lines = [l for l in lines if not LMS.match(l)]                                  # navigation of exported course pages
    # some PDFs come out one word per line: join runs of very short lines
    out, run = [], []
    for l in lines:
        if len(l.split()) <= 1 and len(l) < 25:
            run.append(l)
            continue
        if run:
            out.append(" ".join(run)) if len(run) >= 6 else out.extend(run)
            run = []
        out.append(l)
    if run:
        out.append(" ".join(run)) if len(run) >= 6 else out.extend(run)
    c = collections.Counter(out)
    seen, res, cc = set(), [], ""
    for l in out:
        m = CC.search(l)
        if m and not cc:
            cc = l[:300]
        if c[l] >= 3 and len(l) >= 25:              # repeated header, footer or licence line on every slide or page
            if l in seen or CC.search(l) or NOTICE.search(l):
                continue
            seen.add(l)
        res.append(l)
    return "\n".join(res), cc


def file_verdict(name, raw, meta=None, sa_item=False):
    if re.search(r"\.xlsx?\.txt$", name, re.I):
        return "spreadsheet", "", ""
    if NAME_OUT.search(name):
        return "paperwork or test by file name", "", ""
    text, cc = clean_text(raw)
    furn = (meta or {}).get("furniture", "")
    for src in (raw, furn):                               # furniture: slide masters, Word headers and footers
        for m in NOTICE.finditer(src):
            ctx = src[m.start():m.end() + 90]             # the holder is named right after the notice
            if not OWN.search(ctx):
                return "copyright notice of a third party", "", ""
    if THIRD.search(raw) or (SHAREALIKE.search(raw) and not sa_item) or len(re.findall(r"wikipedia", raw, re.I)) >= 5:
        return "third-party text (encyclopaedia print, blog or web article)", "", ""   # TAACCCT products are CC BY
    if FEDHEAD.search(raw[:1500]):
        return "federal publication attached to the item, not the grantee's text", "", ""
    if meta and int(meta.get("props", {}).get("wikipedia_links", "0")) >= 3:
        return "third-party text (encyclopaedia print, blog or web article)", "", ""
    if meta and PUBLISHER.search(furn + " | " + " | ".join(v for k, v in meta.get("props", {}).items()
                                                           if k not in ("title", "producer", "wikipedia_links"))):
        return "document properties name a third party", "", ""
    if len(text) < 1500:
        return "too short", "", ""
    words = max(1, len(text.split()))
    if 1000.0 * len(CORE.findall(text)) / words < 8:
        return "not about building plant", "", ""
    ls = text.split("\n")
    if sum(1 for l in ls if OUTLINE.match(l)) > 0.25 * len(ls):
        return "course outline (list of objectives)", "", ""
    if len(PII.findall(text[:1500])) >= 2 and re.search(r"experience|education", text[:3000], re.I):
        return "personal document", "", ""
    text = PII.sub("", text)
    if re.search(r"topical outline|standard competenc|course offered at|outline of instruction", text, re.I):
        return "paperwork by content", "", ""
    if len(set(m.group(0).lower() for m in PAPER.finditer(text))) >= 3 and len(text) < 40000:
        return "paperwork by content", "", ""
    sent = sum(len(l) for l in text.split("\n") if len(l.split()) >= 8)
    if sent < 1000 or sent < 0.25 * len(text):
        return "no running text", "", ""
    return "keep", text, cc


def strict_screen(it):
    if it["screen"] != "keep":
        return it["screen"]
    if not TOPIC.search(" ".join([it["title"], " ".join(it["subject"])])):
        return "out:topic words not in the title or subject"
    if OFF.search(it["title"]):
        return "out:title names another field"
    if it["title"].strip() == "Building Maintenance Training":
        return "out:already in corpus v1 (Rutherford, Building Maintenance and Construction)"
    if ITEM_OUT.search(it["title"]):
        return "out:programme paperwork by title"
    if set(it["type"]) & TYPE_OUT:
        return "out:type without knowledge text (" + ", ".join(sorted(set(it["type"]) & TYPE_OUT)) + ")"
    if it.get("date", "")[:4] >= "2023":
        return "held:issued 2023 or later, authoring method not stated"
    return "keep"


def build():
    import hashlib
    rows = list({r["uuid"]: r for r in (json.loads(l) for l in open(os.path.join(D, "items.jsonl")))}.values())
    c, fc, seen, seen_lines, seen_sh = collections.Counter(), collections.Counter(), set(), set(), set()
    n = chars = 0
    allsigns, linefiles, recs, boiler = collections.Counter(), collections.Counter(), [], None
    log = open(os.path.join(D, "build_decisions.jsonl"), "w")
    if True:
        for it in rows:
            v = strict_screen(it)
            texts, ccs, used, dropped, signs = [], [], [], [], collections.Counter()
            if boiler is None:
                boiler = set()
            if v == "keep":
                d = os.path.join(D, "files", it["uuid"])
                names = sorted(os.listdir(d)) if os.path.isdir(d) else []
                srcs = [(f, open(os.path.join(d, f), encoding="utf-8", errors="replace").read()) for f in names]
                pt = os.path.join(PT, it["uuid"] + ".jsonl")
                srcs = [(f, raw, None) for f, raw in srcs]
                if os.path.exists(pt):                    # files inside the course packages (packtext)
                    for l in open(pt):
                        m = json.loads(l)
                        srcs.append((os.path.basename(m["member"]) + ".txt", m["text"], m))
                names = [s[0] for s in srcs]
                if not names:
                    v = "out:no text rendition and no readable package"
                # A package also holds handouts the instructor collected from others, which the item's CC BY
                # statement does not cover. A PDF from a package is kept only with a sign that the grantee wrote
                # it: a CC BY or grant statement in the file, or an office or LaTeX export that carries the course
                # number in its name or is by the same named author as such a file in the same item.
                code = re.search(r"\b([A-Z]{2,5})[ -]?(\d{3,4})\b", it["title"])
                judged, authors = [], set()
                for f, raw, m in srcs:
                    fv, text, cc = file_verdict(f, raw, m, "SA" in " ".join(it["license"]))
                    sign = "repository rendition" if m is None else "editable office file or course page"
                    if m is not None and fv == "keep":
                        pr = m.get("props", {})
                        who = pr.get("author", pr.get("creator", "")) if f.lower().endswith(".pdf.txt") else pr.get("creator", "")
                        tool = AUTHORING.search(pr.get("creator", "") + " " + pr.get("producer", ""))
                        named = bool(code and re.search(code.group(1) + r"[ _-]?" + code.group(2), f, re.I))
                        if cc or GRANT.search(raw) or GRANT.search(m.get("furniture", "")):
                            sign = "licence or grant statement in the file"
                        elif not f.lower().endswith(".pdf.txt"):
                            pass
                        elif tool and named:
                            sign = "office export named with the course number"
                        else:
                            sign = "?" + who if tool else ""
                        if (sign.startswith("licence") or sign.startswith("office export")) and " " in who.strip():
                            authors.add(who.strip().lower())
                    judged.append((f, fv, text, cc, sign))
                for f, fv, text, cc, sign in judged:
                    if fv == "keep" and (not sign or sign.startswith("?")):
                        if sign[1:].strip().lower() in authors:
                            sign = "office export by the author of the course files"
                        else:
                            fv = "PDF in a package without a sign that the grantee wrote it"
                    h = hashlib.sha256(text.encode()).hexdigest()
                    long = {l for l in text.split("\n") if len(l) >= 40}      # one deck is often filed as slides, notes and handouts
                    w = text.split()
                    sh = {hash(" ".join(w[i:i + 8])) for i in range(0, max(1, len(w) - 8), 5)}   # docx and pdf of one handout
                    if fv == "keep" and (h in seen or (long and len(long & seen_lines) >= 0.6 * len(long))
                                         or len(sh & seen_sh) >= 0.6 * len(sh)):
                        fv = "same text as another file"
                    fc[fv] += 1
                    if fv == "keep":
                        seen.add(h)
                        seen_lines.update(long)
                        seen_sh.update(sh)
                        for ln in {l for l in text.split("\n") if len(l) >= 60}:
                            linefiles[ln] += 1
                        texts.append("# " + re.sub(r"\.txt$", "", f) + "\n" + text)
                        used.append(f)
                        signs[sign] += 1
                        if cc:
                            ccs.append(cc)
                    else:
                        dropped.append([f, fv])
                if names and not texts:
                    v = "out:no file with usable text"
            c[v.split(" (")[0][:75]] += 1
            log.flush() if v == "keep" else None
            allsigns.update(signs)
            log.write(json.dumps(dict(uuid=it["uuid"], title=it.get("title", ""), verdict=v, files=used,
                                      dropped=dropped, signs=dict(signs)), ensure_ascii=False) + "\n")
            if v != "keep":
                continue
            lic = " ".join(it["license"])
            ev = (f"SkillsCommons item record https://www.skillscommons.org/handle/{it['handle']} states licence "
                  f"\"{lic}\" (US Department of Labor TAACCCT grant products must be released under CC BY). "
                  + (f"Statement in the file: \"{ccs[0]}\"" if ccs else "No licence statement inside the files."))
            rec = dict(id="open_b/skillscommons_" + it["uuid"], title=it["title"], url=f"{HOST}/items/{it['uuid']}",
                       publisher="; ".join(it["publisher"][:2]) or "SkillsCommons (TAACCCT grantee)", source="skillscommons",
                       author=it["author"][:6], date=it.get("date", ""), license="CC-BY-SA" if "SA" in lic else "CC-BY",
                       tier="A-SA" if "SA" in lic else "A", license_evidence=ev,
                       licence_basis="statement in document" if ccs else "repository item record",
                       notes="type: " + ", ".join(it["type"]) + "; quality review: " + (", ".join(it["quality"]) or "none recorded")
                             + "; files: " + "; ".join(used)[:400], texts=texts)
            recs.append(rec)
    boiler = {l for l, k in linefiles.items() if k >= 5}       # a line of 60+ characters found in five or more files
    with open(OUT + ".tmp", "w") as out:
        for rec in recs:
            text = "\n\n".join("\n".join(l for l in t.split("\n") if l not in boiler) for t in rec.pop("texts"))
            rec.update(n_chars=len(text), text=text)
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
            chars += len(text)
    os.replace(OUT + ".tmp", OUT)
    print(f"boilerplate lines removed (in 5 or more files): {len(boiler)}")
    for k, v in c.most_common():
        print(f"{v:6d}  {k}")
    if os.environ.get("SC_LIST"):
        for l in open(os.path.join(D, "build_decisions.jsonl")):
            r = json.loads(l)
            if r["verdict"] == "keep":
                print("   ", r["title"][:60], "|", "; ".join(f[:30] for f in r["files"])[:64])
    print("files of kept-by-screen items:", dict(fc.most_common()))
    print("kept files by sign of grantee authorship:", dict(allsigns.most_common()))
    print(f"[done] {n} items, {chars / 4e6:.2f} M tokens -> {OUT}")


# ---------------------------------------------------------------------------------------------------------------
# packages: most course content is filed as a zip or Common Cartridge (.imscc) package without a text rendition.
# For items that pass the strict screen and whose title names building plant, electricity, controls or maintenance,
# the package is downloaded from the same allowed bitstream path, one request per 10 seconds. Files over 150 MB
# are skipped (they are video collections).
PKG_TITLE = re.compile(
    r"hvac|heating|ventilat|air.condition|refriger|\bACR\b|boiler|steam|chiller|heat pump|furnace|cooling|building|"
    r"\bBLD\b|\bBCD\b|energy|weatheriz|motor|\bPLCs?\b|programmable|industrial maintenance|maintenance|electric|"
    r"circuit|instrumentation|process control|pneumatic|hydraulic|pump|compressor|plumbing|piping|preventive|bearing|"
    r"lubricat|stationary|water treatment|lockout|confined|commissioning|fluid power|thermodynamic|combustion|"
    r"conductors|transformer|controls", re.I)
PKG_MAX = 150e6


def package_list():
    rows = list({r["uuid"]: r for r in (json.loads(l) for l in open(os.path.join(D, "items.jsonl")))}.values())
    todo = []
    for it in rows:
        if "error" in it or strict_screen(it) != "keep" or not PKG_TITLE.search(it["title"]):
            continue
        for b in it["files"]:
            if b["bundle"] == "ORIGINAL" and re.search(r"\.(zip|imscc)$", b["name"], re.I) \
                    and b["url"].startswith(HOST + "/server/api/core/bitstreams/"):
                todo.append((it, b))
    return todo


def packages():
    todo = package_list()
    small = [(it, b) for it, b in todo if (b["size"] or 0) <= PKG_MAX]
    print(f"{len(todo)} packages in {len({it['uuid'] for it, _ in todo})} items; {len(small)} are under "
          f"{PKG_MAX / 1e6:.0f} MB ({sum(b['size'] or 0 for _, b in small) / 1e9:.1f} GB)", flush=True)
    n = 0
    for it, b in small:
        if os.path.exists(os.path.join(D, "STOP")):
            print("STOP file found", flush=True)
            break
        dest = os.path.join(D, "packages", it["uuid"], re.sub(r"[^\w.\- ]", "_", b["name"])[:150])
        if os.path.exists(dest):
            continue
        r = get(b["url"], stream=True)
        if r is None or r.status_code != 200:
            print(f"[fail] {it['title'][:50]} {b['name'][:40]}", flush=True)
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        size = 0
        with open(dest + ".part", "wb") as f:
            for chunk in r.iter_content(1 << 20):
                size += len(chunk)
                if size > PKG_MAX * 1.1:
                    break
                f.write(chunk)
        if size > PKG_MAX * 1.1:
            os.remove(dest + ".part")
            continue
        os.replace(dest + ".part", dest)
        n += 1
        if n % 10 == 0:
            print(f"[{time.strftime('%m-%d %H:%M')}] packages {n}  last: {it['title'][:50]} ({size / 1e6:.0f} MB)", flush=True)
    print(f"packages pass finished: {n} downloaded", flush=True)


# ---------------------------------------------------------------------------------------------------------------
# packtext: text of the files inside each package. Archives are untrusted: nothing is unpacked to disk, members
# are read in memory with size limits, and only docx/docm, pptx, pdf, html and txt members are read (legacy .doc
# and .ppt, spreadsheets, media, scripts and learning-platform control files are not). One level of nested zip.
MEMBER_MAX = 60e6
PT = os.path.join(D, "packtext")


def _xml_text(x, para, run):
    out = []
    for p in re.findall(para, x, re.S):
        t = "".join(re.findall(run, p))
        for k, v in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'")):
            t = t.replace(k, v)
        if t.strip():
            out.append(t.strip())
    return "\n".join(out)


def member_text(name, data):
    import io
    import zipfile
    e = os.path.splitext(name)[1].lower()
    try:
        if e in (".docx", ".docm"):
            z = zipfile.ZipFile(io.BytesIO(data))
            return _xml_text(z.read("word/document.xml").decode("utf8", "replace"), r"<w:p[ >].*?</w:p>", r"<w:t[^>]*>([^<]*)</w:t>")
        if e == ".pptx":
            z = zipfile.ZipFile(io.BytesIO(data))
            num = lambda n: int(re.search(r"(\d+)\.xml$", n).group(1))
            parts = []
            for kind in ("ppt/slides/slide", "ppt/notesSlides/notesSlide"):
                for n in sorted((n for n in z.namelist() if re.fullmatch(re.escape(kind) + r"\d+\.xml", n)), key=num):
                    if z.getinfo(n).file_size < MEMBER_MAX:
                        parts.append(_xml_text(z.read(n).decode("utf8", "replace"), r"<a:p>.*?</a:p>|<a:p [^>]*>.*?</a:p>", r"<a:t>([^<]*)</a:t>"))
            return "\n".join(p for p in parts if p)
        if e == ".pdf":
            import pymupdf
            doc = pymupdf.open(stream=data, filetype="pdf")
            if doc.page_count > 600:
                return ""
            return "\n".join(pg.get_text() for pg in doc)
        if e in (".html", ".htm"):
            from bs4 import BeautifulSoup
            s = BeautifulSoup(data.decode("utf8", "replace"), "lxml")
            for t in s(["script", "style", "nav", "head"]):
                t.decompose()
            return s.get_text("\n", strip=True)
        if e == ".txt":
            return data.decode("utf8", "replace")
        if e == ".dat":                                   # Blackboard export: page bodies are escaped HTML in <TEXT>
            import html
            from bs4 import BeautifulSoup
            x = data.decode("utf8", "replace")
            bodies = [html.unescape(b) for b in re.findall(r"<TEXT>(.*?)</TEXT>", x, re.S)]
            t = "\n".join(BeautifulSoup(b, "lxml").get_text("\n", strip=True) for b in bodies if len(b) > 200)
            return t
    except Exception:
        return ""
    return ""


def member_meta(name, data):
    """Provenance of a file inside a package: who the document properties name, and the text of page furniture
    (slide masters and layouts, Word headers and footers), where publishers put their copyright line. Neither is
    written to the corpus; both are read by the third-party rule in file_verdict."""
    import io
    import zipfile
    e = os.path.splitext(name)[1].lower()
    props, furn = {}, ""
    try:
        if e in (".docx", ".docm", ".pptx"):
            z = zipfile.ZipFile(io.BytesIO(data))
            names = set(z.namelist())
            for part, tags in (("docProps/core.xml", ("dc:creator", "cp:lastModifiedBy")), ("docProps/app.xml", ("Company",))):
                if part in names and z.getinfo(part).file_size < 1e6:
                    x = z.read(part).decode("utf8", "replace")
                    for t in tags:
                        m = re.search(r"<%s[^>]*>([^<]*)</%s>" % (t, t), x)
                        if m and m.group(1).strip():
                            props[t.split(":")[-1]] = m.group(1).strip()[:120]
            pat = r"word/(header|footer)\d*\.xml" if e != ".pptx" else r"ppt/(slideMasters|slideLayouts)/[^/]+\.xml"
            run = r"<w:t[^>]*>([^<]*)</w:t>" if e != ".pptx" else r"<a:t>([^<]*)</a:t>"
            bits = []
            for n in sorted(names):
                if re.fullmatch(pat, n) and z.getinfo(n).file_size < 5e6:
                    bits.extend(re.findall(run, z.read(n).decode("utf8", "replace")))
            furn = " | ".join(dict.fromkeys(b.strip() for b in bits if b.strip()))[:3000]
        elif e in (".html", ".htm", ".dat"):
            n = len(re.findall(rb"wikipedia\.org/wiki/", data))
            if n:
                props["wikipedia_links"] = str(n)
        elif e == ".pdf":
            import pymupdf
            md = pymupdf.open(stream=data, filetype="pdf").metadata or {}
            for k in ("author", "creator", "producer", "title"):
                if (md.get(k) or "").strip():
                    props[k] = md[k].strip()[:120]
    except Exception:
        pass
    return dict(props=props, furniture=furn)


def _read_package(args):
    import io
    import zipfile
    uuid, path = args
    out, skipped = [], collections.Counter()

    def walk(z, prefix, depth):
        infos = z.infolist()
        if len(infos) > 8000:
            skipped["archive with too many members"] += 1
            return
        for i in infos:
            if i.is_dir():
                continue
            e = os.path.splitext(i.filename)[1].lower()
            if i.file_size > MEMBER_MAX or (i.compress_size and i.file_size / i.compress_size > 300):
                skipped["member too large"] += 1
                continue
            if e == ".zip" and depth == 0:
                try:
                    walk(zipfile.ZipFile(io.BytesIO(z.read(i))), prefix + i.filename + "!", 1)
                except Exception:
                    skipped["nested archive unreadable"] += 1
                continue
            if e == ".dat" and i.file_size > 5e6:
                skipped[".dat over 5 MB"] += 1
                continue
            if e not in (".docx", ".docm", ".pptx", ".pdf", ".html", ".htm", ".txt", ".dat"):
                skipped[e or "(none)"] += 1
                continue
            try:
                data = z.read(i)
                t = member_text(i.filename, data)
            except Exception:
                t = ""
            if len(t) >= 800:
                out.append(dict(member=prefix + i.filename, text=t, **member_meta(i.filename, data)))
            else:
                skipped["no text" if not t else "under 800 characters"] += 1

    try:
        walk(zipfile.ZipFile(path), "", 0)
    except Exception as ex:
        skipped["package unreadable: " + repr(ex)[:60]] += 1
    return uuid, os.path.basename(path), out, dict(skipped)


def packtext(workers=24):
    import multiprocessing as mp
    os.makedirs(PT, exist_ok=True)
    jobs = []
    for uuid in sorted(os.listdir(os.path.join(D, "packages"))):
        if os.path.exists(os.path.join(PT, uuid + ".jsonl")):
            continue
        for f in sorted(os.listdir(os.path.join(D, "packages", uuid))):
            if not f.endswith(".part"):
                jobs.append((uuid, os.path.join(D, "packages", uuid, f)))
    by, skip = collections.defaultdict(list), collections.Counter()
    with mp.Pool(workers, maxtasksperchild=4) as pool:
        for uuid, pkg, out, sk in pool.imap_unordered(_read_package, jobs):
            by[uuid].extend(dict(package=pkg, **m) for m in out)
            skip.update(sk)
    for uuid in {u for u, _ in jobs}:
        with open(os.path.join(PT, uuid + ".jsonl"), "w") as f:
            for m in by.get(uuid, []):
                f.write(json.dumps(m, ensure_ascii=False) + "\n")
    print(f"{len(jobs)} packages read, {sum(len(v) for v in by.values())} members with text; not read:", dict(skip.most_common(14)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["crawl", "stats", "build", "packages", "packtext"])
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    {"crawl": lambda: crawl(a.limit), "stats": stats, "build": build, "packages": packages, "packtext": packtext}[a.cmd]()
