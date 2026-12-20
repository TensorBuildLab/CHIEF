"""CHIEF corpus v2, Phase B collector: openly licensed sources outside the v1 inventory (group "open_b").

Same machinery, layout and crawling rules as federal_a.py (identified crawler, robots.txt, rate limit, recorded
screening, no browser impersonation, no TLS bypass). Each source states its licence up front; the licence
evidence is the publisher's licence page plus, where present, the statement inside the document.

    python open_b.py run hse            UK Health and Safety Executive guidance (Open Government Licence v3.0)
    python open_b.py run kuphaldt       Socratic Electronics worksheets, questions with answers (CC BY 3.0 US)
    python open_b.py extract
"""
from __future__ import annotations

import json
import os
import re
import sys
from urllib.parse import unquote, urljoin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import federal as fed  # noqa: E402
import federal_a as fa  # noqa: E402
from common import ROOT  # noqa: E402

GROUP = "open_b"
RAW = os.path.join(ROOT, "raw", GROUP)
for mod in (fa, fed):
    mod.GROUP, mod.RAW, mod.FILES, mod.STATUS = GROUP, RAW, os.path.join(RAW, "files"), os.path.join(RAW, "status.jsonl")
Doc, F, allowed, log_status, slug, save_catalog, save_api = fa.Doc, fa.F, fa.allowed, fa.log_status, fa.slug, fa.save_catalog, fa.save_api

# UK Crown copyright material is what the Open Government Licence covers, so a Crown copyright line is the
# licence statement, not a third-party flag (pages crediting other owners are still dropped)
fed.GOV_OWNER = re.compile(fed.GOV_OWNER.pattern + r"|crown", re.I)

LICENCES = {
    "ogl": dict(license="OGL-UK-3.0", tier="A",
                evidence="UK Open Government Licence v3.0 (attribution). HSE copyright page "
                         "(https://www.hse.gov.uk/help/copyright.htm, read 2026-12-04): preferred acknowledgement "
                         "\"Contains public sector information published by the Health and Safety Executive and "
                         "licensed under the Open Government Licence\".",
                doc_rx=r"Open Government Licence"),
    "ogl-govuk": dict(license="OGL-UK-3.0", tier="A",
                      evidence="UK Open Government Licence v3.0. GOV.UK terms and conditions "
                               "(https://www.gov.uk/help/terms-conditions, read 2026-12-04): content is available under "
                               "the Open Government Licence except where otherwise stated; other owners are credited.",
                      doc_rx=r"Open Government Licence"),
    "cc-by-4.0-nsw": dict(license="CC-BY-4.0", tier="A",
                          evidence="NSW Government energy website copyright page (https://www.energy.nsw.gov.au/copyright, "
                                   "read 2026-12-04): material is licensed under the \"Creative Commons Attribution 4.0 "
                                   "licence\", with listed exceptions (logos, third-party material).",
                          doc_rx=r"Creative Commons"),
    "cc-by-3.0-us": dict(license="CC-BY-3.0-US", tier="A",
                         evidence="Socratic Electronics index page (https://www.ibiblio.org/kuphaldt/socratic/, read "
                                  "2026-12-04): \"Socratic Electronics by Tony R. Kuphaldt is licensed under a Creative "
                                  "Commons Attribution 3.0 United States License\".", doc_rx=r"Creative Commons Attribution"),
}


def license_for(d, ex):
    """Licence comes from the source definition; the document is searched for its own statement as confirmation."""
    lic = LICENCES[d.meta["lic"]]
    # the document's own copyright page is removed from the text, so the statement is also looked for there
    text = ex.get("text", "") + "\n" + "\n".join(str(x[1]) for x in ex.get("dropped_copyright", []) if len(x) > 1)
    m = re.search(lic["doc_rx"], text)
    ev = lic["evidence"]
    if lic.get("require_doc"):
        # licence differs from document to document: the statement must be in the document itself, and a
        # non-commercial or no-derivatives statement anywhere in it excludes the document
        bad = re.search(lic["bad_rx"], text)
        if not m or bad:
            why = ("document carries: " + re.sub(r"\s+", " ", text[max(0, bad.start() - 100): bad.end() + 120])) if bad \
                else "no CC BY 4.0 statement found in the document"
            return ("C", "not confirmed", ev + " Excluded: " + why, "no open-licence statement in document")
    if m:
        ev += " Document text: \"" + re.sub(r"\s+", " ", text[max(0, m.start() - 120): m.end() + 160]).strip() + "\""
    return (lic["tier"], lic["license"], ev, "statement in document" if m else "publisher licence page")


