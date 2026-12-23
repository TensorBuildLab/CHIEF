"""Build the deposit package of CHIEF-K from the assembled corpus. Nothing is uploaded.

    python -m chief.process.make_release [--version 2.0]

Reads data/chief/v2/ and data/chief/qa/. Writes data/chief/release/chief-k-v<version>/:
  chief_k_tierA.jsonl.gz        text and metadata, public domain and attribution licences
  chief_k_tierA-SA.jsonl.gz     text and metadata, share-alike licences (kept apart because of the licence terms)
  chief_k_register_tierB.jsonl  metadata and address only, no text (research-only tier)
  manifest.csv                  one row per document of all tiers, no text
  assembly_decisions.jsonl      records dropped or held at assembly, with the reason
  questions_kuphaldt_socratic.jsonl, questions_nrc_gfe.jsonl
  ATTRIBUTION.md                publishers, licences and required credit lines, with counts
  DATASHEET.md, README.md, SHA256SUMS
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import hashlib
import json
import os
import shutil

from chief.process.clean import ROOT

TERMS = {
    "PD-USGov": "Work of the United States Government; no copyright in the United States (17 U.S.C. 105). Copyright may subsist in other countries.",
    "OGL-UK-3.0": "Open Government Licence v3.0. Credit line: 'Contains public sector information licensed under the Open Government Licence v3.0.'",
    "CC-BY-4.0": "Creative Commons Attribution 4.0 International. Credit the author or publisher named in each record, give the address and state changes.",
    "CC-BY": "Creative Commons Attribution (version as stated at the source). Credit the author or publisher named in each record.",
    "CC-BY-SA-4.0": "Creative Commons Attribution-ShareAlike 4.0 International. Adaptations must carry the same licence.",
    "CC-BY-SA": "Creative Commons Attribution-ShareAlike (version as stated at the source).",
}
NOTES = """## Conditions that go beyond a credit line
- **International Energy Agency reports** (CC BY 4.0): credit in the form 'IEA (year), title, IEA, Paris, address,
  Licence: CC BY 4.0'. Third-party material inside a report is not covered. A derived work must state that it
  is not endorsed by the IEA.
- **O\\*NET** (CC BY 4.0): 'This work includes information from the O\\*NET Database by the U.S. Department of
  Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. O\\*NET is a
  trademark of USDOL/ETA.' The records are modified (selected and reformatted); USDOL/ETA has not approved,
  endorsed or tested the modifications.
- **UK Health and Safety Executive and GOV.UK** (Open Government Licence v3.0): the licence does not cover logos,
  third-party material or personal data.
- **SkillsCommons course materials** (CC BY): produced by the named colleges under US Department of Labor
  TAACCCT grants; the Department makes no guarantees about the materials.
- **Software documentation**: under each project's own licence (BSD-style, Apache-2.0, MIT, AFL-3.0, LGPL-3.0);
  keep the project's copyright notice with the text.
- **US Government works**: the public-domain status holds in the United States. Tier A rests, for part of the
  federal documents, on a written rule about authorship and not on a statement in the document; the field
  `licence_basis` says which. This is an evidence record, not legal advice.
