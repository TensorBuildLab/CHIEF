"""LibreTexts Workforce library: trade textbooks and courses (licence stated per page).

Why this host: several open trade books are published on Pressbooks networks that refuse the project crawler
(HTTP 403), and BCcampus excludes AI use in its robots.txt. LibreTexts hosts its own copies of some of them and
its robots.txt (read 2026-12-05) allows content pages with "Crawl-delay: 5"; it disallows only operational paths
(/Special:, /Template:, /User:, /deki/, /@...). The crawler therefore:
  1. takes the page list from the site's sitemap.xml (14,543 addresses),
  2. keeps the pages under the book roots listed in BOOKS (screen by book, recorded below),
  3. reads each page once, 5 seconds apart, with the identified User-Agent,
  4. reads the licence from the page's own tags (license:ccby, licenseversion:40, ...) and keeps only CC BY,
     CC BY-SA and public-domain pages. If the first three pages of a book all carry a non-open tag (for
     example ccbync), the rest of the book is not requested.
The page's "description" field is a machine-written summary added by LibreTexts and is not used; only the body
text written by the authors is taken.

    python libretexts.py crawl      resumable; raw pages in data/chief/raw/open_b/libretexts/pages/
    python libretexts.py build      -> data/chief/text/open_b_libretexts.jsonl (one record per book)
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys
import time
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import federal as fed  # noqa: E402
from common import ROOT  # noqa: E402

HOST = "https://workforce.libretexts.org"
D = os.path.join(ROOT, "raw", "open_b", "libretexts")
OUT = os.path.join(ROOT, "text", "open_b_libretexts.jsonl")
DELAY = 5.0
OPEN = {"ccby": "CC-BY", "ccbysa": "CC-BY-SA", "publicdomain": "PD", "pd": "PD"}

# book roots kept (path after the host, decoded). Out: IT, culinary, corrections, hospitality, real estate,
# irrigation, wastewater plant operation, construction management, additive manufacturing, metal fabrication.
BOOKS = [
    "Bookshelves/Electronics_Technology/Electrical_Fundamentals_Competency_(Industry_Training_Authority_of_BC)",
    "Bookshelves/Electronics_Technology/Hydraulics_and_Electrical_Control_of_Hydraulic_Systems_(Pytel)",
    "Bookshelves/Electronics_Technology/Troubleshooting_Motors_and_Controls_(Dickson-Self)",
    "Bookshelves/Electronics_Technology/Trigonometry_and_Single_Phase_AC_Generation_for_Electricians_(Flinn)",
    "Bookshelves/Construction/Building_Maintenance_and_Construction_-_Tools_and_Maintenance_Tasks_(Rutherford)",
    "Bookshelves/Construction/Health_and_Safety_in_Canadian_Workplaces_(Foster_and_Barnetson)",
    "Bookshelves/Safety_and_Emergency_Management/Workplace_Safety_for_US_Workers_-_A_Practical_Guide_for_Understanding_Safety_and_Health_Programs_for_Skilled_Labor_Professionals",
    "Bookshelves/Safety_and_Emergency_Management/Workplace_Safety_for_US_Workers_-_Workbook",
    "Bookshelves/Water_Systems_Technology/Water_135:_Water_Quality",
    "Bookshelves/Water_Systems_Technology/Water_140:_Water_Distribution_Operator_I_(Alvord)",
    "Bookshelves/Water_Systems_Technology/Water_141:_Water_Distribution_Operator_II_(Alvord)",
    "Bookshelves/Manufacturing/Basic_Blueprint_Reading_(Costin)",
    "Bookshelves/Manufacturing/Fundamentals_-_Drawings_and_Specifications",
    "Courses/Sacramento_City_College/MET_256_-_Fundamentals_of_Instruments_and_Electricity_(Gentry)",
    "Courses/Coalinga_College/Introduction_to_Residential_HVAC_Level_1",
]
# Decided after the crawl (2026-12-05), applied in build():
#   SKIP  book is already in the corpus, so it is not written again
#   HOLD  the book was first published on BCcampus Pressbooks, whose robots.txt carries "ai-train=no". The copy on
#         LibreTexts is CC BY and readable, but the first publisher's stated wish is the opposite, so these books go
#         to a separate file (open_b_libretexts_held.jsonl) that nothing reads until the PI decides.
SKIP = {
    "Building_Maintenance_and_Construction_-_Tools_and_Maintenance_Tasks_(Rutherford)":
        "already in corpus v1 (group oer, source umn_otl_building_maintenance); 56% of its long lines are identical",
    "MET_256_-_Fundamentals_of_Instruments_and_Electricity_(Gentry)":
        "the 37 CC BY pages repeat the Electrical Fundamentals book (95% of long lines); the other 132 pages are "
        "Kuphaldt's Lessons in Electric Circuits under GNU FDL, already in corpus v1",
    "Workplace_Safety_for_US_Workers_-_Workbook":
        "after platform pages are removed only one quiz page without answers is openly tagged",
}
HOLD = {
    "Electrical_Fundamentals_Competency_(Industry_Training_Authority_of_BC)",
    "Fundamentals_-_Drawings_and_Specifications",
    "Trigonometry_and_Single_Phase_AC_Generation_for_Electricians_(Flinn)",
}
HELD = OUT.replace(".jsonl", "_held.jsonl")
# pages added by the platform or holding no subject matter
PLATFORM = re.compile(r"^(InfoPage|TitlePage|Front Matter|Back Matter|Table of Contents|Licensing|Detailed Licensing|"
                      r"Index|Glossary|Home|Program Page|Chapters|\d+: Chapters|About the Authors?|Acknowledge?ments.*|"
                      r"Untitled Page.*)$")
# already in corpus v1 (group oer), not repeated here
IN_V1 = ["Bookshelves/HVAC_and_Power_Plant_Operations/Basic_HVAC_(Lee)",
         "Bookshelves/HVAC_and_Power_Plant_Operations/Sim_Labs_for_Thermodynamics_and_Thermal_Power_Plant_Simulator_(Beyenir_and_Boskovic)"]

F = fed.F
F.delay = DELAY


def book_of(url):
    p = unquote(url[len(HOST) + 1:])
    for b in BOOKS:
        if p == b or p.startswith(b + "/"):
            return b
    return None


def page_list():
    sm = os.path.join(D, "sitemap.xml")
    if not os.path.exists(sm):
        os.makedirs(D, exist_ok=True)
        open(sm, "w").write(F.get(HOST + "/sitemap.xml").text)
    locs = re.findall(r"<loc>([^<]+)</loc>", open(sm).read())
    by = collections.defaultdict(list)
    for u in locs:
        b = book_of(u)
        if b:
            by[b].append(u)
    return {b: sorted(v, key=lambda u: unquote(u)) for b, v in by.items()}


def parse(html):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, "lxml")
    holder = s.find(id="pageTagsHolder")
    tags = []
    if holder:
        try:
            tags = json.loads(holder.get_text())
        except ValueError:
            tags = re.findall(r'"([^"]+)"', holder.get_text())
    tag = {t.split(":", 1)[0]: t.split(":", 1)[1] for t in tags if ":" in t and not t.startswith("source")}
    title = s.find("meta", attrs={"name": "twitter:title"})
    title = title["content"] if title else (s.title.get_text() if s.title else "")
    main = s.select_one("section.mt-content-container")
    parts = []
    if main:
        for t in main.find_all(["script", "style", "nav", "footer", "form", "button"]):
            t.decompose()
        # the last five hold the list of sub-pages with the first sentences of each, which repeat the sub-pages
        for cls in ("autoattribution", "mt-guide-tabs-selector", "glossarizer", "mt-sortable-listings-container",
                    "mt-guide-listings", "mt-topic-hierarchy-listings", "mt-listing-detailed", "mt-category-container",
                    "mt-subpage-listings-container"):
            for t in main.find_all(class_=re.compile(cls)):
                t.decompose()
        for el in main.find_all(["h1", "h2", "h3", "h4", "h5", "p", "li", "td", "th", "dt", "dd", "pre"]):
            if el.find(["p", "li", "td"]):
                continue
            t = el.get_text(" ", strip=True)
            t = re.sub(r"\\\(\\PageIndex\{(\d+)\}\\\)", r"\1", t)     # figure numbers are written as a macro
            if t:
                parts.append(("## " if el.name in ("h1", "h2", "h3", "h4", "h5") else "") + t)
    flags = [fed.copyright_flag(p) for p in parts]
    text = "\n".join(p for p, f in zip(parts, flags) if not f)
    return dict(title=title, license=tag.get("license", ""), licenseversion=tag.get("licenseversion", ""),
                author=[t.split(":", 1)[1] for t in tags if t.startswith(("authorname:", "author@"))][:6] +
                       [t[7:] for t in tags if t.startswith("author@")][:3],
                source=[t for t in tags if t.startswith("source")][:4],
                cc_link=(re.search(r"creativecommons\.org/(?:licenses|publicdomain)/[a-z\-]+/[\d.]+", html) or [""])[0],
                text=text, dropped_copyright=sum(1 for f in flags if f))


def crawl():
    os.makedirs(os.path.join(D, "pages"), exist_ok=True)
    ppath = os.path.join(D, "pages.jsonl")
    done = {}
    if os.path.exists(ppath):
        for l in open(ppath):
            r = json.loads(l)
            if "error" not in r:
                done[r["url"]] = r
    books = page_list()
    print({b.rsplit("/", 1)[-1][:40]: len(v) for b, v in books.items()}, flush=True)
    for b, urls in books.items():
        closed = 0
        for i, u in enumerate(urls):
            r = done.get(u)
            if r is None:
                if os.path.exists(os.path.join(D, "STOP")):
                    print("STOP file found", flush=True)
                    return
                if i >= 3 and closed >= 3 and closed == i:
                    r = dict(url=u, book=b, skipped="first three pages of the book are not openly licensed")
                else:
                    if not fed.allowed(u):
                        r = dict(url=u, book=b, error="robots")
                    else:
                        try:
                            resp = F.get(u)
                            if resp.status_code != 200:
                                r = dict(url=u, book=b, error=f"http {resp.status_code}")
                            else:
                                h = hashlib.sha256(u.encode()).hexdigest()[:16]
                                with open(os.path.join(D, "pages", h + ".html"), "w", encoding="utf-8") as f:
                                    f.write(resp.text)
                                p = parse(resp.text)
                                r = dict(url=u, book=b, file=h + ".html", fetched=time.strftime("%Y-%m-%d"),
                                         n_chars=len(p["text"]), **{k: v for k, v in p.items() if k != "text"})
                        except Exception as e:
                            r = dict(url=u, book=b, error=repr(e)[:200])
                with open(ppath, "a") as f:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                done[u] = r
            if r.get("license") and r["license"] not in OPEN:      # an explicit non-open tag, e.g. ccbync
                closed += 1
        n_open = sum(1 for u in urls if done.get(u, {}).get("license") in OPEN)
        print(f"[{time.strftime('%m-%d %H:%M')}] {b.rsplit('/', 1)[-1][:60]}: {len(urls)} pages, {n_open} open", flush=True)
    print("crawl finished", flush=True)


def build():
    rows = {}
    for l in open(os.path.join(D, "pages.jsonl")):
        r = json.loads(l)
        if "error" not in r:
            rows[r["url"]] = r
    by = collections.defaultdict(list)
    for r in rows.values():
        by[r["book"]].append(r)
    n = chars = nh = 0
    with open(OUT + ".tmp", "w") as out, open(HELD + ".tmp", "w") as held:
        for b in BOOKS:
            pages = sorted(by.get(b, []), key=lambda r: unquote(r["url"]))
            lic = collections.Counter(r.get("license", "") or "(none)" for r in pages if "skipped" not in r)
            keep = [r for r in pages if r.get("license") in OPEN and r.get("n_chars", 0) > 0]
            name = b.rsplit("/", 1)[-1].replace("_", " ")
            print(f"{name[:70]:70s} pages {len(pages):4d}  licences {dict(lic)}  kept {len(keep)}")
            short = b.rsplit("/", 1)[-1]
            if short in SKIP:
                print("    not written: " + SKIP[short])
                continue
            if not keep:
                continue
            texts, seen = [], set()
            for r in keep:
                if PLATFORM.match(r["title"].strip()) or r["title"].strip() == name:
                    continue
                t = parse(open(os.path.join(D, "pages", r["file"]), encoding="utf-8").read())["text"]
                k = hashlib.sha256(t.encode()).hexdigest()
                if len(t) < 200 or k in seen:                 # listing pages and repeated pages
                    continue
                seen.add(k)
                texts.append(f"# {r['title']}\n{t}")
            text = "\n\n".join(texts)
            kinds = collections.Counter(OPEN[r["license"]] + "-" + (r.get("licenseversion") or "")[:1] + "." +
                                        (r.get("licenseversion") or "")[1:] for r in keep)
            licence = kinds.most_common(1)[0][0].rstrip(".-")
            sa = any(r["license"] == "ccbysa" for r in keep)
            ev = (f"LibreTexts Workforce page tags, read {keep[0]['fetched']}: {len(keep)} pages tagged "
                  + ", ".join(f"license:{k} ({v})" for k, v in collections.Counter(r['license'] for r in keep).items())
                  + f", licenseversion:{keep[0].get('licenseversion')}; licence link on the page: {keep[0].get('cc_link')}. "
                  + f"Pages of this book with another or no licence tag were left out ({sum(v for k, v in lic.items() if k not in OPEN)}).")
            src = sorted({s for r in keep for s in r.get("source", [])})[:3]
            rec = dict(id="open_b/libretexts_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:70], title=name,
                       url=HOST + "/" + b, publisher="LibreTexts Workforce (authors: " +
                       ", ".join(sorted({a for r in keep for a in r.get("author", [])})[:5]) + ")",
                       source="libretexts", license=licence, tier="A-SA" if sa else "A", license_evidence=ev,
                       licence_basis="licence tag on each page", notes="original source tags: " + "; ".join(src),
                       n_pages=len(texts), n_chars=len(text), text=text)
            if not texts:
                continue
            if short in HOLD:
                rec["hold"] = "first published on BCcampus Pressbooks (robots.txt: ai-train=no); awaiting PI decision"
                held.write(json.dumps(rec, ensure_ascii=False) + "\n")
                nh += 1
                print(f"    held: {len(text) / 4e3:.0f} k tokens")
                continue
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
            chars += len(text)
            print(f"    written: {len(texts)} pages, {len(text) / 4e3:.0f} k tokens")
    os.replace(OUT + ".tmp", OUT)
    os.replace(HELD + ".tmp", HELD)
    print(f"[done] {n} books, {chars / 4e6:.2f} M tokens -> {OUT}; {nh} held -> {HELD}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["crawl", "build", "list"])
    a = ap.parse_args()
    if a.cmd == "list":
        print({b.rsplit("/", 1)[-1][:50]: len(v) for b, v in page_list().items()})
    elif a.cmd == "crawl":
        crawl()
    else:
        build()