fa.license_for = license_for

# ============================================================================= UK HSE guidance (HSG and L series)
HSE = "https://www.hse.gov.uk/pubns/books/"
HSE_OUT = re.compile(
    r"chlorine|quarr|agricultur|farm|diving|railway|offshore|explosive|genetically|woodwork|abrasive wheels|"
    r"docks|mines?\b|shipbuild|foundr|rubber|motor vehicle repair|ionising|radiation|pesticide|fairground|"
    r"zoo|leisure diving|biological agents|major accident|pipelines|petrol|carriage|tunnel|seating|"
    r"cyanide|ammonium nitrate|ethylene oxide|acetylene|organic peroxide|nitrate|cellar|drum|chemical warehous|"
    r"children|catering|kiln|printing|laundr|scaffold|demolition|construction \(design|adventure|caving|rider|"
    r"motorsport|dockwork|papermaking|pottery|borehole|sawmill|aircraft|food and drink|stonemasonry|music|"
    r"power presses|ship and shore|dive sites|steel and other metal|deceased|chemical (industry|reaction)|"
    r"fumigation|cellular plastics|construction sites|in construction|process safety indicators|"
    r"small and medium-sized firms in the chem|remote diagnosis of manufacturing", re.I)
HSE_KEEP = re.compile(r"permit-to-work", re.I)


def discover_hse():
    rows = []
    for series, index in (("HSG", "index-hsg-ref.htm"), ("L", "index-legal-ref.htm")):
        html = fed.get_html(HSE + index)
        for href, title in re.findall(r'href="((?:hsg|l)\d+[a-z]?\.htm)"[^>]*>([^<]{3,200})</a>', html or "", re.I):
            page = HSE + href
            ph = fed.get_html(page) or ""
            pdfs = sorted(set(urljoin(page, h) for h in re.findall(r'href="([^"]+\.pdf)"', ph, re.I)))
            rows.append(dict(series=series, title=re.sub(r"\s+", " ", title).strip(), page=page, pdfs=pdfs))
            print(f"[hse] {len(rows)} {title[:60]} -> {len(pdfs)} pdf", flush=True)
    save_api("hse", rows)
    return catalog_hse()


def catalog_hse():
    docs = []
    for line in open(os.path.join(RAW, "api", "hse.jsonl")):
        r = json.loads(line)
        screen = "keep"
        if not r["pdfs"]:
            screen = "out:no free PDF on the publication page"
        elif HSE_OUT.search(r["title"]) and not HSE_KEEP.search(r["title"]):
            screen = "out:industry or hazard outside building operations"
        for i, u in enumerate(r["pdfs"] or [""]):
            name = unquote(u.rsplit("/", 1)[-1])[:-4] if u else slug(r["title"])[:40]
            docs.append(Doc(f"{GROUP}/hse_{slug(name)}", "hse", r["title"] + (f" (file {i + 1})" if len(r["pdfs"]) > 1 else ""),
                            u, "UK Health and Safety Executive", topics=[r["title"]], screen=screen, landing=r["page"],
                            meta=dict(lic="ogl", series=r["series"])))
    return save_catalog("hse", docs)


# ============================================================================= GOV.UK property / FM standards
GOVUK_PUBS = [
    "/government/publications/facilities-management-standards-for-govs-004-property",
    "/government/publications/government-standard-for-property-govs-004",
    "/government/publications/governance-and-management-frameworks-for-govs-004-property",
    "/government/publications/strategic-asset-management-plans-samps-handbook",
    "/government/publications/government-property-data-standard",
    "/government/publications/government-property-sustainability-strategy",
    "/government/publications/the-government-workplace-design-guide",
    "/government/publications/intelligent-client-roles-functional-guidance",
    "/government/publications/net-zero-estate-playbook",
    "/government/publications/continuous-improvement-assessment-framework",
    "/government/publications/bb93-acoustic-design-of-schools-performance-standards",
    "/government/publications/building-bulletin-100-design-for-fire-safety-in-schools",
    "/government/publications/building-bulletin-101-ventilation-for-school-buildings",
]


