"""Analyse the two completed review workbooks (see REVIEW_PROTOCOL.md).

    <python with openpyxl> chief/review/analyse_review.py [reviewer_A.xlsx reviewer_B.xlsx]

Writes chief/paper/review_results.json: per source family and for the corpus, the share of records judged
on topic (2), partly (1), off topic (0); cleanly extracted; with third-party material; with a sign of model
writing. 95% Wilson intervals per family; corpus figures are weighted by the number of documents in each
family (chief/paper/table_families.json). Agreement between reviewers: percentage and Cohen's kappa.
"""
import collections
import json
import math
import os
import sys

from openpyxl import load_workbook

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
D = os.path.join(REPO, "data", "chief", "review")
COLS = dict(on_topic=6, extraction=7, third_party=8, human=9)          # zero-based column index in the sheet


def read(path):
    out = {}
    for row in load_workbook(path, read_only=True)["review"].iter_rows(min_row=2, values_only=True):
        if row[0] is None:
            continue
        out[int(row[0])] = {k: (str(row[i]).strip().lower() if row[i] is not None else None) for k, i in COLS.items()}
    return out


def wilson(k, n, z=1.96):
    if not n:
        return [None, None]
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [(c - h) / d, (c + h) / d]


def kappa(a, b):
    lab = sorted(set(a) | set(b))
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in lab)
    return dict(n=n, agreement=po, kappa=(po - pe) / (1 - pe) if pe < 1 else 1.0)


def main():
    pa = sys.argv[1] if len(sys.argv) > 2 else os.path.join(D, "review_reviewer_A.xlsx")
    pb = sys.argv[2] if len(sys.argv) > 2 else os.path.join(D, "review_reviewer_B.xlsx")
    A, B = read(pa), read(pb)
    sample = {json.loads(l)["no"]: json.loads(l) for l in open(os.path.join(D, "sample.jsonl"))}
    size = {k: v["docs"] for k, v in json.load(open(os.path.join(REPO, "chief/paper/table_families.json"))).items()}
    tests = {"on_topic_2": ("on_topic", {"2"}), "on_topic_1_or_2": ("on_topic", {"1", "2"}),
             "extraction_2": ("extraction", {"2"}), "extraction_usable_1_or_2": ("extraction", {"1", "2"}),
             "third_party_y": ("third_party", {"y"}), "model_written_sign": ("human", {"n"})}
    res = dict(reviewers={}, agreement={})
    for who, R in (("A", A), ("B", B)):
        missing = [n for n in sample if any(R.get(n, {}).get(k) is None for k in COLS)]
        fam = collections.defaultdict(lambda: collections.Counter())
        for n, s in sample.items():
            if n in missing:
                continue
            fam[s["family"]]["n"] += 1
            for t, (col, yes) in tests.items():
                fam[s["family"]][t] += R[n][col] in yes
        out = dict(rows_incomplete=len(missing), families={}, corpus_weighted={})
        for f, c in fam.items():
            out["families"][f] = {t: dict(k=c[t], n=c["n"], share=c[t] / c["n"], ci95=wilson(c[t], c["n"])) for t in tests}
        tot = sum(size[f] for f in fam)
        for t in tests:
            p = sum(size[f] / tot * fam[f][t] / fam[f]["n"] for f in fam)
            var = sum((size[f] / tot) ** 2 * (fam[f][t] / fam[f]["n"]) * (1 - fam[f][t] / fam[f]["n"]) / fam[f]["n"] for f in fam)
            out["corpus_weighted"][t] = dict(share=p, ci95=[max(0, p - 1.96 * math.sqrt(var)), min(1, p + 1.96 * math.sqrt(var))])
        res["reviewers"][who] = out
    both = [n for n in sample if all(A.get(n, {}).get(k) is not None and B.get(n, {}).get(k) is not None for k in COLS)]
    for k in COLS:
        if both:
            res["agreement"][k] = kappa([A[n][k] for n in both], [B[n][k] for n in both])
    json.dump(res, open(os.path.join(REPO, "chief/paper/review_results.json"), "w"), indent=1)
    for who in res["reviewers"]:
        print(who, {t: round(v["share"], 3) for t, v in res["reviewers"][who]["corpus_weighted"].items()},
              "incomplete rows:", res["reviewers"][who]["rows_incomplete"])
    print("agreement", {k: (round(v["agreement"], 3), round(v["kappa"], 3)) for k, v in res["agreement"].items()})


if __name__ == "__main__":
    main()
