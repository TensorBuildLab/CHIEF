"""Document-level train / held-out split, fixed before any training.

    python -m chief.bench.split          # writes data/chief/bench/heldout_docs.json

Whole documents are held out (never passages of a document that stays in training), so benchmark questions come
from text the model has not seen. Per group we hold out documents until a target share of the group's L2 items is
reached, skipping very large documents (no single manual dominates the benchmark). Then rare competencies (T9, T12,
T10, T4, T3) are topped up from documents rich in them. Training sets (L1 text, L2 items) must drop these docs;
near-duplicates of held-out text left in training are removed later by chief.bench.decontam.
"""
import collections
import json
import os
import random

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
SHARE = dict(federal=0.06, oer=0.06, onet=0.0, swdocs=0.04, papers=0.015, wiki=0.02, stackexchange=0.01)
MAX_DOC_SHARE = 0.01           # a held-out doc may hold at most 1% of its group's items (but >= 30 items allowed)
RARE = dict(T9=300, T12=300, T10=500, T4=500, T3=600)   # minimum held-out items per rare competency


def main():
    rng = random.Random(20261119)
    items = collections.defaultdict(collections.Counter)    # doc -> taxonomy counter
    n_doc = collections.Counter(); group = {}
    for l in open(f"{ROOT}/gen/qa.jsonl"):
        r = json.loads(l)
        group[r["doc"]] = r["group"]; n_doc[r["doc"]] += len(r["items"])
        for it in r["items"]:
            for t in it["taxonomy"]:
                items[r["doc"]][t] += 1
    tot = collections.Counter()
    for d, n in n_doc.items():
        tot[group[d]] += n
    held = set()
    for g, share in SHARE.items():
        docs = sorted(d for d in n_doc if group[d] == g and n_doc[d] > 0)
        rng.shuffle(docs)
        cap = max(30, MAX_DOC_SHARE * tot[g]); got = 0
        for d in docs:
            if got >= share * tot[g]:
                break
            if n_doc[d] <= cap:
                held.add(d); got += n_doc[d]
    tax = collections.Counter()
    for d in held:
        tax.update(items[d])
    for t, need in RARE.items():                       # top up rare competencies (never onet: it is the taxonomy)
        cands = sorted((d for d in n_doc if d not in held and group[d] != "onet"
                        and n_doc[d] <= max(30, MAX_DOC_SHARE * tot[group[d]])),
                       key=lambda d: -items[d][t] / (n_doc[d] + 5))
        for d in cands:
            if tax[t] >= need:
                break
            held.add(d); tax.update(items[d])
    by = collections.Counter(group[d] for d in held)
    it = collections.Counter()
    for d in held:
        it[group[d]] += n_doc[d]
    os.makedirs(f"{ROOT}/bench", exist_ok=True)
    json.dump(dict(seed=20261119, share=SHARE, rare=RARE, docs=sorted(held),
                   stats=dict(docs=by, items=it, taxonomy=dict(sorted(tax.items(), key=lambda x: int(x[0][1:]))))),
              open(f"{ROOT}/bench/heldout_docs.json", "w"), indent=1)
    print("held-out docs", dict(by)); print("items", dict(it), sum(it.values()))
    print("taxonomy", dict(sorted(tax.items(), key=lambda x: int(x[0][1:]))))


if __name__ == "__main__":
    main()