def discover_govuk():
    docs, rows = [], []
    for path in GOVUK_PUBS:
        u = "https://www.gov.uk/api/content" + path
        if not allowed(u):
            log_status(f"{GROUP}/<govuk>", "robots_disallowed", u)
            continue
        r = F.get(u)
        if r.status_code != 200:
            log_status(f"{GROUP}/<govuk>", "http_error", u)
            continue
        j = r.json()
        org = ", ".join(o.get("title", "") for o in j.get("links", {}).get("organisations", [])) or "UK Government"
        atts = [a for a in j.get("details", {}).get("attachments", []) if a.get("content_type") == "application/pdf"]
        rows.append(dict(path=path, title=j.get("title"), organisations=org, first_published=j.get("first_published_at"),
                         attachments=[dict(title=a.get("title"), url=a.get("url")) for a in atts]))
        for a in atts:
            docs.append(Doc(f"{GROUP}/govuk_{slug(a.get('title') or a['url'].rsplit('/', 1)[-1])}", "govuk",
                            a.get("title") or j.get("title"), a["url"], org, date=(j.get("first_published_at") or "")[:10],
                            topics=[j.get("title") or ""], landing="https://www.gov.uk" + path, meta=dict(lic="ogl-govuk")))
    save_api("govuk", rows)
    return save_catalog("govuk", docs)


# ============================================================================= NSW Government energy guides
NSW = "https://www.energy.nsw.gov.au"
NSW_PAGES = [
    "/business-and-industry/guides/technology-guides/heating-ventilation-and-air-conditioning-hvac-guide",
    "/business-and-industry/guides/technology-guides/compressed-air-guide",
    "/business-and-industry/guides/technology-guides/industrial-refrigeration-guide",
    "/business-and-industry/guides/technology-guides/energy-efficient-lighting-guide",
    "/business-and-industry/guides/technology-guides/voltage-optimisation-guide",
    "/business-and-industry/guides/technology-guides/battery-storage-guide",
    "/business-and-industry/guides-business-and-industry/electricity-metering-and-monitoring-guide",
    "/business-and-industry/guides-business-and-industry/gas-metering-and-monitoring-guide",
    "/business-and-industry/guides/net-zero-business-guide",
]


def discover_nsw():
    docs = []
    for path in NSW_PAGES:
        html = fed.get_html(NSW + path) or ""
        tm = re.search(r"<title>([^<|]+)", html)
        ptitle = tm.group(1).strip() if tm else path.rsplit("/", 1)[-1]
        for h in sorted(set(re.findall(r'href="([^"]+\.pdf)[^"]*"', html, re.I))):
            u = urljoin(NSW + path, h)
            name = unquote(u.rsplit("/", 1)[-1])[:-4]
            docs.append(Doc(f"{GROUP}/nsw_{slug(name)}", "nsw", f"{ptitle}: {name}", u, "NSW Government (Australia)",
                            topics=[ptitle], landing=NSW + path, meta=dict(lic="cc-by-4.0-nsw"),
                            notes="title is the guide page title plus the file name"))
    return save_catalog("nsw", docs)


# ============================================================================= Kuphaldt ModEL learning modules
MODEL = "https://www.ibiblio.org/kuphaldt/socratic/model/"
LICENCES["cc-by-4.0-model"] = dict(
    license="CC-BY-4.0", tier="A",
    evidence="Modular Electronics Learning project index (https://www.ibiblio.org/kuphaldt/socratic/model/index.html, "
             "read 2026-12-05): \"These documents and all related files are copyrighted works, but licensed under the "
             "Creative Commons Attribution 4.0 International Public License. A copy of this license is found in the "
             "last Appendix of every learning module.\"",
    doc_rx=r"licensed under the\s+Creative Commons Attribution 4")
