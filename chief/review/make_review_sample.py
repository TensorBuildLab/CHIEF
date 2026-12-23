"""Draw the sample for the human review of CHIEF-K and write one workbook per reviewer.

    <python with openpyxl> chief/review/make_review_sample.py [--per-family 30] [--seed 20261223]

Reads data/chief/v2/K_knowledge.jsonl. Writes to data/chief/review/ (not in git: the sheets contain corpus text):
  sample.jsonl                 the drawn records with the excerpt shown to reviewers
  review_reviewer_A.xlsx, review_reviewer_B.xlsx   identical sheets, filled in independently
  topics_checklist.xlsx        the 148 audit topics for a practitioner to mark
Sampling: stratified by source family, the same number of documents from each, drawn at random without
replacement with a fixed seed; from each document one excerpt of about 1,500 characters starting at a random
paragraph. Protocol and scoring: REVIEW_PROTOCOL.md; analysis: analyse_review.py.
"""
import argparse
import json
import os
import random
import sys

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "chief", "paper"))
sys.path.insert(0, os.path.join(REPO, "chief", "audit"))
OUT = os.path.join(REPO, "data", "chief", "review")


def family(r):                                            # same rule as paper/make_figures.py
    g, s, k = r["group"], r.get("source") or "", r["kind"]
    if k == "government research report":
        return "NIST research reports (US)"
    if k == "guide specification":
        return "US federal guide specifications"
    if k == "regulation":
        return "US federal regulations"
    if k == "software or schema documentation":
        return "Software and schema documentation"
    if k == "course material":
        return "College course materials (SkillsCommons)"
    if k == "open textbook":
        return "Open textbooks"
    if g == "open_b" and s in ("hse", "govuk", "nsw", "ausgov", "iea"):
        return "UK, Australian and IEA public bodies"
    return "US federal manuals, criteria and guidance"


def excerpt(text, rng, n=1500):
    paras = [i for i in range(len(text)) if i == 0 or text[i - 1] == "\n"]
    paras = [i for i in paras if i <= max(0, len(text) - n // 2)] or [0]
    i = rng.choice(paras)
    return text[i:i + n].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-family", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20261223)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    rng = random.Random(a.seed)
    fam = {}
    for l in open(os.path.join(REPO, "data/chief/v2/K_knowledge.jsonl")):
        r = json.loads(l)
        fam.setdefault(family(r), []).append(r)
    rows = []
    for f in sorted(fam):
        for r in rng.sample(sorted(fam[f], key=lambda r: r["id"]), min(a.per_family, len(fam[f]))):
            rows.append(dict(family=f, id=r["id"], title=r["title"], publisher=r["publisher"], url=r["url"],
                             license=r["license"], tier=r["tier"], grade=r["grade"], kind=r["kind"],
                             n_chars=r["n_chars"], excerpt=excerpt(r["text"], rng)))
    rng.shuffle(rows)                                     # reviewers do not see the records grouped by family
    for i, r in enumerate(rows, 1):
        r["no"] = i
    with open(os.path.join(OUT, "sample.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    head = ["no", "title", "publisher", "url", "licence", "excerpt",
            "on_topic (2 yes / 1 partly / 0 no)", "extraction (2 clean / 1 minor faults / 0 unusable)",
            "third_party_material (y / n / unsure)", "reads_as_human_written (y / n / unsure)", "notes"]
    for who in ("A", "B"):
        wb = Workbook()
        ws = wb.active
        ws.title = "review"
        ws.append(head)
        for c in ws[1]:
            c.font = Font(bold=True)
            c.alignment = Alignment(wrap_text=True, vertical="top")
        for r in rows:
            ws.append([r["no"]] + [ILLEGAL_CHARACTERS_RE.sub(" ", str(r[k] or "")) for k in ("title", "publisher", "url", "license", "excerpt")]
                      + [None] * 5)
        for col, w in zip("ABCDEFGHIJK", (5, 34, 24, 28, 12, 90, 14, 16, 14, 14, 40)):
            ws.column_dimensions[col].width = w
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for col, vals in (("G", '"0,1,2"'), ("H", '"0,1,2"'), ("I", '"y,n,unsure"'), ("J", '"y,n,unsure"')):
            dv = DataValidation(type="list", formula1=vals, allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{col}2:{col}{len(rows) + 1}")
        ws.freeze_panes = "B2"
        info = wb.create_sheet("instructions")
        for line in open(os.path.join(HERE, "REVIEW_PROTOCOL.md")).read().split("\n"):
            info.append([line])
        info.column_dimensions["A"].width = 120
        wb.save(os.path.join(OUT, f"review_reviewer_{who}.xlsx"))

    from topic_audit import T
    audit = {r["topic"]: r for r in json.load(open(os.path.join(REPO, "chief/audit/topic_audit_2026-12-07_after_phaseB_all.json")))}
    wb = Workbook()
    ws = wb.active
    ws.title = "topics"
    ws.append(["competency", "topic", "search pattern", "tokens (k)", "documents",
               "belongs in an operator's knowledge (y / n)", "better name or split", "notes"])
    for c in ws[1]:
        c.font = Font(bold=True)
    for comp, topic, rx in T:
        ws.append([comp, topic, rx, round(audit[topic]["auth_tok"] / 1e3), audit[topic]["auth_docs"], None, None, None])
    ws.append([])
    ws.append(["", "Topics an operator needs that are missing from this list (add rows below):"])
    for col, w in zip("ABCDEFGH", (11, 40, 60, 11, 11, 22, 30, 40)):
        ws.column_dimensions[col].width = w
    wb.save(os.path.join(OUT, "topics_checklist.xlsx"))
    print(len(rows), "records in", len(fam), "families ->", OUT)


if __name__ == "__main__":
    main()
