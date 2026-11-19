"""Find training documents that overlap held-out documents (13-gram overlap), so they can be dropped.

    python -m chief.bench.decontam      # writes data/chief/bench/contaminated_train_docs.json

Held-out docs come from chief.bench.split. A training doc is flagged if it shares >= MIN_HITS distinct 13-grams with
the held-out text or >= FRAC of its own 13-grams are in it (e.g. a second copy of a held-out manual, a Wikipedia
article quoting it, a Stack Exchange answer pasting it). The same check is applied to benchmark items against the
full training corpus before release (chief.bench.build).
"""
import collections
import glob
import json
import os
import re
from multiprocessing import Pool

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
N = 13
MIN_HITS, FRAC = 50, 0.05
HELD = None


def grams(text):
    w = re.findall(r"\w+", text.lower())
    return {hash(" ".join(w[i:i + N])) for i in range(max(0, len(w) - N + 1))}


def scan(line):
    r = json.loads(line)
    if r["id"] in HELD["docs"]:
        return None
    g = grams(r["text"])
    hit = len(g & HELD["grams"])
    if hit >= MIN_HITS or (g and hit / len(g) >= FRAC):
        return dict(id=r["id"], group=r["group"], hits=hit, frac=round(hit / max(1, len(g)), 4))
    return None


def main():
    global HELD
    os.environ.setdefault("PYTHONHASHSEED", "0")
    held_docs = set(json.load(open(f"{ROOT}/bench/heldout_docs.json"))["docs"])
    hg = set()
    files = sorted(f for f in glob.glob(f"{ROOT}/clean/*.jsonl") if not f.endswith("decisions.jsonl"))
    for f in files:
        for l in open(f):
            r = json.loads(l)
            if r["id"] in held_docs:
                hg |= grams(r["text"])
    print(f"{len(held_docs)} held-out docs, {len(hg):,} distinct 13-grams", flush=True)
    HELD = dict(docs=held_docs, grams=hg)
    flagged = []
    with Pool(24) as pool:                         # fork: workers share HELD
        for f in files:
            res = [x for x in pool.imap_unordered(scan, open(f), chunksize=64) if x]
            flagged += res
            print(os.path.basename(f), len(res), flush=True)
    flagged.sort(key=lambda x: -x["hits"])
    json.dump(dict(n=N, min_hits=MIN_HITS, frac=FRAC, flagged=flagged),
              open(f"{ROOT}/bench/contaminated_train_docs.json", "w"), indent=1)
    print("flagged", len(flagged), collections.Counter(x["group"] for x in flagged))
    for x in flagged[:15]:
        print(x)


if __name__ == "__main__":
    main()