# modules kept, by file name: electricity for maintenance, motors and drives, protection, relay and PLC control,
# sensors and measurement, control loops, control networks. Out: electronics design, radio, digital design,
# utility line protection, circuit simulation, programming languages, course paperwork.
MODEL_KEEP = set("""trademath matterenergy vir sourceload components switch connect ohm diagnostic mm overcurrent series
parallel kvl kcl seriesparallel qual bridge tips em cl capacitor inductor relay dcmotor sensors metrology ac
phasor_measure rxz powerfactor ac_s ac_p ac_sp transformer polyphase polyphase_transformer noise grid hazards acgen
acmotor breaker acstarter vfd pt_ct prot_relay 50_51_relay 86_relay psprotect pwm dc2ac ladderlogic digital
analogdigital sigref daq serialcomm 232_422_485 ethernet tcpip iot modbus cybersecurity program plc plc_io
plc_discrete plc_counter plc_timer plc_seq plc_math plc_analog plc_comms introinst analoginst closedloop pid""".split())


def discover_model():
    idx = os.path.join(RAW, "api", "model_index.html")
    if not os.path.exists(idx):
        open(idx, "w").write(fed.get_html(MODEL + "index.html"))
    t = re.sub(r"<!--.*?-->", "", open(idx).read(), flags=re.S)
    sec, docs, seen = "", [], set()
    for m in re.finditer(r"<h[1-4][^>]*>(.*?)</h[1-4]>|<a\s+href=\"([^\"]+\.pdf)\"[^>]*>(.*?)</a>", t, re.S | re.I):
        if m.group(1) is not None:
            sec = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip()
            continue
        href, title = m.group(2), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(3))).strip()
        if href in seen:                                  # a module can be listed under two sections
            continue
        seen.add(href)
        name = href[:-4]
        if not name.startswith("mod_"):
            screen = "out:course paperwork, software manual or schematic, not a learning module"
        elif name[4:] not in MODEL_KEEP:
            screen = "out:electronics, radio, digital design or utility protection, outside building operations"
        else:
            screen = "keep"
        docs.append(Doc(f"{GROUP}/model_{slug(name)}", "model", title, MODEL + href, "Tony R. Kuphaldt (ibiblio)",
                        topics=[sec], screen=screen, landing=MODEL + "index.html", meta=dict(lic="cc-by-4.0-model", section=sec)))
    return save_catalog("model", docs)


# Chapters that are the same in every module (or are frame-by-frame animations) are cut before extraction, so
# that 78 copies of the same pages do not enter the corpus. The licence statement on the copyright page stays.
MODEL_DROP = re.compile(r"^(Animations?|Problem-Solving Strategies|Instructional philosophy|Tools used|"
                        r"Creative Commons License|References|Version history|Index|Recommended practices)\b", re.I)
_extract_one = fa.extract_one


def model_pages(doc):
    """Pages to keep: all pages outside outline entries (levels 1-2) whose title matches MODEL_DROP."""
    toc = [(lvl, title.strip(), page) for lvl, title, page in doc.get_toc() if lvl <= 2]
    drop = set()
    for i, (lvl, title, page) in enumerate(toc):
        if not MODEL_DROP.match(title):
            continue
        end = next((p for l, _, p in toc[i + 1:] if l <= lvl), doc.page_count + 1)
        drop.update(range(page, end))
    return [p - 1 for p in range(1, doc.page_count + 1) if p not in drop]


def extract_one(args):
    kind, path, out = args
    if os.sep + "model" + os.sep not in path or kind != "pdf":
        return _extract_one(args)
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(path):
        return out
    import pymupdf
    doc = pymupdf.open(path)
    keep = model_pages(doc)
    n_all = doc.page_count
    doc.select(keep)
    part = out + f".{os.getpid()}.pages.pdf"
    doc.save(part)
    doc.close()
    r = fed.extract((kind, part))
    os.remove(part)
    r["pages_cut_as_common_chapters"] = n_all - len(keep)
    tmp = out + f".{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(r, f, ensure_ascii=False)
    os.replace(tmp, out)
    return out


fa.extract_one = extract_one

