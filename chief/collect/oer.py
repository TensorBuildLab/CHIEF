#!/usr/bin/env python
"""CHIEF collector: open educational resources ("oer") and O*NET ("onet").

Tier A (CC BY 4.0) sources, licence verified on the source at collection time:
  * Kuphaldt, Lessons In Industrial Instrumentation (LaTeX source v2.32, ibiblio)
  * Kuphaldt, Lessons In Electric Circuits Vol I DC / II AC / IV Digital (selected chapters, ibiblio HTML)
  * Rutherford / UH Maui College, Building Maintenance & Construction (Pressbooks EPUB)
  * Lee, Basic HVAC (BCcampus; LibreTexts Workforce mirror, opentextbc.ca is behind Cloudflare)
  * Beyenir & Boskovic, Sim Labs for Thermodynamics and Thermal Power Plant Simulator (LibreTexts)
  * OpenStax University Physics Vol 1-2 and College Physics 2e, thermo/fluids/electricity chapters,
    PINNED to the last commits before the 2026-03-19 relicensing to CC BY-NC-SA
  * O*NET 31.0 database (8 building-operations occupations) -> text/onet.jsonl + taxonomy/onet_tasks.json
Tier B (NC / unclear): URL manifest only (collect/manifest_oer_tierB.json), no text downloaded.

Usage: python -I oer.py [--only lii,lec,uh,hvac,simlabs,openstax,onet,tierb]
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import re
import string
import subprocess
import sys
import tarfile
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, TAXONOMY, Fetcher, Manifest, Record, sha256_file, write_text  # noqa: E402

from bs4 import BeautifulSoup, NavigableString, Tag, XMLParsedAsHTMLWarning  # noqa: E402
import warnings  # noqa: E402

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
from lxml import etree  # noqa: E402

GROUP = "oer"
HERE = os.path.dirname(os.path.abspath(__file__))
CHIEF = os.path.dirname(HERE)
FILES = os.path.join(ROOT, "raw", GROUP, "files")
CCBY = "https://creativecommons.org/licenses/by/4.0/"
F = Fetcher(delay=1.0)
MAN = Manifest(GROUP)
LOG = collections.defaultdict(list)          # source -> notes / failures for the report


def rel(p):
    return os.path.relpath(p, ROOT)


def ws(t):
    """Normalise whitespace while keeping paragraph breaks."""
    t = t.replace("\u00a0", " ").replace("\r", "")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


# --------------------------------------------------------------------------------------------
# Taxonomy (rule-based first pass, refined later)
# --------------------------------------------------------------------------------------------
KW = {
    "T1": r"chiller|boiler|air[- ]handl|\bahu\b|pump|\bfans?\b|duct|piping|pipe|heat exchanger|cooling tower|compressor|"
          r"refrigera|motor|transformer|plumbing|water heater|furnace|heat pump|hydronic|steam|condenser|evaporator|"
          r"electrical (service|system|panel)|breaker|lighting|fixture|thermodynamic|heat transfer|fluid|valve|"
          r"turbine|combustion|burner|hvac|heating|cooling|ventilat|three-phase|polyphase|wiring",
    "T2": r"control(ler|s|led| loop| system| valve)?|\bpid\b|setpoint|set point|feedback|sensor|transmitter|actuator|"
          r"thermostat|\bplc\b|ladder logic|relay|bacnet|modbus|4-20 ?ma|loop tuning|instrument|automation|"
          r"variable[- ]speed|\bvfd\b|drive|signal|calibrat|interlock|sequence of operation",
    "T3": r"\boperat(e|es|ing|ion|ions)\b|rounds|log ?sheet|readings?|start[- ]?up|shut[- ]?down|monitor(ing)?|gauge|"
          r"water treatment|blowdown|daily",
    "T4": r"maintenance|preventive|predictive|work orders?|repair|lubricat|spare parts|inventory|\bcmms\b|"
          r"replace|install|service (call|request)|inspect",
    "T5": r"troubleshoot|diagnos|\bfaults?\b|failure|symptom|malfunction|problem-solving|defect|abnormal",
    "T6": r"comfort|humidity|indoor air|air quality|\biaq\b|\bieq\b|occupant|odor|acoustic|noise|illuminance|"
          r"thermal comfort|psychrometr",
    "T7": r"energy|efficien|utility|\bkwh\b|kilowatt|demand charge|power factor|consumption|energy audit|savings|"
          r"meter(ing)?|\bbtu\b|benchmark",
    "T8": r"safety|hazard|\bppe\b|lockout|tagout|\bosha\b|\bcodes?\b|regulat|fire|permit|protective|shock|arc flash|"
          r"respirat|fall protection|ladder|first aid|explosi|toxic|compliance|standards?",
    "T9": r"emergency|outage|backup|generator|disaster|evacuat|alarm|contingenc|resilien|flood|freeze",
    "T10": r"commission|functional (test|performance)|acceptance test|test(ing)? and balanc|\btab\b|verification|"
           r"start-up test|loop check",
    "T11": r"budget|cost|capital|planning|schedul|contract|life[- ]cycle|procure|purchas|lease|leasing|estimate|"
           r"bid\b|financ|project",
    "T12": r"customer|tenant|occupant|staff|train(ing|s)?\b|communicat|supervis|courteous|employee|personnel|"
           r"meeting|negotiat|resident|teach",
    "T13": r"sustainab|carbon|emission|greenhouse|renewable|solar|recycl|environment|\bleed\b|waste|decarboni|"
           r"climate|green building|conservation",
    "T14": r"\bdata\b|network|software|database|computer|digital|protocol|ethernet|wireless|cyber|trend|fieldbus|"
           r"\bhart\b|spreadsheet|\bbim\b|\bgis\b|internet",
}
KWC = {k: re.compile(v, re.I) for k, v in KW.items()}


def guess_taxonomy(title, text, k=3, base=None):
    """Score keyword density; title hits weigh 5x. Returns up to k codes."""
    sc = {}
    n = max(len(text), 1)
    for c, rx in KWC.items():
        s = 5 * len(rx.findall(title or "")) + 1000.0 * len(rx.findall(text[:200000])) / n
        if s > 0:
            sc[c] = s
    out = [c for c, s in sorted(sc.items(), key=lambda x: -x[1]) if s >= 1.0][:k]
    if base:
        for b in base:
            if b not in out:
                out.append(b)
    return out or ["T1"]


ATTR = ("{title}{author} {publisher}. Licensed under CC BY 4.0 ({lic}). Source: {url}. "
        "Text extracted and reformatted by the CHIEF project (headers, figures and layout removed); "
        "the licensor does not endorse this use.")


def text_rec(*, rid, title, url, publisher, author, version, text, source, book, tier="A",
             license="CC-BY-4.0", extra=None, base_tax=None):
    text = ws(text)
    r = dict(id=rid, title=title, url=url, license=license, tier=tier, publisher=publisher, author=author,
             version=version, source=source, book=book, text=text, n_chars=len(text),
             taxonomy=guess_taxonomy(title, text, base=base_tax),
             attribution=ATTR.format(title=book, author=(" by " + author + ".") if author else ".",
                                     publisher=publisher, lic=CCBY, url=url))
    if extra:
        r.update(extra)
    return r


# --------------------------------------------------------------------------------------------
# Generic HTML -> text (block aware)
# --------------------------------------------------------------------------------------------
BLOCK = {"p", "div", "section", "article", "header", "footer", "blockquote", "figure", "figcaption", "dl", "dt", "dd",
         "h1", "h2", "h3", "h4", "h5", "h6", "pre", "table", "ul", "ol", "li", "tr", "br", "hr", "aside", "caption"}
DROP = {"script", "style", "noscript", "img", "svg", "iframe", "video", "audio", "nav", "button", "form", "input",
        "object", "embed", "map"}


def html_to_text(node):
    out = []

    def walk(n, depth=0):
        if isinstance(n, NavigableString):
            if n.__class__.__name__ in ("Comment", "Doctype", "ProcessingInstruction", "Declaration"):
                return
            out.append(re.sub(r"\s+", " ", str(n)))
            return
        if not isinstance(n, Tag) or n.name in DROP:
            return
        name = n.name
        if name == "math":       # MathML inside HTML
            out.append(" " + mathml_text(None, n) + " ")
            return
        if name in ("h1", "h2", "h3", "h4", "h5", "h6"):
            lvl = int(name[1])
            out.append("\n\n" + "#" * min(max(lvl, 2), 4) + " ")
            for c in n.children:
                walk(c, depth)
            out.append("\n\n")
            return
        if name == "pre":
            out.append("\n" + n.get_text() + "\n")
            return
        if name == "li":
            out.append("\n" + "  " * depth + "- ")
            for c in n.children:
                walk(c, depth + 1 if c.name in ("ul", "ol") else depth)
            return
        if name in ("ul", "ol"):
            for c in n.children:
                walk(c, depth)
            out.append("\n")
            return
        if name == "tr":
            cells = [ws(html_to_text(td)).replace("\n", " ") for td in n.find_all(["td", "th"], recursive=False)]
            out.append("\n| " + " | ".join(cells) + " |")
            return
        if name == "br":
            out.append("\n")
            return
        if name in BLOCK:
            out.append("\n")
        for c in n.children:
            walk(c, depth)
        if name in BLOCK:
            out.append("\n")

    walk(node)
    return ws("".join(out))


def mathml_text(_unused, n):
    """MathML (bs4 Tag) -> linear text."""
    def g(e):
        e = e.strip()
        return e if re.fullmatch(r"[\w.\u0304]+", e) and len(e) < 5 else f"({e})"

    def r(x):
        if isinstance(x, NavigableString):
            return str(x).strip()
        nm = x.name.split(":")[-1]
        ch = [c for c in x.children if isinstance(c, Tag)]
        if nm in ("mi", "mn", "mtext", "ms"):
            return x.get_text()
        if nm == "mo":
            t = x.get_text().strip()
            return f" {t} " if t in ("=", "+", "−", "-", "×", "≈", "<", ">", "≤", "≥", "→", "⇒", "·", "±") else t
        if nm == "mspace":
            return " "
        if nm == "mfrac" and len(ch) == 2:
            a, b = r(ch[0]).strip(), r(ch[1]).strip()
            a = a if re.fullmatch(r"[\w.]+", a) else f"({a})"
            b = b if re.fullmatch(r"[\w.]+", b) else f"({b})"
            return f"{a}/{b}"
        if nm == "msup" and len(ch) == 2:
            e = r(ch[1]).strip()
            return r(ch[0]) + ("^" + e if re.fullmatch(r"[\w.−-]+", e) and len(e) < 4 else f"^({e})")
        if nm == "msub" and len(ch) == 2:
            e = r(ch[1]).strip()
            return r(ch[0]) + ("_" + e if re.fullmatch(r"\w+", e) else f"_({e})")
        if nm == "msubsup" and len(ch) == 3:
            return r(ch[0]) + "_" + g(r(ch[1])) + "^" + g(r(ch[2]))
        if nm in ("munder", "mover", "munderover") and ch:
            base = r(ch[0])
            if nm == "mover" and len(ch) == 2:
                acc = r(ch[1]).strip()
                if acc in ("¯", "‾", "–", "-", "_", "―", "−"):
                    b = base.strip()
                    return b + "\u0304" if len(b) == 1 else f"mean({b})"
                if acc in ("→", "^", "˙", "·", "~", "˜", "ˆ"):
                    return base + acc
                return base + f"^({acc})"
            if nm == "munder" and len(ch) == 2:
                return base + "_" + g(r(ch[1]))
            if len(ch) == 3:
                return base + "_" + g(r(ch[1])) + "^" + g(r(ch[2]))
        if nm == "msqrt":
            return "sqrt(" + "".join(r(c) for c in ch).strip() + ")"
        if nm == "mroot" and len(ch) == 2:
            return f"root{r(ch[1]).strip()}({r(ch[0]).strip()})"
        if nm == "mfenced":
            o, c_ = x.get("open", "("), x.get("close", ")")
            return o + ", ".join(r(c).strip() for c in ch) + c_
        if nm == "mtable":
            return "[" + "; ".join(r(c).strip() for c in ch) + "]"
        if nm == "mtr":
            return "  ".join(r(c).strip() for c in ch)
        if nm in ("annotation", "annotation-xml"):
            return ""
        if nm == "semantics" and ch:
            return r(ch[0])
        return "".join(r(c) for c in x.children)
    t = r(n)
    return re.sub(r"\s+", " ", t).strip()


# --------------------------------------------------------------------------------------------
# 1. Kuphaldt, Lessons In Industrial Instrumentation (LaTeX source)
# --------------------------------------------------------------------------------------------
LII_PAGE = "https://www.ibiblio.org/kuphaldt/socratic/sinst/"
LII_TGZ = "https://www.ibiblio.org/kuphaldt/socratic/sinst/book/liii.tar.gz"
LII_PDF = "https://www.ibiblio.org/kuphaldt/socratic/sinst/book/liii.pdf"
LII_SKIP_CH = ("Flip-book animations", "How to use this book", "Contributors", "Creative Commons Attribution License")


def brace_end(s, i):
    """s[i] == '{' -> index of matching '}'."""
    d = 0
    j = i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            d += 1
        elif c == "}":
            d -= 1
            if d == 0:
                return j
        j += 1
    return len(s) - 1


def strip_cmd(s, cmd, repl=None):
    """Remove \\cmd{...} (balanced). repl(content)->str, default drops."""
    out, i = [], 0
    pat = re.compile(r"\\" + cmd + r"\*?\s*(\[[^\]]*\])?\s*\{")
    while True:
        m = pat.search(s, i)
        if not m:
            out.append(s[i:])
            break
        out.append(s[i:m.start()])
        b = m.end() - 1
        e = brace_end(s, b)
        out.append(repl(s[b + 1:e]) if repl else "")
        i = e + 1
    return "".join(out)


def halign_to_rows(s):
    """Convert $$\\vbox{...\\halign{preamble\\cr rows}}$$ blocks to pipe tables."""
    out, i = [], 0
    while True:
        k = s.find("\\halign", i)
        if k < 0:
            out.append(s[i:])
            break
        b = s.find("{", k)
        e = brace_end(s, b)
        body = s[b + 1:e]
        # extend the replaced region to the surrounding $$ ... $$ if present
        st = s.rfind("$$", i, k)
        en = s.find("$$", e)
        if st < 0 or "\n\n" in s[st:k]:
            st = k
        if en < 0 or "\n\n" in s[e:en]:
            en = e + 1
        else:
            en += 2
        body = re.sub(r"\\noalign\s*\{[^{}]*(\{[^{}]*\}[^{}]*)*\}", "", body)
        parts = body.split("\\cr")[1:]        # [0] is the template/preamble
        rows = []
        for p in parts:
            p = re.sub(r"\\(strut|vrule|hrule|hfil+|hfill|quad|qquad|omit|span|multispan\d*|offinterlineskip)\b", " ", p)
            cells = [ws(c).replace("\n", " ") for c in p.split("&")]
            if any(cells):
                rows.append("| " + " | ".join(cells) + " |")
        out.append(s[i:st] + "\n\n" + "\n".join(rows) + "\n\n")
        i = en
    return "".join(out)


def latex_to_text(s, labels):
    s = re.sub(r"(?<!\\)%.*", "", s)                                      # comments
    s = re.sub(r"\$\$\s*\\includegraphics(\[[^\]]*\])?\{[^}]*\}\s*\$\$", "\n", s)
    s = strip_cmd(s, "includegraphics")
    s = halign_to_rows(s)
    s = strip_cmd(s, "index")
    s = strip_cmd(s, "label")
    s = re.sub(r",?\s*(beginning|starting)?\s*on page\s*\\pageref\{[^}]*\}", "", s)
    s = strip_cmd(s, "pageref")
    s = strip_cmd(s, "ref", lambda c: "\u201c" + labels.get(c.strip(), "") + "\u201d" if labels.get(c.strip()) else "")
    s = strip_cmd(s, "footnote", lambda c: " [Footnote: " + c.strip() + "]")
    for c in ("textit", "textbf", "texttt", "textsl", "emph", "underbar", "underline", "sout", "textsc", "mbox", "url"):
        s = strip_cmd(s, c, lambda x: x)
    s = strip_cmd(s, "href", lambda x: "")
    s = strip_cmd(s, "subsubsection", lambda x: "\n\n#### " + x.strip() + "\n\n")
    s = strip_cmd(s, "subsection", lambda x: "\n\n### " + x.strip() + "\n\n")
    s = re.sub(r"\\begin\{(itemize|enumerate|description|center|flushleft|flushright|quote|quotation|verse|"
               r"minipage|small|footnotesize)\}(\{[^}]*\})?", "\n", s)
    s = re.sub(r"\\end\{(itemize|enumerate|description|center|flushleft|flushright|quote|quotation|verse|"
               r"minipage|small|footnotesize)\}", "\n", s)
    s = re.sub(r"\\begin\{verbatim\}(.*?)\\end\{verbatim\}", lambda m: "\n" + m.group(1) + "\n", s, flags=re.S)
    s = re.sub(r"\\begin\{(tabular|longtable)\}(\{[^}]*\})?(.*?)\\end\{\1\}",
               lambda m: "\n" + "\n".join("| " + " | ".join(ws(c) for c in row.split("&")) + " |"
                                          for row in m.group(3).replace("\\hline", "").split("\\\\") if row.strip())
               + "\n", s, flags=re.S)
    s = re.sub(r"\\item\s*(\[[^\]]*\])?", lambda m: "\n- " + (m.group(1)[1:-1] + " " if m.group(1) else ""), s)
    s = re.sub(r"\\subitem\s*", "\n  - ", s)
    # spacing / layout primitives outside math
    s = re.sub(r"\\(vskip|hskip|kern)\s*-?[\d.]+\s*(in|pt|em|ex|cm|mm)(\s*plus\s*[\d.]+\s*\w+)?(\s*minus\s*[\d.]+\s*\w+)?", " ", s)
    s = re.sub(r"\\(filbreak|noindent|indent|vfil+|hfil+|hfill|vfill|eject|medskip|bigskip|smallskip|par|newpage|"
               r"clearpage|pagebreak|linebreak|hrule|vrule|strut|centerline|leftline|rightline|nobreak|goodbreak|"
               r"offinterlineskip|break|null|relax|phantomsection|tableofcontents|newline|raggedright)\b", " ", s)
    s = s.replace("\\\\", "\n")
    s = s.replace("``", "\u201c").replace("''", "\u201d").replace("---", "\u2014").replace("--", "\u2013")
    s = re.sub(r"(?<!\\)~", " ", s)
    for a, b in (("\\$", "$\u200b"), ("\\%", "%"), ("\\&", "&"), ("\\#", "#"), ("\\_", "_"), ("\\{", "{"),
                 ("\\}", "}"), ("\\ ", " "), ("\\,", " "), ("\\/", "")):
        s = s.replace(a, b)
    # text-mode accents & misc
    s = re.sub(r"\\['`\"^~]\{?(\w)\}?", r"\1", s)
    # remaining text-mode commands outside $...$: drop command keep braces content
    def outside_math(seg):
        seg = re.sub(r"\\(hbox|vbox|vtop|centerline)\s*(to\s*[\d.]+\w+)?\s*\{", "{", seg)
        seg = re.sub(r"\\(begin|end)\{[^}]*\}", " ", seg)
        seg = re.sub(r"\\(small|large|Large|LARGE|huge|Huge|tiny|scriptsize|normalsize|bf|it|tt|rm|sl|sc|em)\b", "", seg)
        seg = re.sub(r"\\[a-zA-Z]+\*?", "", seg)
        return seg.replace("{", "").replace("}", "")
    parts = re.split(r"(\$\$.*?\$\$|\$[^$\n]{1,400}\$)", s, flags=re.S)
    s = "".join(p if i % 2 else outside_math(p) for i, p in enumerate(parts))
    s = s.replace("$\u200b", "$")
    # tidy math: \hbox{x} -> \text{x}
    s = re.sub(r"\\hbox\s*\{", r"\\text{", s)
    s = re.sub(r"\$\$\s*(.*?)\s*\$\$", lambda m: "\n$$" + re.sub(r"\s+", " ", m.group(1)) + "$$\n", s, flags=re.S)
    s = re.sub(r"\n\$\$\s*\$\$(?=\n)", "\n", s)
    return ws(s)


def collect_lii():
    d = os.path.join(FILES, "kuphaldt")
    page = F.get(LII_PAGE).text
    q = re.search(r"These worksheets, the\s*<[^>]*>\s*Lessons In Industrial Instrumentation\s*<[^>]*>\s*textbook, and "
                  r"files on this site created by Tony Kuphaldt are licensed under the Creative Commons Attribution 4\.0 "
                  r"International Public License", page)
    assert q, "LII licence statement not found"
    ev = ("ibiblio.org/kuphaldt/socratic/sinst/ (fetched %s): 'These worksheets, the Lessons In Industrial "
          "Instrumentation textbook, and files on this site created by Tony Kuphaldt are licensed under the Creative "
          "Commons Attribution 4.0 International Public License.' Source tarball section: 'All content licensed under "
          "the Creative Commons Attribution 4.0 International Public License'." % time.strftime("%Y-%m-%d"))
    tgz = os.path.join(d, "liii.tar.gz")
    info = F.download(LII_TGZ, tgz)
    MAN.add(Record(id="oer/kuphaldt-lii-src", group=GROUP, title="Lessons In Industrial Instrumentation (LaTeX source)",
                   url=LII_TGZ, publisher="Tony R. Kuphaldt (ibiblio)", license="CC-BY-4.0", tier="A",
                   license_evidence=ev, path=rel(tgz), sha256=info["sha256"], bytes=info["bytes"], fmt="tex",
                   date="2019-01-04", topics=["instrumentation", "controls", "PID", "valves", "motors", "PLC"],
                   taxonomy=["T2", "T1", "T5"], notes="liii_2v32.latex = version 2.32; text extracted from LaTeX"))
    pdf = os.path.join(d, "liii.pdf")
    if os.path.exists(pdf):   # newer PDF (v2.33, 2024) kept for reference only
        MAN.add(Record(id="oer/kuphaldt-lii-pdf", group=GROUP, title="Lessons In Industrial Instrumentation v2.33 (PDF)",
                       url=LII_PDF, publisher="Tony R. Kuphaldt (ibiblio)", license="CC-BY-4.0", tier="A",
                       license_evidence=ev, path=rel(pdf), sha256=sha256_file(pdf), bytes=os.path.getsize(pdf),
                       fmt="pdf", date="2024-10-09", notes="reference copy; text taken from the LaTeX source"))
    src = os.path.join(d, "src", "liii_2v32.latex")
    if not os.path.exists(src):
        os.makedirs(os.path.dirname(src), exist_ok=True)
        with tarfile.open(tgz) as t:
            m = t.getmember("liii_2v32.latex")
            with open(src, "wb") as f:
                f.write(t.extractfile(m).read())
    raw = open(src, encoding="latin-1").read()
    raw = raw[raw.find("\\chapter{Calculus}"):]
    raw = re.sub(r"(?<!\\)%.*", "", raw)
    # label -> title map
    labels = {}
    for m in re.finditer(r"\\(chapter|section|subsection|subsubsection)\{([^\n]*?)\}\s*(\\index\{[^}]*\}\s*)*\\label\{([^}]*)\}", raw):
        labels[m.group(4).strip()] = re.sub(r"\\textit\{([^}]*)\}", r"\1", m.group(2))
    for m in re.finditer(r"\\label\{([^}]*)\}", raw):
        labels.setdefault(m.group(1), "")
    recs = []
    chapters = re.split(r"\\chapter\{", raw)[1:]
    for ci, ch in enumerate(chapters, 1):
        e = brace_end("{" + ch, 0) - 1
        ctitle = re.sub(r"\\textit\{([^}]*)\}", r"\1", ch[:e]).strip()
        body = ch[e + 1:]
        if any(ctitle.startswith(x) or x in ctitle for x in LII_SKIP_CH):
            LOG["lii"].append(f"skipped chapter '{ctitle}'")
            continue
        secs = re.split(r"\\section\*?\{", body)
        intro = secs[0]
        for si, sec in enumerate(secs[1:], 1):
            e2 = brace_end("{" + sec, 0) - 1
            stitle = latex_to_text(sec[:e2], labels).strip()
            if stitle.lower() in ("references",):
                continue
            txt = latex_to_text(sec[e2 + 1:], labels)
            if si == 1:
                it = latex_to_text(intro, labels)
                if len(it) > 40:
                    txt = it + "\n\n" + txt
            if len(txt) < 200:
                continue
            title = f"Lessons In Industrial Instrumentation, ch. {ci} {ctitle} \u2014 {si}. {stitle}"
            recs.append(text_rec(rid=f"oer/kuphaldt-lii/ch{ci:02d}-s{si:02d}", title=title,
                                 url=LII_PAGE, publisher="Tony R. Kuphaldt (Bellingham Technical College; ibiblio)",
                                 author="Tony R. Kuphaldt", version="2.32 (LaTeX source, 2019)",
                                 text=f"# {ctitle}: {stitle}\n\n" + txt, source="kuphaldt_lii",
                                 book="Lessons In Industrial Instrumentation",
                                 extra=dict(chapter=ctitle, section=stitle)))
    LOG["lii"].append(f"{len(chapters)} chapters parsed, {len(recs)} section records")
    return recs


# --------------------------------------------------------------------------------------------
# 2. Kuphaldt, Lessons In Electric Circuits (HTML, CC BY 4.0 per Appendix 3)
# --------------------------------------------------------------------------------------------
LEC = "https://www.ibiblio.org/kuphaldt/electricCircuits/"
LEC_SEL = {"DC": ("Volume I \u2013 DC", "DC", list(range(1, 17))),
           "AC": ("Volume II \u2013 AC", "AC", [1, 3, 4, 5, 9, 10, 11, 12, 13]),
           "Digital": ("Volume IV \u2013 Digital", "DIGI", [3, 4, 5, 6, 13, 14])}


def collect_lec():
    recs = []
    d = os.path.join(FILES, "lec")
    for vol, (vname, pre, chs) in LEC_SEL.items():
        a3 = F.get(f"{LEC}{vol}/{pre}_A3.html").text
        if not re.search(r"Attribution 4\.0 International \(CC BY 4\.0\)", a3):
            LOG["lec"].append(f"{vol}: CC BY 4.0 appendix not found -> skipped")
            continue
        ev = (f"{LEC}{vol}/{pre}_A3.html (fetched {time.strftime('%Y-%m-%d')}): 'Appendix 3 CC BY License \u2014 Creative "
              "Commons Attribution 4.0 International (CC BY 4.0)'; index: 'Copyright (C) 2000-2023, Tony R. Kuphaldt. "
              "These books and all related files are published under the terms and conditions of the Creative Commons "
              "License.' (Earlier editions used the Design Science License; the current ibiblio edition is CC BY 4.0.)")
        for c in chs:
            url = f"{LEC}{vol}/{pre}_{c}.html"
            dest = os.path.join(d, vol, f"{pre}_{c}.html")
            info = F.download(url, dest)
            if not info:
                LOG["lec"].append(f"failed {url}")
                continue
            MAN.add(Record(id=f"oer/kuphaldt-lec/{vol.lower()}-{c:02d}", group=GROUP, title=f"Lessons In Electric Circuits {vname} ch. {c}",
                           url=url, publisher="Tony R. Kuphaldt (ibiblio)", license="CC-BY-4.0", tier="A",
                           license_evidence=ev, path=rel(dest), fmt="html", date="2023", **info))
            soup = BeautifulSoup(open(dest, "rb").read(), "lxml")
            body = soup.body or soup
            # drop nav images/links and the minitoc
            for ul in body.find_all("ul"):
                if ul.find("a", href=re.compile(r"^#xtocid")):
                    ul.decompose()
            heads = [h.get_text(" ", strip=True) for h in body.find_all("h1")]
            ctitle = string.capwords(heads[2].lower()).replace(" Ac ", " AC ").replace(" Dc ", " DC ").replace("Rc ", "RC ") if len(heads) > 2 else f"Chapter {c}"
            txt = html_to_text(body)
            txt = re.sub(r"^.*?Chapter \d+\s*\n", "", txt, count=1, flags=re.S)
            txt = re.sub(r"^#+\s*(Lessons In Electric Circuits.*|Chapter \d+)\s*$", "", txt, flags=re.M)
            # drop the 'Contributors' boilerplate at the end of every chapter
            txt = re.split(r"\n#+\s*Contributors\s*\n", txt)[0]
            recs.append(text_rec(rid=f"oer/kuphaldt-lec/{vol.lower()}-{c:02d}",
                                 title=f"Lessons In Electric Circuits, {vname}, ch. {c} {ctitle}", url=url,
                                 publisher="Tony R. Kuphaldt (ibiblio)", author="Tony R. Kuphaldt et al.",
                                 version="ibiblio edition (2023)", text=txt, source="kuphaldt_liec",
                                 book=f"Lessons In Electric Circuits, {vname}", extra=dict(chapter=ctitle)))
    LOG["lec"].append(f"{len(recs)} chapter records")
    return recs


# --------------------------------------------------------------------------------------------
# 3. University of Hawaii Maui College, Building Maintenance & Construction (EPUB)
# --------------------------------------------------------------------------------------------
UH = "https://pressbooks.oer.hawaii.edu/buildingmaint/"


def collect_uh():
    d = os.path.join(FILES, "uh")
    ep = os.path.join(d, "buildingmaint.epub")
    info = F.download(UH + "open/download?type=epub", ep)
    home = F.get(UH).text
    m = re.search(r'"license":\{"@type":"CreativeWork","url":"https:\\/\\/creativecommons.org\\/licenses\\/by\\/4.0\\/"', home)
    z = zipfile.ZipFile(ep)
    cp = BeautifulSoup(z.read("OEBPS/copyright.html"), "lxml").get_text(" ", strip=True)
    q = re.search(r"Building Maintenance.*?licensed under a Creative Commons Attribution 4\.0 International License\s*,"
                  r"\s*except where otherwise noted", cp)
    assert m and q, "UH licence not verified"
    ev = (f"{UH} (fetched {time.strftime('%Y-%m-%d')}) book metadata license = CC BY 4.0; EPUB copyright page: '"
          + re.sub(r"\s+", " ", q.group(0)) + ".' Open Textbook Library #612 lists License: Attribution.")
    MAN.add(Record(id="oer/uh-buildingmaint", group=GROUP, title="Building Maintenance & Construction: Tools and Maintenance Tasks",
                   url=UH, publisher="University of Hawai\u02bbi Maui College, Construction Technology Program",
                   license="CC-BY-4.0", tier="A", license_evidence=ev, path=rel(ep), fmt="epub", date="2018-09-11",
                   topics=["safety", "tools", "plumbing", "electrical", "maintenance management"],
                   taxonomy=["T4", "T8", "T1"], **info))
    recs = []
    names = sorted(n for n in z.namelist() if re.match(r"OEBPS/(chapter|part)-\d+", n))
    names.sort(key=lambda n: (int(re.search(r"-(\d+)-", n).group(1)), n))
    # order by toc.ncx playOrder
    ncx = z.read("toc.ncx").decode("utf8")
    order = [re.sub(r"#.*", "", s) for s in re.findall(r'<content src="([^"]+)"', ncx)]
    order = [o for o in dict.fromkeys(order) if re.match(r"OEBPS/(chapter|part)-", o)]
    for n in order:
        s = BeautifulSoup(z.read(n), "lxml")
        h = s.find(class_="chapter-title") or s.find(class_="part-title") or s.find("h1")
        title = h.get_text(" ", strip=True) if h else n
        main = s.find(class_="ugc") or s.body
        for tag in main.find_all(class_=re.compile("h5p|interactive")):
            tag.decompose()
        txt = html_to_text(main)
        txt = re.sub(r"(An interactive|One or more interactive) .*?(online here|here:)[^\n]*\n?", "", txt)
        if len(txt) < 300:
            continue
        slug = re.sub(r"^OEBPS/|\.html$", "", n)
        recs.append(text_rec(rid=f"oer/uh-buildingmaint/{slug}", title=f"Building Maintenance & Construction \u2014 {title}",
                             url=UH + ("part/" if slug.startswith("part") else "chapter/") + re.sub(r"^(chapter|part)-\d+-", "", slug) + "/",
                             publisher="University of Hawai\u02bbi Maui College (Pressbooks)", author="Clifford Rutherford et al.",
                             version="2018 EPUB", text=f"# {title}\n\n" + txt, source="umn_otl_building_maintenance",
                             book="Building Maintenance & Construction: Tools and Maintenance Tasks",
                             extra=dict(section=title), base_tax=None))
    LOG["uh"].append(f"{len(recs)} section records from {len(order)} EPUB documents")
    return recs


# --------------------------------------------------------------------------------------------
# 4/5. LibreTexts Workforce: Basic HVAC (Lee), Sim Labs (Beyenir & Boskovic)
# --------------------------------------------------------------------------------------------
LT = "https://workforce.libretexts.org/Bookshelves/HVAC_and_Power_Plant_Operations/"
LT_BOOKS = {"hvac": ("Basic_HVAC_(Lee)", "Basic HVAC", "Aaron Lee", "BCcampus (via LibreTexts Workforce)", "bccampus_basic_hvac"),
            "simlabs": ("Sim_Labs_for_Thermodynamics_and_Thermal_Power_Plant_Simulator_(Beyenir_and_Boskovic)",
                        "Sim Labs for Thermodynamics and Thermal Power Plant Simulator", "Serhat Beyenir and Sanja Boskovic",
                        "BCcampus (via LibreTexts Workforce)", "libretexts_workforce_hvac")}


def lt_links(html, prefix):
    s = BeautifulSoup(html, "lxml")
    out = []
    for a in s.select(".mt-content-container a[href], .mt-sortable-listings a[href], a.mt-sortable-listing-link"):
        h = a["href"].split("#")[0]
        if h.startswith(prefix) and h.rstrip("/") != prefix.rstrip("/"):
            rest = h[len(prefix):].strip("/")
            if "/" not in rest and rest not in out:
                out.append(rest)
    return out


def collect_lt(key):
    slug, book, author, pub, sid = LT_BOOKS[key]
    base = LT + slug + "/"
    d = os.path.join(FILES, "libretexts", key)
    recs = []
    chapters = [c for c in lt_links(F.get(base).text, base) if not re.match(r"(00|zz)%3A", c)]
    for ch in chapters:
        cbase = base + ch + "/"
        pages = lt_links(F.get(cbase).text, cbase)
        for pg in pages:
            url = cbase + pg
            fn = re.sub(r"[^\w.-]+", "_", f"{ch}__{pg}")[:180] + ".html"
            dest = os.path.join(d, fn)
            info = F.download(url, dest)
            if not info:
                LOG[key].append(f"failed {url}")
                continue
            s = BeautifulSoup(open(dest, "rb").read(), "lxml")
            c = s.select_one(".mt-content-container")
            foot = c.get_text(" ", strip=True) if c else ""
            lm = re.search(r"This page titled (.*?) was last modified on (.*?) and is shared under a (.*?) license and was "
                           r"authored, remixed, and/or curated by (.*?)(\.|$| via)", foot)
            if not lm or not re.fullmatch(r"CC BY\s*4\.0", lm.group(3).strip()):
                LOG[key].append(f"licence not CC BY 4.0 on {url}: {lm.group(3) if lm else 'no footer'} -> skipped")
                continue
            ev = f"{url} footer: '" + re.sub(r"\s+", " ", lm.group(0)).strip() + "'"
            title = lm.group(1).strip()
            for sel in (".mt-section-licensing", "#pageTagsHolder", ".mt-author-container", ".mt-glossary-container"):
                for t in c.select(sel):
                    t.decompose()
            txt = html_to_text(c)
            txt = re.split(r"\nThis page titled ", txt)[0]
            MAN.add(Record(id=f"oer/lt-{key}/{fn[:-5]}", group=GROUP, title=f"{book} \u2014 {title}", url=url,
                           publisher=pub, license="CC-BY-4.0", tier="A", license_evidence=ev, path=rel(dest), fmt="html",
                           date=lm.group(2), **info))
            if len(txt) < 150:
                continue
            recs.append(text_rec(rid=f"oer/lt-{key}/{fn[:-5]}", title=f"{book} \u2014 {title}", url=url, publisher=pub,
                                 author=author, version=f"LibreTexts page modified {lm.group(2)}",
                                 text=f"# {title}\n\n" + txt, source=sid, book=book,
                                 extra=dict(chapter=re.sub(r"_", " ", re.sub(r"%3A", ":", ch)), section=title)))
    LOG[key].append(f"{len(chapters)} chapters, {len(recs)} page records")
    return recs


# --------------------------------------------------------------------------------------------
# 6. OpenStax physics, pinned CC BY 4.0 commits
# --------------------------------------------------------------------------------------------
OSX = {
    "up": dict(repo="https://github.com/openstax/osbooks-university-physics-bundle",
               commit="db44eb99e9aa1d918fd8cf182f82ccdece9c7b11", relicense="b375d3f610",
               authors="Samuel J. Ling, Jeff Sanny, William Moebs",
               books={"university-physics-volume-1": ("University Physics Volume 1", ["fluid mechanics"]),
                      "university-physics-volume-2": ("University Physics Volume 2",
                                                      ["temperature and heat", "kinetic theory", "first law of thermo",
                                                       "second law of thermo", "current and resistance",
                                                       "direct-current circuits", "electromagnetic induction",
                                                       "inductance", "alternating-current circuits"])}),
    "cp": dict(repo="https://github.com/openstax/osbooks-college-physics-bundle",
               commit="f98d7a792138a6133fe7267d17e70aa04e9ccbed", relicense="5182c46ee4",
               authors="Paul Peter Urone, Roger Hinrichs",
               books={"college-physics-2e": ("College Physics 2e",
                                             ["fluid statics", "fluid dynamics", "temperature, kinetic theory",
                                              "heat and heat transfer", "thermodynamics", "electric current",
                                              "circuits and dc instruments", "electromagnetic induction"])}),
}


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout


def ensure_repo(key, cfg):
    d = os.path.join(FILES, "openstax", key)
    if not os.path.exists(os.path.join(d, ".git")):
        git("clone", "-q", "--filter=blob:none", "--no-checkout", cfg["repo"], d)
    if not os.path.exists(os.path.join(d, ".git", "info", "sparse-checkout")):
        git("sparse-checkout", "set", "--no-cone", "/LICENSE", "/README.md", "/collections/", "/modules/*/index.cnxml", cwd=d)
    if git("rev-parse", "HEAD", cwd=d).strip() != cfg["commit"]:
        git("-c", "advice.detachedHead=false", "checkout", "-q", "-f", cfg["commit"], cwd=d)
    return d


CNX = "{http://cnx.rice.edu/cnxml}"
MD = "{http://cnx.rice.edu/mdml}"


def cnx_text(root):
    """CNXML document element -> text (via bs4 for MathML convenience)."""
    s = BeautifulSoup(etree.tostring(root, encoding="unicode"), "xml")
    content = s.find("content")
    out = []
    kinds = {}
    for el in s.find_all(["figure", "table", "equation", "example", "exercise", "section", "note"]):
        if el.get("id"):
            kinds[el["id"]] = el.name

    def walk(n, depth=0):
        if isinstance(n, NavigableString):
            out.append(re.sub(r"\s+", " ", str(n)))
            return
        if not isinstance(n, Tag):
            return
        nm = n.name
        if nm in ("metadata", "media", "image", "iframe", "link-resource") and nm != "media":
            return
        if nm == "media":
            return
        if nm == "math":
            out.append(" " + mathml_text(None, n) + " ")
            return
        if nm == "title":
            out.append("\n\n### " + n.get_text(" ", strip=True) + "\n")
            return
        if nm == "equation":
            out.append("\n")
            for c in n.children:
                walk(c, depth)
            out.append("\n")
            return
        if nm == "item":
            out.append("\n" + "  " * depth + "- ")
            for c in n.children:
                walk(c, depth + 1)
            return
        if nm == "row":
            cells = [ws(sub_text(e)).replace("\n", " ") for e in n.find_all("entry", recursive=False)]
            out.append("\n| " + " | ".join(cells) + " |")
            return
        if nm == "caption":
            out.append("\n[Figure caption] ")
            for c in n.children:
                walk(c, depth)
            out.append("\n")
            return
        if nm == "link" and not n.get_text(strip=True):
            k = kinds.get(n.get("target-id", ""), "")
            out.append({"figure": "the figure", "table": "the table", "equation": "the equation",
                        "example": "the example", "exercise": "the exercise"}.get(k, "the linked section"))
            return
        if nm == "problem":
            out.append("\nProblem: ")
        elif nm == "solution":
            out.append("\nSolution: ")
        elif nm == "definition":
            out.append("\n")
        elif nm == "meaning":
            out.append(": ")
        elif nm == "newline":
            out.append("\n")
            return
        block = nm in ("para", "section", "note", "example", "exercise", "list", "table", "figure", "problem",
                       "solution", "glossary", "definition", "quote", "preformat", "commentary")
        if block:
            out.append("\n")
        for c in n.children:
            walk(c, depth)
        if block:
            out.append("\n")

    def sub_text(e):
        saved = len(out)
        walk(e)
        t = "".join(out[saved:])
        del out[saved:]
        return t

    if content is not None:
        walk(content)
    g = s.find("glossary")
    if g is not None and (content is None or g not in content.descendants):
        out.append("\n\n### Key terms\n")
        walk(g)
    t = ws("".join(out))
    return re.sub(r"(^|[.!?:]\s+|\n)the (figure|table|equation|example|exercise|linked section)\b",
                  lambda m: m.group(1) + "The " + m.group(2), t)


def collect_openstax():
    recs = []
    for key, cfg in OSX.items():
        d = ensure_repo(key, cfg)
        lic = open(os.path.join(d, "LICENSE")).read()
        assert lic.startswith("Attribution 4.0 International"), "LICENSE at pinned commit is not CC BY 4.0"
        try:
            after = git("log", "-1", "--format=%h %ad %s", "--date=short", cfg["relicense"], cwd=d).strip()
        except Exception:
            after = cfg["relicense"]
        for slug, (bname, wanted) in cfg["books"].items():
            cf = os.path.join(d, "collections", f"{slug}.collection.xml")
            col = etree.parse(cf).getroot()
            lic_el = col.find(f".//{MD}license")
            lic_url = lic_el.get("url") if lic_el is not None else ""
            assert "licenses/by/4.0" in lic_url, f"{slug} collection licence {lic_url}"
            ev = (f"git {cfg['repo']} @ {cfg['commit']}: LICENSE begins 'Attribution 4.0 International'; "
                  f"collections/{slug}.collection.xml <md:license url=\"{lic_url}\">"
                  f"{(lic_el.text or '').strip()}</md:license>. Later commit {after} relicensed to CC BY-NC-SA; "
                  "this snapshot predates it (CC licences are irrevocable).")
            MAN.add(Record(id=f"oer/openstax/{slug}", group=GROUP, title=f"OpenStax {bname} (CNXML @ {cfg['commit'][:8]})",
                           url=f"{cfg['repo']}/tree/{cfg['commit']}", publisher="OpenStax, Rice University",
                           license="CC-BY-4.0", tier="A", license_evidence=ev, path=rel(cf), sha256=sha256_file(cf),
                           bytes=os.path.getsize(cf), fmt="xml",
                           date=git("log", "-1", "--format=%ad", "--date=short", cwd=d).strip(),
                           notes=f"pinned commit {cfg['commit']}"))
            # walk chapters (subcollections that directly contain modules)
            chap = []

            def walk(node):
                for sc in node.findall(f"{{http://cnx.rice.edu/collxml}}content/{{http://cnx.rice.edu/collxml}}subcollection"):
                    t = sc.find(f"{MD}title").text
                    mods = sc.findall(f"{{http://cnx.rice.edu/collxml}}content/{{http://cnx.rice.edu/collxml}}module")
                    if mods:
                        chap.append((t, [m.get("document") for m in mods]))
                    else:
                        walk(sc)
            walk(col)
            for ci, (ct, mods) in enumerate(chap, 1):
                if not any(w in ct.lower() for w in wanted):
                    continue
                LOG["openstax"].append(f"{bname} ch. {ci} {ct}: {len(mods)} modules")
                for mi, mid in enumerate(mods):
                    mf = os.path.join(d, "modules", mid, "index.cnxml")
                    root = etree.parse(mf).getroot()
                    mt = root.find(f"{CNX}title").text or mid
                    txt = cnx_text(root)
                    if len(txt) < 200:
                        continue
                    num = f"{ci}.{mi}" if mi else f"{ci}"
                    title = f"{bname}, ch. {ci} {ct} \u2014 {num} {mt}"
                    url = f"{cfg['repo']}/blob/{cfg['commit']}/modules/{mid}/index.cnxml"
                    book_url = f"https://openstax.org/details/books/{slug}"
                    r = text_rec(rid=f"oer/openstax/{slug}/{mid}", title=title, url=url, publisher="OpenStax, Rice University",
                                 author=cfg["authors"], version=f"git {cfg['commit'][:8]} (pre-2026-03-19, CC BY 4.0)",
                                 text=f"# {num} {mt}\n\n" + txt, source="openstax_physics_ccby_snapshot", book=f"OpenStax {bname}",
                                 extra=dict(chapter=ct, section=mt, commit=cfg["commit"], module=mid, book_url=book_url))
                    r["attribution"] = (f"{bname} by {cfg['authors']}, OpenStax (Rice University), Houston, Texas. "
                                        f"Book: {book_url}. Licensed under CC BY 4.0 ({CCBY}) at the cited commit "
                                        f"{cfg['commit']} of {cfg['repo']}. Text converted from CNXML by the CHIEF project; "
                                        "OpenStax does not endorse this use. Note: later OpenStax releases are CC BY-NC-SA 4.0.")
                    recs.append(r)
    LOG["openstax"].append(f"{len(recs)} module records")
    return recs


# --------------------------------------------------------------------------------------------
# 7. O*NET 31.0
# --------------------------------------------------------------------------------------------
ONET_ZIP = "https://www.onetcenter.org/dl_files/database/db_31_0_text.zip"
ONET_LIC = "https://www.onetcenter.org/license_db.html"
OCC = collections.OrderedDict([
    ("11-3013.00", ["T11", "T4"]), ("51-8021.00", ["T3", "T1"]), ("49-9021.00", ["T1", "T5"]),
    ("49-9071.00", ["T4", "T1"]), ("17-2199.03", ["T7"]), ("47-4011.01", ["T7"]), ("13-1199.05", ["T13"]),
    ("11-9141.00", ["T12", "T11"]),
])
ONET_ATTR = ("This record includes information from the O*NET 31.0 Database by the U.S. Department of Labor, Employment "
             "and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. O*NET\u00ae is a trademark of "
             "USDOL/ETA. The CHIEF project has modified all or some of this information. USDOL/ETA has not approved, "
             "endorsed, or tested these modifications.")


def tsv(dirp, name):
    with open(os.path.join(dirp, name + ".txt"), encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def collect_onet():
    d = os.path.join(FILES, "onet")
    zp = os.path.join(d, "db_31_0_text.zip")
    info = F.download(ONET_ZIP, zp)
    lic_html = F.get(ONET_LIC).text
    lic_txt = re.sub(r"\s+", " ", BeautifulSoup(lic_html, "lxml").get_text(" "))
    m = re.search(r"Except as noted below, the content of the O\*NET 31\.0 Database is licensed under a Creative Commons Attribution 4\.0 International License", lic_txt)
    dd = os.path.join(d, "db_31_0_text")
    if not os.path.isdir(dd):
        zipfile.ZipFile(zp).extractall(d)
    readme = open(os.path.join(dd, "Read Me.txt"), encoding="utf-8", errors="replace").read()
    m2 = re.search(r"The content of the O\*NET 31\.0 Database is licensed under a Creative Commons Attribution 4\.0 International License", readme)
    assert m or m2, "O*NET licence not verified"
    ev = (f"{ONET_LIC} (fetched {time.strftime('%Y-%m-%d')}): '" + (m.group(0).strip() if m else "") + "'; "
          "db_31_0_text/Read Me.txt: '" + (m2.group(0) if m2 else "") + "'.")
    MAN.add(Record(id="oer/onet-31.0", group="onet", title="O*NET 31.0 Database (text files)", url=ONET_ZIP,
                   publisher="USDOL/ETA (O*NET Resource Center)", license="CC-BY-4.0", tier="A", license_evidence=ev,
                   path=rel(zp), fmt="txt", date="2026-08", topics=["occupations", "tasks"], taxonomy=list(TAXONOMY),
                   **info))
    occ = {r["O*NET-SOC Code"]: r for r in tsv(dd, "Occupation Data")}
    tasks = [r for r in tsv(dd, "Task Statements") if r["O*NET-SOC Code"] in OCC]
    dwa_name = {r["DWA Element ID"]: r["DWA Element Name"] for r in tsv(dd, "GWAs to IWAs to DWAs")}
    t2d = collections.defaultdict(list)
    for r in tsv(dd, "Tasks to DWAs"):
        if r["O*NET-SOC Code"] in OCC:
            t2d[r["Task ID"]].append(r["DWA Element ID"])
    emerg = [r for r in tsv(dd, "Emerging Tasks") if r["O*NET-SOC Code"] in OCC]

    def ratings(name):
        out = collections.defaultdict(dict)
        for r in tsv(dd, name):
            if r["O*NET-SOC Code"] in OCC and r["Scale ID"] in ("IM", "LV"):
                out[(r["O*NET-SOC Code"], r["Element Name"])][r["Scale ID"]] = float(r["Data Value"])
        return out
    know, skill = ratings("Knowledge"), ratings("Essential Skills")
    soft = collections.defaultdict(list)
    for r in tsv(dd, "Software Skills"):
        if r["O*NET-SOC Code"] in OCC:
            soft[r["O*NET-SOC Code"]].append(r)
    wcc = {(r["Element ID"], r["Category"]): r["Category Description"] for r in tsv(dd, "Work Context Categories")}
    wc = collections.defaultdict(dict)
    for r in tsv(dd, "Work Context"):
        c = r["O*NET-SOC Code"]
        if c not in OCC:
            continue
        e = wc[c].setdefault(r["Element ID"], {"name": r["Element Name"], "cx": None, "cat": {}})
        if r["Scale ID"] == "CX":
            e["cx"] = float(r["Data Value"])
        elif r["Scale ID"] in ("CXP", "CTP"):
            e["cat"][r["Category"]] = float(r["Data Value"])

    recs, tax = [], []
    for code, base in OCC.items():
        o = occ[code]
        tl = [t for t in tasks if t["O*NET-SOC Code"] == code]
        lines = [f"# {o['Title']} (O*NET-SOC {code})", "", o["Description"], "", "## Tasks"]
        tj = []
        for t in tl:
            dw = [dwa_name.get(x, x) for x in t2d.get(t["Task ID"], [])]
            lines.append(f"- {t['Task']} ({t['Task Type'] or 'n/a'})")
            for x in dw:
                lines.append(f"  - Detailed work activity: {x}")
            codes, unc, why = map_task(t["Task"], base)
            tj.append(dict(task_id=t["Task ID"], task=t["Task"], task_type=t["Task Type"], dwas=dw,
                           chief_codes=codes, uncertain=unc, rule=why))
        em = [e for e in emerg if e["O*NET-SOC Code"] == code]
        if em:
            lines += ["", "## Emerging tasks"] + [f"- {e['Task']} ({e['Category']})" for e in em]
            for e in em:
                codes, unc, why = map_task(e["Task"], base)
                tj.append(dict(task_id="emerging:" + (e["Original Task ID"] if e["Original Task ID"] != "n/a" else ""),
                               task=e["Task"], task_type="Emerging/" + e["Category"], dwas=[], chief_codes=codes,
                               uncertain=unc, rule=why))

        def top(rt, label):
            items = sorted(((k[1], v) for k, v in rt.items() if k[0] == code and v.get("IM", 0) >= 3.0),
                           key=lambda x: -x[1]["IM"])
            return [f"- {n}: importance {v['IM']:.2f}/5, level {v.get('LV', float('nan')):.2f}/7" for n, v in items], \
                [dict(name=n, importance=v["IM"], level=v.get("LV")) for n, v in items]
        kl, kj = top(know, "Knowledge")
        sl, sj = top(skill, "Skills")
        lines += ["", "## Knowledge (importance >= 3 of 5)"] + kl + ["", "## Skills (importance >= 3 of 5)"] + sl
        sw = soft[code]
        bycat = collections.defaultdict(list)
        for r in sw:
            bycat[r["Element Name"]].append(r["Workplace Example"] + (" [hot technology]" if r["Hot Technology"] == "Y" else ""))
        lines += ["", "## Technology skills"] + [f"- {k}: {', '.join(v)}" for k, v in sorted(bycat.items())]
        wl, wj = [], []
        for eid, e in sorted(wc[code].items(), key=lambda kv: -(kv[1]["cx"] or 0)):
            if e["cx"] is None:
                continue
            modal = max(e["cat"].items(), key=lambda kv: kv[1])[0] if e["cat"] else None
            desc = wcc.get((eid, modal), "") if modal else ""
            wl.append(f"- {e['name']}: {e['cx']:.2f}/5" + (f" (most common response: {desc}, {e['cat'][modal]:.0f}%)" if desc else ""))
            wj.append(dict(element_id=eid, name=e["name"], context_mean=e["cx"], modal_response=desc))
        lines += ["", "## Work context"] + wl
        text = "\n".join(lines)
        recs.append(dict(id=f"onet/{code}", title=f"O*NET 31.0: {o['Title']} ({code})",
                         url=f"https://www.onetonline.org/link/summary/{code}", license="CC-BY-4.0", tier="A",
                         publisher="USDOL/ETA (O*NET Resource Center)", version="O*NET 31.0 (August 2026)",
                         text=text, n_chars=len(text), taxonomy=base, attribution=ONET_ATTR, onet_code=code,
                         occupation=o["Title"], tasks=tj, knowledge=kj, skills=sj,
                         technology=[dict(example=r["Workplace Example"], category=r["Element Name"],
                                          hot=r["Hot Technology"] == "Y") for r in sw], work_context=wj))
        tax.append(dict(onet_code=code, occupation=o["Title"], default_codes=base, tasks=tj))
    os.makedirs(os.path.join(CHIEF, "taxonomy"), exist_ok=True)
    with open(os.path.join(CHIEF, "taxonomy", "onet_tasks.json"), "w") as f:
        json.dump(dict(source="O*NET 31.0 Database (USDOL/ETA), CC BY 4.0", attribution=ONET_ATTR,
                       taxonomy=TAXONOMY, method="rule-based keyword first pass (chief/collect/oer.py:map_task); "
                       "'uncertain' = no keyword hit (occupation default used), >3 codes matched, or >=3 codes tied at one hit; "
                       "to be reviewed by a domain expert",
                       generated=time.strftime("%Y-%m-%d"), occupations=tax), f, indent=1, ensure_ascii=False)
    write_text("onet", recs)
    LOG["onet"].append(f"{len(recs)} occupation records, {sum(len(t['tasks']) for t in tax)} tasks mapped")
    return recs


TASK_KW = {
    "T1": r"\b(equipment|machinery|boilers?|chillers?|pumps?|compressors?|motors?|piping|pipes?|ducts?|systems? components|"
          r"heating|cooling|air[- ]conditioning|refrigerat\w*|ventilat\w*|plumbing|electrical|mechanical|furnaces?|"
          r"turbines?|generators?|fixtures?|wiring|install\w*)\b",
    "T2": r"\b(controls|control (systems?|valves?|panels?|circuits?|loops?|devices?)|controllers?|thermostats?|gauges?|instruments?|meters?|sensors?|valves?|automat\w*|"
          r"regulat(e|es|ing) (the )?(flow|temperature|pressure)|adjust\w* (controls|settings|equipment))\b",
    "T3": r"\b(operat\w+|monitor\w*|observe|logs?|records? (of|readings)|readings?|rounds|start|stop|shut down|"
          r"water treatment|fuel|tend)\b",
    "T4": r"\b(maint\w+|repair\w*|replac\w*|lubricat\w*|clean\w*|overhaul|service|servic(e|ing)|preventive|"
          r"work orders?|parts|inventory|paint\w*|inspect\w*)\b",
    "T5": r"\b(troubleshoot\w*|diagnos\w*|malfunction\w*|defects?|faults?|problems?|failures?|leaks?|test\w*)\b",
    "T6": r"\b(comfort|indoor air|air quality|humidity|ventilation|lighting|noise|occupant)\b",
    "T7": r"\b(energy|efficien\w*|utility|utilities|consumption|audit\w*|savings|kilowatt|demand|conserv\w*|"
          r"metering|load)\b",
    "T8": r"\b(safe\w*|hazard\w*|codes?|regulations?|complian\w*|osha|permits?|environmental, health|"
          r"secur\w*|licens\w*|fire|protective|standards)\b",
    "T9": r"\b(emergenc\w*|disaster|backup|outage|contingenc\w*|resilien\w*)\b",
    "T10": r"\b(commission\w*|functional test\w*|verif\w*|acceptance|performance tests?|calibrat\w*)\b",
    "T11": r"\b(budgets?|costs?|capital|plan\w*|schedul\w*|contracts?|contractors?|bids?|procure\w*|purchas\w*|"
           r"leas\w*|estimat\w*|financ\w*|projects?|rent\w*|goals|policies|investments?)\b",
    "T12": r"\b(train\w*|teach|instruct\w*|supervis\w*|staff|employees?|workers|personnel|tenants?|residents?|"
           r"clients?|customers?|confer\w*|meet\w*|negotiat\w*|communicat\w*|present\w*|complaints?|"
           r"stakeholders?|coordinat\w*|direct\w*|hire|hiring|educat\w*)\b",
    "T13": r"\b(sustainab\w*|carbon|emissions?|greenhouse|renewable|solar|recycl\w*|environmental|green|"
           r"waste|climate|leed|decarboni\w*)\b",
    "T14": r"\b(data|databases?|software|computers?|digital|reports?|spreadsheets?|models?|simulat\w*|"
           r"analy[sz]\w*|documentation|records)\b",
}
TASK_KWC = {k: re.compile(v, re.I) for k, v in TASK_KW.items()}


def map_task(task, base):
    hits = {c: len(rx.findall(task)) for c, rx in TASK_KWC.items()}
    hits = {c: n for c, n in hits.items() if n}
    if not hits:
        return list(base[:1]), True, "no keyword hit; occupation default"
    # prefer occupation defaults on ties; keep at most 3
    order = sorted(hits, key=lambda c: (-hits[c], 0 if c in base else 1, int(c[1:])))
    codes = order[:3]
    unc = len(hits) > 3 or (len(hits) >= 3 and max(hits.values()) == 1)
    return codes, unc, "keywords: " + ", ".join(f"{c}x{hits[c]}" for c in order)


# --------------------------------------------------------------------------------------------
# 8. Tier B manifest (no text)
# --------------------------------------------------------------------------------------------
TIERB = [
    ("mit_ocw_4401_2018", "MIT OCW 4.401 Environmental Technologies in Buildings (Fall 2018)",
     "https://ocw.mit.edu/courses/4-401-environmental-technologies-in-buildings-fall-2018/", "CC-BY-NC-SA-4.0"),
    ("mit_ocw_4401_2006", "MIT OCW 4.401 Introduction to Building Technology (Spring 2006)",
     "https://ocw.mit.edu/courses/4-401-introduction-to-building-technology-spring-2006/", "CC-BY-NC-SA-4.0"),
    ("mit_ocw_442j_2010", "MIT OCW 4.42J Fundamentals of Energy in Buildings (Fall 2010)",
     "https://ocw.mit.edu/courses/4-42j-fundamentals-of-energy-in-buildings-fall-2010/", "CC-BY-NC-SA-4.0"),
    ("mit_ocw_251_2008", "MIT OCW 2.51 Intermediate Heat and Mass Transfer (Fall 2008)",
     "https://ocw.mit.edu/courses/2-51-intermediate-heat-and-mass-transfer-fall-2008/", "CC-BY-NC-SA-4.0"),
    ("mit_ocw_4430_2012", "MIT OCW 4.430 Daylighting (Spring 2012)",
     "https://ocw.mit.edu/courses/4-430-daylighting-spring-2012/", "CC-BY-NC-SA-4.0"),
    ("libretexts_yan_thermo", "Introduction to Engineering Thermodynamics (Yan), LibreTexts",
     "https://eng.libretexts.org/Bookshelves/Mechanical_Engineering/Introduction_to_Engineering_Thermodynamics_(Yan)",
     "CC-BY-NC-SA-4.0"),
    ("libretexts_coalinga_hvac", "Introduction to Residential HVAC Level 1 (Coalinga College), LibreTexts Workforce",
     "https://workforce.libretexts.org/Bookshelves/HVAC_and_Power_Plant_Operations", "CC-BY-NC-4.0"),
    ("tru_bc_plumbing", "BC Plumbing Apprenticeship (TRU Open Press), Block D Piping Components",
     "https://d-pipingcomponents-bcplumbingapprl1.pressbooks.tru.ca/", "CC-BY-NC-SA-4.0"),
    ("ecampus_ontario_hrac", "Heating, Refrigeration and Air Conditioning (eCampusOntario)",
     "https://ecampusontario.pressbooks.pub/hrac/", "CC-BY-NC-SA-4.0"),
    ("nptel_rac", "NPTEL Refrigeration and Air Conditioning (IIT Kharagpur)", "https://nptel.ac.in/courses/112105129",
     "unverified (treat as NC)"),
    ("lienhard_aht", "A Heat Transfer Textbook, 6th ed. (Lienhard IV & V)", "https://ahtt.mit.edu/",
     "copyright; personal / non-profit instructional use only"),
    ("powers_nd_thermo", "Lecture Notes on Thermodynamics (J. M. Powers)", "https://www3.nd.edu/~powers/ame.20231/notes.pdf",
     "CC-BY-NC-ND-3.0"),
]


def collect_tierb():
    inv = {e["id"]: e for e in json.load(open(os.path.join(CHIEF, "sources", "03_oer_reference.json")))}
    out = []
    for sid, name, url, lic in TIERB:
        st, found = None, []
        try:
            r = F.get(url, tries=2)
            st = r.status_code
            found = sorted(set(re.findall(r"creativecommons\.org/licenses/([a-z-]+/[\d.]+)", r.text)))
        except Exception as e:  # noqa: BLE001
            st = f"error: {e.__class__.__name__}"
        base = inv.get(sid) or (inv.get("mit_ocw_building") if sid.startswith("mit_ocw") else
                                inv.get("libretexts_workforce_hvac") if "coalinga" in sid else {})
        out.append(dict(id=sid, name=name, url=url, license=lic, tier="B", http_status=st,
                        cc_links_on_page=found, inventory_evidence=(base or {}).get("license_evidence", ""),
                        use="research-only; do NOT redistribute text; rebuild locally from URL"))
    doc = dict(group="oer", tier="B", generated=time.strftime("%Y-%m-%d"),
               note="Research-only (NC/ND/unverified) OER. No text was downloaded by the CHIEF collector. "
                    "MIT OCW 2.005/2.006 course URLs could not be resolved and are omitted.",
               items=out)
    with open(os.path.join(HERE, "manifest_oer_tierB.json"), "w") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
    LOG["tierb"].append(f"{len(out)} research-only URLs")
    return []


# --------------------------------------------------------------------------------------------
STEPS = collections.OrderedDict([("lii", collect_lii), ("lec", collect_lec), ("uh", collect_uh),
                                 ("hvac", lambda: collect_lt("hvac")), ("simlabs", lambda: collect_lt("simlabs")),
                                 ("openstax", collect_openstax), ("onet", collect_onet), ("tierb", collect_tierb)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(STEPS))
    a = ap.parse_args()
    out = []
    cache = os.path.join(ROOT, "raw", GROUP, "text_parts")
    os.makedirs(cache, exist_ok=True)
    for k in a.only.split(","):
        t0 = time.time()
        try:
            recs = STEPS[k]()
        except Exception as e:  # noqa: BLE001
            LOG[k].append(f"FAILED: {e!r}")
            print(k, "FAILED", repr(e), file=sys.stderr)
            raise
        if k != "onet" and k != "tierb":
            with open(os.path.join(cache, k + ".jsonl"), "w") as f:
                for r in recs:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"{k}: {len(recs)} records, {sum(r['n_chars'] for r in recs):,} chars, {time.time() - t0:.0f}s", flush=True)
    # assemble oer.jsonl from all cached parts (so steps can be re-run independently)
    for k in STEPS:
        p = os.path.join(cache, k + ".jsonl")
        if k not in ("onet", "tierb") and os.path.exists(p):
            out += [json.loads(line) for line in open(p)]
    write_text(GROUP, out)
    with open(os.path.join(ROOT, "raw", GROUP, "collect_log.json"), "w") as f:
        json.dump(LOG, f, indent=1)
    print(json.dumps(LOG, indent=1))


if __name__ == "__main__":
    main()