"""


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="2.0")
    a = ap.parse_args()
    out = os.path.join(ROOT, "release", f"chief-k-v{a.version}")
    os.makedirs(out, exist_ok=True)
    st = collections.defaultdict(lambda: [0, 0, 0])
    credit = collections.defaultdict(lambda: [0, 0])
    fa = gzip.open(os.path.join(out, "chief_k_tierA.jsonl.gz"), "wt", encoding="utf-8")
    fs = gzip.open(os.path.join(out, "chief_k_tierA-SA.jsonl.gz"), "wt", encoding="utf-8")
    fb = open(os.path.join(out, "chief_k_register_tierB.jsonl"), "w")
    cols = ["id", "tier", "grade", "kind", "group", "source", "title", "publisher", "year", "license", "licence_basis",
            "url", "n_chars", "n_words", "relevance", "sha256"]
    fm = open(os.path.join(out, "manifest.csv"), "w", newline="")
    wr = csv.DictWriter(fm, fieldnames=cols, extrasaction="ignore")
    wr.writeheader()
    for l in open(os.path.join(ROOT, "v2", "K_knowledge.jsonl")):
        r = json.loads(l)
        wr.writerow(r)
        st[r["tier"]][0] += 1
        st[r["tier"]][1] += r["n_chars"]
        st[r["tier"]][2] += r["n_words"]
        k = (r["tier"], r["license"] or "", (r["publisher"] or "")[:90])
        credit[k][0] += 1
        credit[k][1] += r["n_chars"]
        if r["tier"] == "A":
            fa.write(l)
        elif r["tier"] == "A-SA":
            fs.write(l)
        else:
            r.pop("text")
            fb.write(json.dumps(r, ensure_ascii=False) + "\n")
    for f in (fa, fs, fb, fm):
        f.close()
    shutil.copy(os.path.join(ROOT, "v2", "decisions.jsonl"), os.path.join(out, "assembly_decisions.jsonl"))
    nq = {}
    for src, dst in (("kuphaldt_socratic.jsonl", "questions_kuphaldt_socratic.jsonl"), ("nrc_gfe.jsonl", "questions_nrc_gfe.jsonl")):
        shutil.copy(os.path.join(ROOT, "qa", src), os.path.join(out, dst))
        nq[dst] = sum(1 for _ in open(os.path.join(out, dst)))

    with open(os.path.join(out, "ATTRIBUTION.md"), "w") as f:
        f.write("# CHIEF-K: publishers, licences and credit\n\nEvery record names its publisher, address, licence and the "
                "evidence for the licence (`license_evidence`, `licence_basis`). This file summarises them.\n\n## Licence terms\n\n")
        for k, v in TERMS.items():
            f.write(f"- `{k}`: {v}\n")
        f.write("\n" + NOTES + "\n## Publishers by tier and licence\n\n| Tier | Licence | Publisher | Documents | Tokens (k, chars/4) |\n|---|---|---|---|---|\n")
        for (tier, lic, pub), (n, ch) in sorted(credit.items(), key=lambda x: (x[0][0], -x[1][1])):
            f.write(f"| {tier} | {lic} | {pub or '(not recorded)'} | {n} | {ch / 4e3:.0f} |\n")

    T = lambda t: f"{st[t][0]:,} documents, {st[t][1] / 1e6:.1f} M characters, {st[t][2] / 1e6:.2f} M words"
    readme = f"""# CHIEF-K version {a.version}

A corpus of human-written text on the operation and maintenance of building systems, with the licence evidence
stored per record. Built by the TensorBuild Lab, University of Arizona. Method and limits: see the paper and
`DATASHEET.md`. Credit lines and licence conditions: `ATTRIBUTION.md`.

| File | Content |
|---|---|
| `chief_k_tierA.jsonl.gz` | {T('A')}; public domain or attribution licences |
| `chief_k_tierA-SA.jsonl.gz` | {T('A-SA')}; share-alike licences |
| `chief_k_register_tierB.jsonl` | {T('B')}; metadata and address only, the text is not distributed |
| `manifest.csv` | all documents, no text |
| `assembly_decisions.jsonl` | records dropped or held at assembly |
| `questions_kuphaldt_socratic.jsonl` | {nq['questions_kuphaldt_socratic.jsonl']:,} questions with answers (CC BY) |
| `questions_nrc_gfe.jsonl` | {nq['questions_nrc_gfe.jsonl']:,} multiple-choice questions (US Government work) |

One JSON object per line. Fields: `id`, `group`, `source`, `title`, `url`, `publisher`, `year`, `license`, `tier`
(A, A-SA, B), `licence_basis`, `license_evidence`, `grade` (G1 government and public bodies, G2 textbooks and course
material, G3 software documentation), `kind`, `n_chars`, `n_words`, `relevance` (building-operations terms per 100
words of the first 20,000 characters; a weak proxy), `sha256` (of the case-folded, whitespace-collapsed text),
`notes`, `text`.

No record was written or rewritten by a language model. The corpus is a snapshot: regulations and criteria
change, some documents are superseded editions, and nothing here is a source of current requirements.
"""
    open(os.path.join(out, "README.md"), "w").write(readme)
    ds = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "paper", "DATASHEET.md")
    if os.path.exists(ds):
        shutil.copy(ds, os.path.join(out, "DATASHEET.md"))
    with open(os.path.join(out, "SHA256SUMS"), "w") as f:
        for n in sorted(os.listdir(out)):
            if n != "SHA256SUMS":
                f.write(f"{sha(os.path.join(out, n))}  {n}\n")
    for n in sorted(os.listdir(out)):
        print(f"{os.path.getsize(os.path.join(out, n)) / 1e6:9.2f} MB  {n}")


if __name__ == "__main__":
    main()