# ============================================================================= Cleynen, Engineering Thermodynamics
LICENCES["cc-by-sa-4.0-cleynen"] = dict(
    license="CC-BY-SA-4.0", tier="A-SA",
    evidence="Book site (https://thermodynamicsbook.com/, read 2026-12-05): \"2025 International edition with SI "
             "units, translated from the 3rd edition of the French original Thermodynamique de l'ingenieur and "
             "licensed as Creative Commons by-sa\" (link to CC BY-SA 4.0). The site's robots.txt states "
             "\"Content-Signal: ai-train=yes\".",
    doc_rx=r"Creative Commons|CC[- ]by-sa")


def discover_cleynen():
    return save_catalog("cleynen", [Doc(
        f"{GROUP}/cleynen_engineering_thermodynamics", "cleynen", "Engineering Thermodynamics (2025 international edition)",
        "https://thermodynamicsbook.com/thermodynamics-free-textbook.pdf", "Olivier Cleynen", topics=["thermodynamics"],
        landing="https://thermodynamicsbook.com/", meta=dict(lic="cc-by-sa-4.0-cleynen"))])


# ============================================================================= International Energy Agency reports
# Licence is per report. A report is listed only if its page states CC BY 4.0 in its structured data, and it is
# kept in the text file only if the PDF itself carries a CC BY 4.0 statement and no non-commercial statement.
LICENCES["cc-by-4.0-iea"] = dict(
    license="CC-BY-4.0", tier="A", require_doc=True,
    evidence="IEA report page states \"license\": \"https://creativecommons.org/licenses/by/4.0/\" in its structured "
             "data (read 2026-12-05). IEA Notice for CC-licensed Content (https://www.iea.org/terms/creative-commons-"
             "cc-licenses, read 2026-12-05, copy in raw/open_b/policy/): credit the IEA (\"IEA 202[X]; [Title name], "
             "[URL], License: CC BY 4.0\"); components attributed to a third party and all photographs are not "
             "licensed; no IEA logo or cover image; a derived work must carry the IEA's disclaimer that it is not "
             "endorsed by the IEA.",
    doc_rx=r"CC\s*BY\s*4\.0|Creative Commons Attribution 4\.0",
    bad_rx=r"CC\s*BY[- ]NC|NonCommercial|Non-Commercial|CC\s*BY[- ]ND|NoDerivatives")
IEA_KEEP = re.compile(
    r"building|heat-pump|space-heating|heating-and-cooling|heating-without|cooling|district-(heat|energy)|"
    r"demand-(response|flexib)|grid-interactive|energy-management|motor-driven|lighting|appliance|"
    r"energy-efficiency-20\d\d|energy-efficiency-market-report|multiple-benefits|digitalisation-and-energy|"
    r"energy-and-ai|energy-savings|energy-service-compan|energy-efficiency-policy-toolkit|"
    r"energy-efficiency-indicators|energy-efficiency-and-behaviour|co-generation", re.I)
IEA_OUT = re.compile(
    r"-by-2030|by-2025|vehicle|cooling-on-the-move|building-(a|the)-|ccus|ccs|patent|market-report-2016-energy-efficiency-in-china|"
    r"capacity-building|-in-(china|india|armenia|azerbaijan|moldova|southeast-asia|east-asia|russia|canada|latin-america|"
    r"south-africa|ukraine)|-for-(india|south-africa|latin-america)|globalabc-regional|association-of-southeast|"
    r"sustainable-affordable-cooling-can|public-electricity-production|air-pollution|rebuilding-ukraine", re.I)


