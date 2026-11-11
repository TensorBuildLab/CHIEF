#!/usr/bin/env python
"""CHIEF collector: software & semantic-metadata documentation ("swdocs").

Sources (all cloned with `git clone --depth 1` into data/chief/raw/swdocs/files/, licences checked from
each repo's LICENSE file; see REPORT_swdocs.md):

  EnergyPlus v26.2.0 doc/ LaTeX + doc/readthedocs rst (EMS guide, tips & tricks, essentials, aux programs)
  Modelica Buildings Library v14.0.0 Documentation(info=...) HTML, one record per Modelica package
      (Buildings.Controls.OBC.ASHRAE.G36 and any class doc citing Guideline 36 -> tier B, separate records)
  Brick v1.5.0 (release Brick-only.ttl), Project Haystack defs v4.0.0 + Xeto, RealEstateCore v4.1.0,
  BuildingSync schema v2.7.0, VOLTTRON 9.3.0 docs, volttron-pnnl-applications, BOPTEST v0.9.0,
  BACpypes v0.18.6, BACpypes3, BAC0 (LGPL-3 -> A-SA shard), open-fdd v5.0.8, sbsim.

Clone first (see clone() below or REPORT); then:  python swdocs.py [--only eplus,mbl,...]
Requires pandoc (pip wheel `pypandoc_binary` provides one) and rdflib.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, Manifest, Record, sha256_file, write_text  # noqa: E402

GROUP = "swdocs"
FILES = os.path.join(ROOT, "raw", GROUP, "files")
MAXC = 150_000          # chunk target (hard limit ~200k)
MINC = 200              # drop records shorter than this
try:
    import pypandoc
    PANDOC = pypandoc.get_pandoc_path()
except Exception:  # noqa: BLE001
    PANDOC = "pandoc"
MDFMT = ("markdown-grid_tables-multiline_tables-simple_tables-raw_html-raw_tex-raw_attribute-header_attributes"
         "-bracketed_spans-fenced_divs-native_divs-native_spans-link_attributes-inline_code_attributes"
         "-fenced_code_attributes-smart")

# ----------------------------------------------------------------------------------------------- sources
REPOS = {  # name: (git url, tag or None, sparse patterns or None)
    "EnergyPlus": ("https://github.com/NREL/EnergyPlus", "v26.2.0", ["/doc/"]),
    "modelica-buildings": ("https://github.com/lbl-srg/modelica-buildings", "v14.0.0", ["*.mo"]),
    "Brick": ("https://github.com/BrickSchema/Brick", "v1.5.0", None),
    "haystack-defs": ("https://github.com/project-haystack/haystack-defs", "v4.0.0", None),
    "xeto": ("https://github.com/project-haystack/xeto", None, None),
    "rec": ("https://github.com/RealEstateCore/rec", "v4.1.0", None),
    "buildingsync": ("https://github.com/BuildingSync/schema", "v2.7.0", None),
    "volttron": ("https://github.com/VOLTTRON/volttron", "v9.3.0", ["/docs/"]),
    "volttron-pnnl-applications": ("https://github.com/VOLTTRON/volttron-pnnl-applications", None,
                                   ["*.md", "*.rst", "*.txt", "*.py"]),
    "boptest": ("https://github.com/ibpsa/project1-boptest", "v0.9.0",
                ["/testcases/*/doc/", "/docs/", "*.md", "/testcases/*/models/*.mo"]),
    "bacpypes": ("https://github.com/JoelBender/bacpypes", "v0.18.6", None),
    "bacpypes3": ("https://github.com/JoelBender/bacpypes3", None, None),
    "BAC0": ("https://github.com/ChristianTremblay/BAC0", "v2026.07.25", None),
    "open-fdd": ("https://github.com/bbartling/open-fdd", "v5.0.8", ["/docs/", "*.md"]),
    "sbsim": ("https://github.com/google/sbsim", None, ["*.md", "/docs/"]),
}
BRICK_ASSETS = "https://github.com/BrickSchema/Brick/releases/download/v1.5.0/"

LIC = {  # repo: (SPDX, tier, publisher, evidence)
    "EnergyPlus": ("BSD-3-Clause-like (EnergyPlus License)", "A",
                   "U.S. DOE / NREL, LBNL, UIUC, ORNL et al. (EnergyPlus)",
                   "doc/../LICENSE.txt at v26.2.0: 'EnergyPlus, Copyright (c) 1996-present, The Board of Trustees of the "
                   "University of Illinois, The Regents of the University of California, through LBNL ... Redistribution "
                   "and use in source and binary forms, with or without modification, are permitted provided that ...' "
                   "(docs are part of the repository). Big Ladder HTML mirror not used."),
    "modelica-buildings": ("BSD-3-Clause-LBNL", "A", "LBNL / Modelica Association / IBPSA (Modelica Buildings Library)",
                           "Buildings/UsersGuide/License.mo at v14.0.0: 'Modelica Buildings Library. Copyright (c) "
                           "1998-2026 ... Redistribution and use in source and binary forms, with or without "
                           "modification, are permitted provided that ...' + US Gov paid-up licence notice."),
    "Brick": ("BSD-3-Clause", "A", "Brick Consortium, Inc.",
              "LICENSE at v1.5.0: 'Copyright (c) 2016-2026, Brick Consortium, Inc. All rights reserved. Redistribution "
              "and use in source and binary forms ... are permitted' (BSD 3-clause). Ontology from release asset "
              "Brick-only.ttl v1.5.0."),
    "haystack-defs": ("AFL-3.0", "A", "Project Haystack",
                      "LICENSE: 'Academic Free License (\"AFL\") v. 3.0'; file headers: 'Copyright (c) Project-Haystack "
                      "Licensed under the Academic Free License version 3.0'."),
    "xeto": ("AFL-3.0", "A", "Project Haystack", "LICENSE: 'Academic Free License (\"AFL\") v. 3.0'."),
    "rec": ("BSD-3-Clause", "A", "RealEstateCore Consortium",
            "LICENSE at v4.1.0: 'BSD 3-Clause License Copyright (c) 2022, RealEstateCore Consortium'."),
    "buildingsync": ("BSD-3-Clause-like (Alliance)", "A", "Alliance for Sustainable Energy (NREL) / BuildingSync",
                     "LICENSE.md at v2.7.0: 'BuildingSync(R), Copyright (c) 2015-2025, Alliance for Sustainable "
                     "Energy, LLC, and other contributors ... Redistribution and use in source and binary forms ... "
                     "are permitted'."),
    "volttron": ("Apache-2.0", "A", "Battelle Memorial Institute / PNNL (VOLTTRON)",
                 "LICENSE at v9.3.0: 'Copyright 2023, Battelle Memorial Institute. Licensed under the Apache License, "
                 "Version 2.0' (+ Battelle patent-scope clause)."),
    "volttron-pnnl-applications": ("BSD-3-Clause", "A", "PNNL (VOLTTRON applications)",
                                   "LICENSE: 'BSD 3-Clause License Copyright (c) 2020, All rights reserved.'"),
    "boptest": ("BSD-3-Clause-like (IBPSA)", "A", "IBPSA Project 1 (BOPTEST)",
                "license.md at v0.9.0: 'BOPTEST. Copyright (c) 2018-2024 International Building Performance "
                "Simulation Association (IBPSA) and contributors ... Redistribution and use ... are permitted'."),
    "bacpypes": ("MIT", "A", "Joel Bender (BACpypes)",
                 "LICENSE at v0.18.6: 'The MIT License (MIT) Copyright (c) 2015 Joel Bender'."),
    "bacpypes3": ("MIT", "A", "Joel Bender (BACpypes3)",
                  "No LICENSE file in repo; pyproject.toml: 'license = \"MIT\"' (classifier says 'BSD License': "
                  "inconsistent metadata, both permissive)."),
    "BAC0": ("LGPL-3.0", "A-SA", "Christian Tremblay (BAC0)",
             "LICENSE at v2026.07.25: 'GNU LESSER GENERAL PUBLIC LICENSE Version 3, 29 June 2007' (copyleft: separate "
             "share-alike shard, ship licence text)."),
    "open-fdd": ("MIT", "A", "Ben Bartling (open-fdd)",
                 "LICENSE at v5.0.8: 'MIT License ... Permission is hereby granted, free of charge ...'."),
    "sbsim": ("Apache-2.0", "A", "Google (sbsim)", "LICENSE: 'Apache License Version 2.0, January 2004'."),
}
WEB = {"EnergyPlus": "https://github.com/NREL/EnergyPlus", "modelica-buildings": "https://github.com/lbl-srg/modelica-buildings",
       "Brick": "https://github.com/BrickSchema/Brick", "haystack-defs": "https://github.com/project-haystack/haystack-defs",
       "xeto": "https://github.com/project-haystack/xeto", "rec": "https://github.com/RealEstateCore/rec",
       "buildingsync": "https://github.com/BuildingSync/schema", "volttron": "https://github.com/VOLTTRON/volttron",
       "volttron-pnnl-applications": "https://github.com/VOLTTRON/volttron-pnnl-applications",
       "boptest": "https://github.com/ibpsa/project1-boptest", "bacpypes": "https://github.com/JoelBender/bacpypes",
       "bacpypes3": "https://github.com/JoelBender/bacpypes3", "BAC0": "https://github.com/ChristianTremblay/BAC0",
       "open-fdd": "https://github.com/bbartling/open-fdd", "sbsim": "https://github.com/google/sbsim"}
DEFAULT_TAX = {"EnergyPlus": ["T1", "T14"], "modelica-buildings": ["T1", "T2"], "Brick": ["T14", "T2"],
               "haystack-defs": ["T14", "T2"], "xeto": ["T14", "T2"], "rec": ["T14"], "buildingsync": ["T7", "T14"],
               "volttron": ["T14", "T2"], "volttron-pnnl-applications": ["T5", "T2"], "boptest": ["T2", "T1"],
               "bacpypes": ["T2", "T14"], "bacpypes3": ["T2", "T14"], "BAC0": ["T2", "T14"], "open-fdd": ["T5", "T2"],
               "sbsim": ["T14", "T2"]}


def clone():
    os.makedirs(FILES, exist_ok=True)
    for name, (url, tag, sparse) in REPOS.items():
        d = os.path.join(FILES, name)
        if os.path.isdir(d):
            continue
        cmd = ["git", "clone", "-q", "--depth", "1"] + (["--branch", tag] if tag else [])
        if sparse:
            subprocess.run(cmd + ["--filter=blob:none", "--sparse", url, d], check=True)
            subprocess.run(["git", "-C", d, "sparse-checkout", "set", "--no-cone", *sparse, "/LICENSE*", "/license*",
                            "/README*", "/Buildings/UsersGuide/"], check=True)
        else:
            subprocess.run(cmd + [url, d], check=True)
    bd = os.path.join(FILES, "Brick-release-v1.5.0")
    os.makedirs(bd, exist_ok=True)
    for f in ("Brick.ttl", "Brick-only.ttl"):
        if not os.path.exists(os.path.join(bd, f)):
            subprocess.run(["curl", "-sSL", "-o", os.path.join(bd, f), BRICK_ASSETS + f], check=True)


def version(name):
    tag = REPOS[name][1]
    d = os.path.join(FILES, name)
    h = subprocess.run(["git", "-C", d, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    date = subprocess.run(["git", "-C", d, "log", "-1", "--format=%cs"], capture_output=True, text=True).stdout.strip()
    return (tag or f"HEAD-{h}"), (tag or h), date


# ----------------------------------------------------------------------------------------------- text utils
def pandoc(src: str, fmt: str) -> str:
    try:
        p = subprocess.run([PANDOC, "-f", fmt, "-t", MDFMT, "--wrap=none"], input=src, capture_output=True,
                           text=True, timeout=600)
        if p.returncode == 0 and p.stdout.strip():
            return p.stdout
    except Exception:  # noqa: BLE001
        pass
    return ""


MATH = re.compile(r"(?<!\\)\$\$.*?(?<!\\)\$\$|(?<!\\)\$(?!\$)[^\n$]+?(?<!\\)\$", re.S)


def _plain(seg: str) -> str:
    seg = re.sub(r"\\\n", "\n", seg)                          # pandoc hard line breaks
    seg = re.sub(r"(?<=\w)~([^~\s]{1,20})~", r"_\1", seg)       # pandoc subscript -> _
    seg = re.sub(r"(?<=\w)\^([^^\s]{1,20})\^", r"^\1", seg)    # pandoc superscript -> ^
    return re.sub(r"\\([\[\]*_#<>|~`'\"@^-])", r"\1", seg)


def clean_md(t: str) -> str:
    """Normalise pandoc markdown: drop images and link targets, unescape punctuation outside math."""
    t = re.sub(r"!\[([^\]]*)\]\([^)]*\)(\{[^}]*\})?", lambda m: f"[Figure: {m.group(1)}]" if m.group(1).strip() else "", t)
    t = re.sub(r"<img[^>]*>", "", t)
    t = re.sub(r"\[([^\]\n]*)\]\((?:[^()\s]|\([^)]*\))*(?:\s+\"[^\"]*\")?\)", r"\1", t)   # [text](url) -> text
    t = re.sub(r"\[([^\]\n]+)\]\{[^}]*\}", r"\1", t)
    t = re.sub(r"<(https?://[^>]+)>", r"\1", t)
    t = t.replace("\\begin{equation}", "").replace("\\end{equation}", "")
    t = re.sub(r"\\label\{[^}]*\}", "", t)
    out, last = [], 0
    for m in MATH.finditer(t):
        out.append(_plain(t[last:m.start()]))
        out.append(re.sub(r"\$\$\s*\n?(.*?)\n?\s*\$\$", lambda k: "$$" + k.group(1).strip() + "$$", m.group(0), flags=re.S))
        last = m.end()
    out.append(_plain(t[last:]))
    t = "".join(out)
    t = t.replace("\u00a0", " ")
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n\s*\\\s*\n", "\n\n", t)           # hard line breaks left alone on a line
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


HEAD = re.compile(r"^(#{1,6}) ", re.M)


def chunk(text: str, maxc: int = MAXC) -> list[str]:
    """Split markdown at the shallowest heading level present, packing sections greedily up to maxc."""
    if len(text) <= maxc:
        return [text]
    levels = sorted({len(m.group(1)) for m in HEAD.finditer(text)})
    for lv in levels:
        pos = [m.start() for m in re.finditer(rf"^#{{{lv}}} ", text, re.M)]
        if len(pos) < 2 and not (pos and pos[0] > 0):
            continue
        cuts = sorted(set([0] + pos + [len(text)]))
        secs = [text[a:b] for a, b in zip(cuts, cuts[1:]) if text[a:b].strip()]
        out, cur = [], ""
        for s in secs:
            if len(cur) + len(s) > maxc and cur:
                out.append(cur)
                cur = ""
            cur += s
        if cur:
            out.append(cur)
        res = []
        for o in out:
            res.extend(chunk(o, maxc) if len(o) > maxc else [o])
        return [r.strip() for r in res if r.strip()]
    paras, out, cur = text.split("\n\n"), [], ""
    for p in paras:
        if len(cur) + len(p) > maxc and cur:
            out.append(cur)
            cur = ""
        cur += p + "\n\n"
    if cur.strip():
        out.append(cur)
    return [o.strip() for o in out]


TAXKW = [("T5", r"\bfault|diagnos|FDD|troubleshoot"), ("T6", r"thermal comfort|\bPMV\b|indoor air quality|daylight"),
         ("T7", r"energy (use|consumption|cost)|utility|tariff|demand response|meter"),
         ("T2", r"\bcontrol(ler|s)?\b|setpoint|set point|BACnet|sequence|\bPID\b"),
         ("T10", r"commission"), ("T13", r"photovoltaic|carbon|emission|renewable"),
         ("T1", r"\bAHU\b|air handl|chiller|boiler|heat pump|cooling tower|\bcoil\b|\bfan\b|\bpump\b|VAV")]


def taxonomy(repo, text):
    tax = list(DEFAULT_TAX[repo])
    sample = text[:60000]
    for t, rx in TAXKW:
        if t not in tax and len(re.findall(rx, sample, re.I)) >= 3:
            tax.append(t)
    return tax


def slug(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")[:150]


G36 = re.compile(r"Guideline\s*36|\bG36\b|ASHRAE\s+GDL[- ]?36", re.I)


# ----------------------------------------------------------------------------------------------- record sink
class Sink:
    def __init__(self):
        mpath = os.path.join(ROOT, "raw", GROUP, "manifest.jsonl")
        if os.path.exists(mpath):
            os.remove(mpath)      # rebuilt on every run
        self.man = Manifest(GROUP)
        self.rows = []
        self.ids = set()

    def add(self, repo, rid, title, url, text, src_path, fmt, tier=None, license=None, notes="", topics=None,
            source_label=None):
        text = text.strip()
        if len(text) < MINC:
            return
        lic, deftier, pub, ev = LIC[repo]
        tier = tier or deftier
        vtag, vref, vdate = VERS[repo]
        parts = chunk(text)
        for i, part in enumerate(parts):
            pid = f"{GROUP}/{rid}" + (f"-p{i + 1:02d}" if len(parts) > 1 else "")
            k = 2
            while pid in self.ids:
                pid = f"{GROUP}/{rid}-{k}"
                k += 1
            self.ids.add(pid)
            ptitle = title + (f" (part {i + 1}/{len(parts)})" if len(parts) > 1 else "")
            ap = src_path if os.path.isabs(src_path) else os.path.join(FILES, src_path)
            rec = Record(id=pid, group=GROUP, title=ptitle, url=url, publisher=pub, license=license or lic, tier=tier,
                         license_evidence=ev, path=os.path.relpath(ap, ROOT),
                         sha256=sha256_file(ap) if os.path.isfile(ap) else "",
                         bytes=os.path.getsize(ap) if os.path.isfile(ap) else 0, fmt=fmt, date=vdate,
                         topics=topics or [], taxonomy=taxonomy(repo, part), notes=notes)
            self.man.add(rec)
            self.rows.append(dict(id=pid, title=ptitle, url=url, license=rec.license, tier=tier, publisher=pub,
                                  version=vtag, source=source_label or repo, text=part, n_chars=len(part),
                                  taxonomy=rec.taxonomy, notes=notes))


def blob(repo, rel):
    return f"{WEB[repo]}/blob/{VERS[repo][1]}/{rel}"


# ----------------------------------------------------------------------------------------------- EnergyPlus
def _eplus_conv(args):
    rel, src, fmt = args
    return rel, clean_md(pandoc(src, fmt))


def eplus(sink: Sink):
    base = os.path.join(FILES, "EnergyPlus", "doc")
    macros = "\n".join(l for l in open(os.path.join(base, "header.tex")).read().splitlines()
                       if l.strip().startswith("\\newcommand")) + "\n"
    guides = ["engineering-reference", "input-output-reference", "plant-application-guide",
              "external-interfaces-application-guide", "getting-started", "output-details-and-examples",
              "using-energyplus-for-compliance", "module-developer", "interface-developer"]
    titles = {g: g.replace("-", " ").title().replace("Input Output", "Input-Output").replace("Energyplus", "EnergyPlus")
              for g in guides}
    jobs, order = [], []
    inp = re.compile(r"^\s*\\input\{([^}]+)\}\s*$", re.M)

    def walk(g, rel):
        p = os.path.join(base, g, rel + ("" if rel.endswith(".tex") else ".tex"))
        if not os.path.exists(p):
            return
        src = open(p, encoding="utf-8", errors="replace").read()
        kids = inp.findall(src)
        own = inp.sub("", src)
        r = os.path.relpath(p, base)
        if not rel.endswith(("title", "header")):
            order.append((g, r))
            jobs.append((r, macros + own, "latex"))
        for k in kids:
            if k.startswith(".."):
                continue
            walk(g, k)

    for g in guides:
        main = os.path.join(base, g, g + ".tex")
        for k in inp.findall(open(main).read()):
            if not k.startswith(".."):
                walk(g, k)
    rtd = os.path.join(base, "readthedocs", "sphinx")
    rst_docs = {"ems-application-guide": "EMS Application Guide", "tips_and_tricks": "Tips and Tricks Using EnergyPlus",
                "essentials": "EnergyPlus Essentials", "auxiliary-programs": "Auxiliary Programs",
                "quick_start": "Quick Start"}
    for d in rst_docs:
        r = os.path.relpath(os.path.join(rtd, d, d + ".rst"), base)
        jobs.append((r, open(os.path.join(base, r)).read(), "rst"))
    with ProcessPoolExecutor(32) as ex:
        conv = dict(ex.map(_eplus_conv, jobs, chunksize=1))
    # LaTeX guides: one record per \input file; heading-only files merge into the next
    carry = ""
    for i, (g, r) in enumerate(order):
        txt = carry + conv.get(r, "")
        nxt_same = i + 1 < len(order) and order[i + 1][0] == g
        if len(txt) < 600 and nxt_same:
            carry = txt + "\n\n"
            continue
        carry = ""
        h = re.findall(r"^#{1,6} (.+)$", conv.get(r, ""), re.M) or re.findall(r"^#{1,6} (.+)$", txt, re.M)
        sec = h[0] if h else os.path.basename(r)[:-4]
        rid = f"eplus/{g}/" + slug(r.split("/src/", 1)[-1][:-4])
        sink.add("EnergyPlus", rid, f"EnergyPlus {titles[g]}: {sec}", blob("EnergyPlus", "doc/" + r),
                 txt, os.path.join("EnergyPlus", "doc", r), "tex", topics=["energyplus", g],
                 source_label="EnergyPlus " + titles[g])
    for d, t in rst_docs.items():
        r = os.path.relpath(os.path.join(rtd, d, d + ".rst"), base)
        txt = conv.get(r, "")
        # one record per top-level section
        lvs = sorted({len(m.group(1)) for m in HEAD.finditer(txt)}) or [1]
        lv = next((l for l in lvs if len(re.findall(rf"^#{{{l}}} ", txt, re.M)) >= 5), lvs[-1])
        pos = [m.start() for m in re.finditer(rf"^#{{1,{lv}}} ", txt, re.M)]
        cuts = sorted(set([0] + pos + [len(txt)]))
        for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
            s = txt[a:b].strip()
            m = re.match(r"#+ (.+)", s)
            sec = m.group(1) if m else t
            sink.add("EnergyPlus", f"eplus/rtd/{d}/{j:03d}-{slug(sec)[:60]}", f"EnergyPlus {t}: {sec}",
                     blob("EnergyPlus", "doc/" + r), s, os.path.join("EnergyPlus", "doc", r), "rst",
                     topics=["energyplus", d], source_label="EnergyPlus " + t)


# ----------------------------------------------------------------------------------------------- Modelica Buildings
CLS = re.compile(r"\b(?:(?:partial|encapsulated|expandable|replaceable|final|redeclare|operator|pure|impure|inner|outer)\s+)*"
                 r"(model|block|package|function|record|connector|class|type)\s+([A-Za-z_]\w*)\b")


def parse_mo(src):
    """Return [(classpath_suffix, description, info_html)] for every Documentation(info=...) in a .mo file."""
    within = ""
    m = re.match(r"\s*within\s+([\w.]*)\s*;", src)
    if m:
        within = m.group(1)
    out, stack, short, i, n, depth = [], [], None, 0, len(src), 0
    descs = {}
    last_name = None
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i)
            i = n if j < 0 else j + 2
            continue
        if c == '"':
            j, buf = i + 1, []
            while j < n:
                if src[j] == "\\" and j + 1 < n:
                    buf.append(src[j + 1] if src[j + 1] in "\"\\'" else src[j:j + 2])
                    j += 2
                    continue
                if src[j] == '"':
                    break
                buf.append(src[j])
                j += 1
            s = "".join(buf)
            before = src[max(0, i - 40):i]
            if re.search(r"\binfo\s*=\s*$", before):
                owner = short[0] if short else (".".join(stack) if stack else "")
                out.append((owner, s))
            elif last_name and re.search(rf"\b{re.escape(last_name)}\s*$", before):
                descs[(".".join(stack) if stack and stack[-1] == last_name else last_name)] = s
                last_name = None
            i = j + 1
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif c == ";" and depth == 0:
            short = None
        if c.isalpha() and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] in "_.")):
            if src.startswith("end", i):
                me = re.match(r"end\s+([A-Za-z_]\w*)\s*;", src[i:i + 200])
                if me and stack and stack[-1] == me.group(1):
                    stack.pop()
                    i += me.end()
                    continue
            mc = CLS.match(src, i)
            if mc and depth == 0:
                name = mc.group(2)
                k = mc.end()
                rest = src[k:k + 200].lstrip()
                if rest.startswith("=") and not rest.startswith("=="):
                    short = (".".join(stack + [name]),)
                    last_name = name
                else:
                    stack.append(name)
                    last_name = name
                i = k
                continue
            mw = re.match(r"[A-Za-z_]\w*", src[i:])
            i += mw.end() if mw else 1
            continue
        i += 1
    res = []
    for owner, html in out:
        res.append((owner, descs.get(owner, descs.get(owner.split(".")[-1], "")), html))
    return res, within


def _mbl_file(path):
    try:
        src = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return path, []
    docs, within = parse_mo(src)
    out = []
    for owner, desc, html in docs:
        full = ".".join(x for x in (within, owner) if x)
        html = re.sub(r"<img[^>]*>", "", html)
        md = clean_md(pandoc(html, "html")) if html.strip() else ""
        if len(md) >= 80:
            out.append((full, desc, md))
    return path, out


def mbl(sink: Sink):
    root = os.path.join(FILES, "modelica-buildings")
    files = sorted(f for f in glob.glob(os.path.join(root, "Buildings", "**", "*.mo"), recursive=True)
                   if "/Obsolete/" not in f)
    with ProcessPoolExecutor(48) as ex:
        res = list(ex.map(_mbl_file, files, chunksize=8))
    bypkg = defaultdict(list)   # package dir -> [(full, desc, md, file)]
    for path, docs in res:
        d = os.path.dirname(path)
        if os.path.basename(path) == "package.mo":
            pass
        for full, desc, md in docs:
            bypkg[os.path.relpath(d, root)].append((full, desc, md, path))
    for pdir in sorted(bypkg):
        pkg = pdir.replace("/", ".")
        entries = sorted(bypkg[pdir], key=lambda e: (e[0] != pkg, e[0]))
        g36pkg = pkg.startswith("Buildings.Controls.OBC.ASHRAE.G36") or bool(re.search(r"Guideline36|G36", pkg))
        a, b = [], []
        for full, desc, md, path in entries:
            block = f"## {full}" + (f"\n\n*{desc}*" if desc else "") + f"\n\n{md}\n"
            (b if g36pkg or G36.search(md) or re.search(r"Guideline36|G36", full) else a).append(block)
        url = f"{WEB['modelica-buildings']}/tree/{VERS['modelica-buildings'][1]}/{pdir}"
        hdr = f"# Modelica Buildings Library: {pkg}\n\n"
        if a:
            sink.add("modelica-buildings", f"mbl/{pkg}", f"Modelica Buildings Library {pkg}", url, hdr + "\n".join(a),
                     pdir, "mo-html", topics=["modelica", pkg.split(".")[1] if "." in pkg else pkg])
        if b:
            sink.add("modelica-buildings", f"mbl-g36/{pkg}", f"Modelica Buildings Library {pkg} (Guideline 36 related)",
                     url, hdr + "\n".join(b), pdir, "mo-html", tier="B",
                     notes="paraphrases ASHRAE G36: documentation of Guideline 36 sequence implementations or class "
                           "docs citing Guideline 36; held in tier B until LBNL/ASHRAE clarify (code itself is BSD)",
                     topics=["modelica", "g36"])


# ----------------------------------------------------------------------------------------------- Brick
def brick(sink: Sink):
    import rdflib
    from rdflib.namespace import OWL, RDF, RDFS, SKOS
    bd = os.path.join(FILES, "Brick-release-v1.5.0")
    g = rdflib.Graph()
    g.parse(os.path.join(bd, "Brick-only.ttl"))
    full = rdflib.Graph()
    full.parse(os.path.join(bd, "Brick.ttl"))
    BR = rdflib.Namespace("https://brickschema.org/schema/Brick#")
    SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")

    def loc(u):
        s = str(u)
        return s.split("#")[-1] if "#" in s else s.rstrip("/").split("/")[-1]

    def lab(u):
        for gg in (g, full):
            v = gg.value(u, RDFS.label)
            if v:
                return str(v)
        return loc(u).replace("_", " ")

    classes = {c for c in g.subjects(RDF.type, OWL.Class) if str(c).startswith(str(BR))}
    parents = {c: sorted({p for p in g.objects(c, RDFS.subClassOf) if p in classes}, key=str) for c in classes}
    children = defaultdict(list)
    for c, ps in parents.items():
        for p in ps:
            children[p].append(c)

    def entry(c):
        L = [f"### {loc(c)}", f"Brick class: brick:{loc(c)}", f"Label: {lab(c)}"]
        d = g.value(c, SKOS.definition) or g.value(c, RDFS.comment)
        if d:
            L.append(f"Definition: {d}")
        if parents[c]:
            L.append("Parent classes: " + ", ".join(loc(p) for p in parents[c]))
        eq = sorted({loc(e) for e in g.objects(c, OWL.equivalentClass) if isinstance(e, rdflib.URIRef)}
                    | {loc(e) for e in g.subjects(OWL.equivalentClass, c)})
        if eq:
            L.append("Equivalent classes: " + ", ".join(eq))
        al = sorted({loc(e) for e in g.objects(c, BR.aliasOf)} | {loc(e) for e in g.subjects(BR.aliasOf, c)})
        if al:
            L.append("Aliases: " + ", ".join(al))
        if children[c]:
            L.append("Subclasses: " + ", ".join(sorted(loc(k) for k in children[c])))
        tags = sorted(loc(t) for t in g.objects(c, BR.hasAssociatedTag))
        if tags:
            L.append("Tags: " + ", ".join(tags))
        q = [lab(x) for x in g.objects(c, BR.hasQuantity)]
        if q:
            L.append("Measured quantity: " + ", ".join(sorted(q)))
        sb = [loc(x) for x in g.objects(c, BR.hasSubstance)]
        if sb:
            L.append("Substance/medium: " + ", ".join(sorted(sb)))
        props = []
        for ps in g.objects(c, SH.property):
            path = g.value(ps, SH.path)
            if path is not None and isinstance(path, rdflib.URIRef):
                props.append(loc(path))
        if props:
            L.append("Entity properties: " + ", ".join(sorted(set(props))))
        sa = [str(x) for x in g.objects(c, RDFS.seeAlso)]
        if sa:
            L.append("See also: " + ", ".join(sa))
        if (c, OWL.deprecated, rdflib.Literal(True)) in g:
            v = g.value(c, BR.deprecatedInVersion)
            r = g.value(c, BR.isReplacedBy)
            msg = g.value(c, BR.deprecationMitigationMessage)
            L.append(f"Deprecated in Brick {v or '?'}" + (f"; replaced by {loc(r)}" if r else "") + (f". {msg}" if msg else ""))
        return "\n".join(L)

    roots = sorted([c for c in classes if not parents[c]], key=loc)
    url = f"{WEB['Brick']}/releases/tag/v1.5.0"
    ttl = os.path.join(bd, "Brick-only.ttl")
    ent = {c: entry(c) for c in classes}
    placed = set()

    def subtree(c, acc=None, seen=None):
        acc, seen = (acc if acc is not None else []), (seen if seen is not None else set())
        if c in seen or c in placed:
            return acc
        seen.add(c)
        acc.append(c)
        for k in sorted(children[c], key=loc):
            subtree(k, acc, seen)
        return acc

    def emit(c, path):
        nodes = subtree(c)
        if not nodes:
            return
        size = sum(len(ent[n]) for n in nodes)
        name = " > ".join(path + [loc(c)])
        if size <= 60000 or not children[c]:
            placed.update(nodes)
            sink.add("Brick", f"brick/class/{slug('/'.join(path[2:] + [loc(c)]) or loc(c))}",
                     f"Brick Schema v1.5.0 classes: {name} ({len(nodes)} classes)", url,
                     f"# Brick Schema v1.5.0 class reference: {name}\n\n" + "\n\n".join(ent[n] for n in nodes),
                     ttl, "ttl", topics=["brick"] + [p for p in path[2:3]])
            return
        placed.add(c)
        small, big = [], []
        for k in sorted(children[c], key=loc):
            if k in placed:
                continue
            ks = sum(len(ent[n]) for n in subtree(k))
            (big if ks > 8000 else small).append(k)
        head = [c]
        for k in small:
            head += [n for n in subtree(k) if n not in head]
        placed.update(head)
        sink.add("Brick", f"brick/class/{slug('/'.join(path[2:] + [loc(c)]) or loc(c))}-overview",
                 f"Brick Schema v1.5.0 classes: {name} (overview, {len(head)} classes)", url,
                 f"# Brick Schema v1.5.0 class reference: {name}\n\n" + "\n\n".join(ent[n] for n in head),
                 ttl, "ttl", topics=["brick"])
        for k in big:
            emit(k, path + [loc(c)])

    for r in roots:
        emit(r, [])
    # relationships / properties
    L = ["# Brick Schema v1.5.0 relationships and properties"]
    for kind in (OWL.ObjectProperty, OWL.DatatypeProperty, RDF.Property):
        for p in sorted({p for p in g.subjects(RDF.type, kind) if str(p).startswith(str(BR))}, key=loc):
            d = g.value(p, SKOS.definition) or g.value(p, RDFS.comment)
            inv = g.value(p, OWL.inverseOf)
            dom, rng = g.value(p, RDFS.domain), g.value(p, RDFS.range)
            sup = [loc(x) for x in g.objects(p, RDFS.subPropertyOf)]
            s = [f"### {loc(p)} ({loc(kind)})", f"Label: {lab(p)}"]
            if d:
                s.append(f"Definition: {d}")
            if inv:
                s.append(f"Inverse: {loc(inv)}")
            if sup:
                s.append("Sub-property of: " + ", ".join(sup))
            if isinstance(dom, rdflib.URIRef):
                s.append(f"Domain: {loc(dom)}")
            if isinstance(rng, rdflib.URIRef):
                s.append(f"Range: {loc(rng)}")
            if len(s) > 2 or d:
                L.append("\n".join(s))
    sink.add("Brick", "brick/relationships", "Brick Schema v1.5.0 relationships and properties", url, "\n\n".join(L),
             os.path.join(bd, "Brick-only.ttl"), "ttl", topics=["brick", "relationships"])
    # tags
    TAG = rdflib.Namespace("https://brickschema.org/schema/BrickTag#")
    T = ["# Brick Schema v1.5.0 tags", "Brick tags are atomic labels; a class is described by its set of tags."]
    tags = sorted({t for t in g.subjects(RDF.type, BR.Tag)}, key=loc)
    use = defaultdict(list)
    for c in classes:
        for t in g.objects(c, BR.hasAssociatedTag):
            use[t].append(loc(c))
    for t in tags:
        d = g.value(t, SKOS.definition) or g.value(t, RDFS.comment)
        ex = sorted(use.get(t, []))[:12]
        T.append(f"- {loc(t)}" + (f": {d}" if d else "") + (f" (used by e.g. {', '.join(ex)})" if ex else ""))
    sink.add("Brick", "brick/tags", "Brick Schema v1.5.0 tags", url, "\n".join(T),
             os.path.join(bd, "Brick-only.ttl"), "ttl", topics=["brick", "tags"])
    readme = os.path.join(FILES, "Brick", "README.md")
    sink.add("Brick", "brick/README", "Brick Schema README", blob("Brick", "README.md"),
             clean_md(pandoc(open(readme).read(), "gfm")), readme, "md", topics=["brick"])


# ----------------------------------------------------------------------------------------------- Haystack
def strip_hdr(t):
    t = re.sub(r"\A(\s*//[^\n]*\n)+", "", t)                # // copyright headers (trio, xeto)
    t = re.sub(r"\A\*{10,}\n(\*\*[^\n]*\n)+\*{10,}\n", lambda m: "\n".join(
        l[2:].strip() for l in m.group(0).splitlines() if l.startswith("** title")) + "\n", t)  # fandoc header
    return t.strip()


def haystack(sink: Sink):
    hd = os.path.join(FILES, "haystack-defs")
    for f in sorted(glob.glob(os.path.join(hd, "src", "*", "lib", "*.trio"))):
        rel = os.path.relpath(f, hd)
        lib, name = rel.split("/")[1], os.path.basename(f)[:-5]
        sink.add("haystack-defs", f"haystack/defs/{lib}/{name}", f"Project Haystack 4 defs: {lib} {name}",
                 blob("haystack-defs", rel), f"# Project Haystack defs ({lib}): {name}\n\n" + strip_hdr(open(f).read()),
                 f, "trio", topics=["haystack", lib])
    for f in sorted(glob.glob(os.path.join(hd, "src", "*", "doc", "*.fandoc"))):
        rel = os.path.relpath(f, hd)
        name = os.path.basename(f)[:-7]
        if name in ("ChangeLog",):
            continue
        sink.add("haystack-defs", f"haystack/doc/{name}", f"Project Haystack documentation: {name}",
                 blob("haystack-defs", rel), f"# Project Haystack: {name}\n\n" + strip_hdr(open(f).read()), f, "fandoc",
                 topics=["haystack", "doc"])
    xd = os.path.join(FILES, "xeto")
    for f in sorted(glob.glob(os.path.join(xd, "src", "xeto", "*", "*.md"))):
        rel = os.path.relpath(f, xd)
        lib, name = rel.split("/")[2], os.path.basename(f)[:-3]
        sink.add("xeto", f"xeto/doc/{lib}/{name}", f"Project Haystack Xeto docs: {lib} {name}", blob("xeto", rel),
                 clean_md(pandoc(open(f).read(), "gfm")), f, "md", topics=["haystack", "xeto", lib])
    for d in sorted(glob.glob(os.path.join(xd, "src", "xeto", "*"))):
        xs = sorted(glob.glob(os.path.join(d, "*.xeto")))
        if not xs:
            continue
        lib = os.path.basename(d)
        if lib.startswith("sys") or lib.startswith("doc.xeto"):   # core type-system internals: low domain value
            continue
        body = "\n\n".join(f"## {os.path.basename(x)}\n\n```xeto\n{strip_hdr(open(x).read())}\n```" for x in xs)
        sink.add("xeto", f"xeto/spec/{lib}", f"Project Haystack Xeto specs: {lib}",
                 f"{WEB['xeto']}/tree/{VERS['xeto'][1]}/{os.path.relpath(d, xd)}",
                 f"# Xeto library {lib}\n\n{body}", d, "xeto", topics=["haystack", "xeto", lib])


# ----------------------------------------------------------------------------------------------- REC
def rec(sink: Sink):
    import rdflib
    from rdflib.namespace import OWL, RDF, RDFS
    rd = os.path.join(FILES, "rec")
    f = os.path.join(rd, "Source", "SHACL", "RealEstateCore", "rec.ttl")
    g = rdflib.Graph()
    g.parse(f)
    SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    REC = "https://w3id.org/rec#"

    def loc(u):
        return str(u).split("#")[-1]

    classes = sorted({c for c in g.subjects(RDF.type, RDFS.Class) if str(c).startswith(REC)}, key=loc)
    L = ["# RealEstateCore v4.1 ontology: classes (REC namespace; Brick-derived classes omitted)"]
    for c in classes:
        s = [f"### rec:{loc(c)}", f"Label: {g.value(c, RDFS.label) or loc(c)}"]
        cm = g.value(c, RDFS.comment)
        if cm:
            s.append(f"Description: {cm}")
        ps = [loc(p) for p in g.objects(c, RDFS.subClassOf)]
        if ps:
            s.append("Parent classes: " + ", ".join(sorted(ps)))
        kids = sorted(loc(k) for k in g.subjects(RDFS.subClassOf, c))
        if kids:
            s.append("Subclasses: " + ", ".join(kids))
        pr = []
        for p in g.objects(c, SH.property):
            path, cl, dt = g.value(p, SH.path), g.value(p, SH["class"]), g.value(p, SH.datatype)
            if isinstance(path, rdflib.URIRef):
                pr.append(loc(path) + (f" -> {loc(cl)}" if cl else (f" ({loc(dt)})" if dt else "")))
        if pr:
            s.append("Properties: " + "; ".join(sorted(set(pr))))
        L.append("\n".join(s))
    P = ["## Properties"]
    for p in sorted({p for p in g.subjects(RDF.type, OWL.ObjectProperty)} | {p for p in g.subjects(RDF.type, OWL.DatatypeProperty)}
                    | {p for p in g.subjects(RDF.type, RDF.Property)}, key=loc):
        if not str(p).startswith(REC):
            continue
        cm = g.value(p, RDFS.comment)
        P.append(f"- rec:{loc(p)}" + (f": {cm}" if cm else "") +
                 (f" (inverse of {loc(g.value(p, OWL.inverseOf))})" if g.value(p, OWL.inverseOf) else ""))
    sink.add("rec", "rec/ontology", "RealEstateCore v4.1 ontology class and property reference",
             blob("rec", "Source/SHACL/RealEstateCore/rec.ttl"), "\n\n".join(L) + "\n\n" + "\n".join(P), f, "ttl",
             topics=["rec", "ontology"])
    for m in [os.path.join(rd, "README.md")] + sorted(glob.glob(os.path.join(rd, "OntologyDecisionRecords", "*.md"))):
        rel = os.path.relpath(m, rd)
        sink.add("rec", f"rec/{slug(rel[:-3])}", f"RealEstateCore: {os.path.basename(m)[:-3]}", blob("rec", rel),
                 clean_md(pandoc(open(m).read(), "gfm")), m, "md", topics=["rec"])


# ----------------------------------------------------------------------------------------------- BuildingSync
def buildingsync(sink: Sink):
    from lxml import etree
    bd = os.path.join(FILES, "buildingsync")
    xsd = os.path.join(bd, "BuildingSync.xsd")
    XS = "{http://www.w3.org/2001/XMLSchema}"
    tree = etree.parse(xsd)
    groups = defaultdict(list)

    def doc(el):
        d = el.find(f"{XS}annotation/{XS}documentation")
        return " ".join((d.text or "").split()) if d is not None and d.text else ""

    def enums(el):
        out = []
        for e in el.iter(f"{XS}enumeration"):
            v = e.get("value")
            dd = doc(e)
            out.append(v + (f" ({dd})" if dd else ""))
        return out

    for el in tree.iter(f"{XS}element", f"{XS}complexType", f"{XS}simpleType", f"{XS}attribute"):
        name = el.get("name")
        if not name:
            continue
        path, p = [], el.getparent()
        while p is not None:
            if p.tag in (f"{XS}element", f"{XS}complexType") and p.get("name"):
                path.append(p.get("name"))
            p = p.getparent()
        path = list(reversed(path))
        d = doc(el)
        own_enums = []
        st = el.find(f"{XS}simpleType")
        if el.tag == f"{XS}simpleType":
            own_enums = enums(el)
        elif st is not None:
            own_enums = enums(st)
        if not d and not own_enums:
            continue
        kind = el.tag.replace(XS, "")
        s = [f"### auc:{name} ({kind})"]
        if path:
            s.append("Context: " + " > ".join(path))
        if el.get("type"):
            s.append(f"Type: {el.get('type')}")
        if d:
            s.append(f"Documentation: {d}")
        if own_enums:
            s.append("Allowed values: " + "; ".join(own_enums[:80]) + (" ..." if len(own_enums) > 80 else ""))
        top = path[0] if path else name
        groups[top].append("\n".join(s))
    # group small top-level groups together
    url = blob("buildingsync", "BuildingSync.xsd")
    big, misc = [], []
    for top in sorted(groups):
        (big if sum(map(len, groups[top])) > 20000 else misc).append(top)
    for top in big:
        sink.add("buildingsync", f"buildingsync/schema/{slug(top)}", f"BuildingSync v2.7.0 schema reference: {top}", url,
                 f"# BuildingSync v2.7.0 schema: {top}\n\n" + "\n\n".join(groups[top]), xsd, "xsd",
                 topics=["buildingsync", "schema"])
    body = "\n\n".join(e for t in misc for e in groups[t])
    sink.add("buildingsync", "buildingsync/schema/types", "BuildingSync v2.7.0 schema reference: shared types and elements",
             url, "# BuildingSync v2.7.0 schema: shared types and elements\n\n" + body, xsd, "xsd",
             topics=["buildingsync", "schema"])
    docrepo(sink, "buildingsync", ["README.md", "docs/*.md", "docs/notebooks/*.md", "proposals/**/*.md"])


# ----------------------------------------------------------------------------------------------- generic doc repos
SKIPNAME = re.compile(r"(CHANGELOG|CHANGES|HISTORY|ReleaseNotes|CONTRIBUTING|CODE_OF_CONDUCT|SECURITY|LICENSE|AUTHORS|"
                      r"CLAUDE|contributors)", re.I)


def _read_doc(path):
    ext = path.rsplit(".", 1)[-1].lower()
    raw = open(path, encoding="utf-8", errors="replace").read()
    if ext == "ipynb":
        try:
            nb = json.loads(raw)
        except json.JSONDecodeError:
            return path, ""
        parts = []
        for c in nb.get("cells", []):
            src = "".join(c.get("source", []))
            if not src.strip():
                continue
            parts.append(src if c.get("cell_type") == "markdown" else f"```python\n{src}\n```")
        return path, clean_md("\n\n".join(parts))
    if ext == "html":
        raw = re.sub(r"<(script|style)\b.*?</\1>", "", raw, flags=re.S | re.I)
        return path, clean_md(pandoc(raw, "html"))
    if ext == "rst":
        raw = re.sub(r"^\.\. (auto\w+|toctree|automodule)::.*?(?=^\S)", "", raw, flags=re.M | re.S)
        out = pandoc(raw, "rst")
        return path, clean_md(out) if out else raw
    if ext == "md":
        return path, clean_md(pandoc(raw, "gfm+tex_math_dollars"))
    return path, raw


def docrepo(sink: Sink, repo, patterns, exclude=None, notes_fn=None, prefix=None):
    base = os.path.join(FILES, repo)
    files = []
    for p in patterns:
        files += glob.glob(os.path.join(base, p), recursive=True)
    files = sorted(set(f for f in files if os.path.isfile(f) and "/.git/" not in f and not SKIPNAME.search(os.path.basename(f))
                       and not (exclude and re.search(exclude, os.path.relpath(f, base)))))
    with ProcessPoolExecutor(32) as ex:
        res = list(ex.map(_read_doc, files, chunksize=2))
    for path, txt in res:
        rel = os.path.relpath(path, base)
        m = re.search(r"^#{1,3} (.+)$", txt, re.M)
        title = (m.group(1).strip() if m else os.path.splitext(os.path.basename(rel))[0])[:120]
        if len(title) < 25 or os.path.basename(rel).lower().startswith(("index", "readme")):
            ctx = os.path.dirname(rel).replace("/doc", "").replace("docs/source/", "").strip("/")
            title = f"{ctx} - {title}" if ctx else title
        tier, notes = None, ""
        ng = len(G36.findall(txt))
        if ng >= 3:
            tier, notes = "B", f"mentions ASHRAE Guideline 36 {ng}x: may paraphrase G36; held in tier B pending clarification"
        elif ng:
            notes = f"mentions ASHRAE Guideline 36 {ng}x (reference only)"
        if repo == "BAC0":
            notes = (notes + "; " if notes else "") + "LGPL-3.0 copyleft: share-alike shard, include licence text"
        sink.add(repo, f"{prefix or repo}/{slug(os.path.splitext(rel)[0])}", f"{LIC[repo][2].split(' (')[-1].rstrip(')')}: {title}"
                 if "(" in LIC[repo][2] else f"{repo}: {title}", blob(repo, rel), txt, path, rel.rsplit(".", 1)[-1],
                 tier=tier, notes=notes, topics=[repo])


def others(sink: Sink):
    docrepo(sink, "volttron", ["docs/source/**/*.rst", "docs/source/**/*.md", "README.md"])
    docrepo(sink, "volttron-pnnl-applications", ["**/*.md", "**/*.rst"], exclude=r"(^|/)(tests?|test_data)/")
    docrepo(sink, "boptest", ["README.md", "testcases/*/doc/*.html", "testcases/*/doc/source/*.rst", "testcases/*/README*",
                              "docs/design/source/*.rst", "docs/**/*.md", "docs/workshops/**/*.ipynb", "service/**/*.md"],
            exclude=r"/build/|/reviews/")
    docrepo(sink, "bacpypes", ["README.md", "doc/source/**/*.rst"])
    docrepo(sink, "bacpypes3", ["README.md", "doc/source/**/*.md", "doc/source/**/*.rst"])
    docrepo(sink, "BAC0", ["README.md", "doc/source/*.rst"], exclude=r"BAC0\.[\w.]*rst$|modules\.rst$")
    docrepo(sink, "open-fdd", ["README.md", "docs/**/*.md", "openfdd_agent_spec/**/*.md"])
    docrepo(sink, "sbsim", ["README.md", "docs/**/*.md"])


# ----------------------------------------------------------------------------------------------- main
VERS = {}
STEPS = {"eplus": eplus, "mbl": mbl, "brick": brick, "haystack": haystack, "rec": rec, "buildingsync": buildingsync,
         "others": others}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    if a.clone:
        clone()
    for r in REPOS:
        VERS[r] = version(r)
    sink = Sink()
    for k, fn in STEPS.items():
        if a.only and k not in a.only.split(","):
            continue
        n0 = len(sink.rows)
        fn(sink)
        print(f"{k}: {len(sink.rows) - n0} records, {sum(r['n_chars'] for r in sink.rows[n0:]):,} chars", flush=True)
    write_text(GROUP, sink.rows)
    print("total", len(sink.rows), sum(r["n_chars"] for r in sink.rows))


if __name__ == "__main__":
    main()