def discover_iea():
    lst = os.path.join(RAW, "api", "iea_report_urls.json")
    urls = json.load(open(lst))                   # report pages from the site's sitemap (sitemap-reports.xml)
    docs, rows = [], []
    for u in urls:
        name = u.rstrip("/").rsplit("/", 1)[-1]
        if not IEA_KEEP.search(name) or IEA_OUT.search(name):
            rows.append(dict(url=u, screen="out:title outside building energy use and operation"))
            continue
        html = fed.get_html(u) or ""
        ld = None
        for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
            try:
                j = json.loads(blob)
            except ValueError:
                continue
            if isinstance(j, dict) and j.get("@type") in ("Report", "Article", "CreativeWork") and j.get("hasPart"):
                ld = j
        if not ld:
            rows.append(dict(url=u, screen="out:no report file listed on the page"))
            continue
        part = ld["hasPart"][0] if isinstance(ld["hasPart"], list) else ld["hasPart"]
        row = dict(url=u, title=ld.get("name") or ld.get("headline") or name, licence=ld.get("license", ""),
                   pdf=part.get("contentUrl", ""), date=(ld.get("datePublished") or "")[:10])
        if "creativecommons.org/licenses/by/4.0" not in row["licence"]:
            row["screen"] = "out:page does not state CC BY 4.0 (" + (row["licence"][-40:] or "no licence field") + ")"
        elif not row["pdf"].lower().endswith(".pdf"):
            row["screen"] = "out:no PDF file"
        else:
            row["screen"] = "keep"
        rows.append(row)
        print(f"[iea] {len(rows)} {row['screen'][:30]:30s} {row['date']} {row['title'][:60]}", flush=True)
        if "title" in row and row["pdf"]:
            docs.append(Doc(f"{GROUP}/iea_{slug(name)[:80]}", "iea", row["title"], row["pdf"], "International Energy Agency",
                            date=row["date"], topics=[name], screen=row["screen"], landing=u, meta=dict(lic="cc-by-4.0-iea")))
    save_api("iea", rows)
    return save_catalog("iea", docs)


# ============================================================================= via the Internet Archive
# Two publishers allow crawlers in robots.txt but their servers reset or refuse every non-browser client
# (energy.gov.au: connection reset; osha.gov: HTTP 403). As for the VA documents in Phase A, the copies held by
# the Internet Archive are used instead; the live site is not requested. The latest capture of each file is taken.
def wayback_latest(pattern):
    r = F.get("http://web.archive.org/cdx/search/cdx", params=dict(
        url=pattern, output="json", filter="statuscode:200", fl="original,timestamp,mimetype,length", limit="5000"))
    best = {}
    for orig, ts, mime, length in r.json()[1:]:
        if "?" in orig:
            continue
        key = re.sub(r"^https?://(www\.)?", "", orig).rstrip("/")
        if key not in best or ts > best[key][1]:
            best[key] = (orig, ts, mime)
    return best


LICENCES["cc-by-4.0-ausgov"] = dict(
    license="CC-BY-4.0", tier="A",
    evidence="energy.gov.au copyright page (https://www.energy.gov.au/copyright, read in a browser 2026-12-05): "
             "\"With the exception of the Commonwealth Coat of Arms and where otherwise noted, Commonwealth copyright "
             "material on this website is licensed under a Creative Commons Attribution 4.0 International (CC BY 4.0).\" "
             "File taken from the Internet Archive copy of the publisher's file.",
    doc_rx=r"Creative Commons")
LICENCES["pd-usgov-dol"] = dict(
    license="PD-USGov", tier="A",
    evidence="OSHA Technical Manual, U.S. Department of Labor. DOL copyright page "
             "(https://www.dol.gov/general/aboutdol/copyright, read in a browser 2026-12-05): \"Materials created by "
             "the federal government are generally part of the public domain and may be used, reproduced and "
             "distributed without permission\"; content of others is marked with a copyright notice. 17 U.S.C. 105. "
             "Page taken from the Internet Archive copy.",
    doc_rx=r"public domain")
OTM_OUT = re.compile(r"oil well|petroleum refin|robot|laser|excavation|demolition|steel erection|polymer matrix|"
                     r"controlling lead|notices? of change|table of contents|shipyard|logging|ethanol processing", re.I)


def discover_ausgov():
    best = wayback_latest("energy.gov.au/sites/default/files/hvac-factsheet*")
    save_api("ausgov", [dict(original=o, timestamp=ts, mime=m) for o, ts, m in best.values()])
    docs = []
    for orig, ts, mime in sorted(best.values()):
        name = orig.rsplit("/", 1)[-1][:-4]
        title = name.replace("hvac-factsheet-", "HVAC factsheet: ").replace("-", " ")
        docs.append(Doc(f"{GROUP}/ausgov_{slug(name)}", "ausgov", title, f"https://web.archive.org/web/{ts}id_/{orig}",
                        "Australian Government, Department of Climate Change, Energy, the Environment and Water",
                        topics=["HVAC"], landing=orig, notes=f"Internet Archive capture {ts}",
                        meta=dict(lic="cc-by-4.0-ausgov", original=orig, wayback=ts)))
    return save_catalog("ausgov", docs)


def discover_osha():
    best = wayback_latest("osha.gov/otm/*")
    save_api("osha", [dict(original=o, timestamp=ts, mime=m) for o, ts, m in best.values()])
    docs = []
    for orig, ts, mime in sorted(best.values()):
        if "/chapter-" not in orig:
            continue
        name = orig.split("/otm/", 1)[1].replace("/", "_")
        docs.append(Doc(f"{GROUP}/osha_otm_{slug(name)}", "osha", "OSHA Technical Manual, " + name.replace("_", " "),
                        f"https://web.archive.org/web/{ts}id_/{orig}", "U.S. Occupational Safety and Health Administration",
                        kind="html", topics=["occupational safety"], landing=orig, notes=f"Internet Archive capture {ts}",
                        meta=dict(lic="pd-usgov-dol", original=orig, wayback=ts)))
    return save_catalog("osha", docs)


def catalog_osha():
    """After download: take each chapter's title from the page and screen out chapters outside building work."""
    docs = fa.load_catalog("osha")
    for d in docs:
        p = fa.local_path(d)
        if not os.path.exists(p):
            continue
        heads = [l[3:].strip() for l in fed.extract_html(p)["text"].split("\n") if l.startswith("## ")]
        sec = next((h for h in heads if "Section" in h and "Chapter" in h), "")
        name = next((h for h in heads if h != sec and "Technical Manual" not in h), "")
        if name:
            d.title = ("OSHA Technical Manual, " + re.sub(r".*(Section [IVX]+: Chapter \d+).*", r"\1", sec) + ": " + name)[:200]
        d.screen = "out:chapter on an industry or hazard outside building operations" if OTM_OUT.search(d.title) else "keep"
    return save_catalog("osha", docs)


fa.DISCOVER.clear()
fa.DISCOVER.update({"hse": discover_hse, "govuk": discover_govuk, "nsw": discover_nsw, "model": discover_model,
                    "cleynen": discover_cleynen, "iea": discover_iea, "ausgov": discover_ausgov, "osha": discover_osha})
globals_for_catalog = {"catalog_hse": catalog_hse, "catalog_osha": catalog_osha}
fa.__dict__.update(globals_for_catalog)       # lets `open_b.py catalog hse` find the offline rebuild

def strip_common_model(min_docs=10, min_len=60):
    """ModEL modules share introductory and question-section paragraphs word for word. A line of at least
    min_len characters that occurs in min_docs or more modules is common text and is removed from all of them."""
    import collections
    path = os.path.join(ROOT, "text", GROUP + ".jsonl")
    rows = [json.loads(l) for l in open(path)]
    cnt = collections.Counter()
    for r in rows:
        if r["id"].startswith(f"{GROUP}/model_"):
            cnt.update(set(x.strip() for x in r["text"].split("\n") if len(x.strip()) >= min_len))
    common = {x for x, c in cnt.items() if c >= min_docs}
    removed = total = 0
    for r in rows:
        if not r["id"].startswith(f"{GROUP}/model_"):
            continue
        total += len(r["text"])
        kept = [x for x in r["text"].split("\n") if x.strip() not in common]
        text = "\n".join(kept)
        r["notes"] = (r.get("notes") or "") + f" common module text removed: {len(r['text']) - len(text)} chars"
        removed += len(r["text"]) - len(text)
        r["text"], r["n_chars"] = text, len(text)
    with open(path + ".tmp", "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(path + ".tmp", path)
    print(f"[model] {len(common)} common lines; removed {removed / 1e6:.2f}M of {total / 1e6:.2f}M chars", flush=True)


if __name__ == "__main__":
    fa.main()
    if sys.argv[1:2] == ["extract"]:
        strip_common_model()
