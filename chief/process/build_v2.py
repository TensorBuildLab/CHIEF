"""Assemble the knowledge-text component (K) of corpus v2 from the collected groups.

    python -m chief.process.build_v2        # reads data/chief/text/*.jsonl, writes data/chief/v2/ and paper/stats_v2.json

Only human-written source text of authority grades G1 to G3 enters K. The v1 groups of research papers (G4) and
of Wikipedia and Stack Exchange (G5) are not read here; they stay separate shards (CORPUS_V2_PLAN.md, 2.3).
Steps, each with a logged decision per record (data/chief/v2/decisions.jsonl):
  1. normalise text, drop records under 400 characters;
  2. assign the authority grade and document kind from the collection group and source (rules below);
  3. remove exact duplicates (hash of lower-cased, whitespace-collapsed text);
  (records of books held for the PI's decision are set aside before step 3, see HOLD_SOURCES)
  4. remove near duplicates: MinHash (128 permutations) of 5-word shingles over the first 60,000 characters,
     Jaccard >= 0.8. The copy with the stronger licence tier survives, then the earlier group in PRIORITY.
Nothing is rewritten: a kept record's text is the collector's text after whitespace normalisation.
Relevance (building-operations terms per 100 words of the first 20,000 characters) is stored, not used to drop.
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import re
from concurrent.futures import ProcessPoolExecutor

from chief.process.clean import ROOT, minhash, norm_text, relevance

PRIORITY = ["open_b", "open_b_libretexts", "open_b_skillscommons", "federal_a", "federal", "oer", "onet", "swdocs"]
TIER_RANK = {"A": 0, "A-SA": 1, "B": 2}
OUT = os.path.join(ROOT, "v2")
STATS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "paper", "stats_v2.json")

# Authority grade by publisher type. G1: government and public-body manuals, criteria, regulations and guidance.
# G2: textbooks, training curricula and course material by named educators or institutions. G3: official
# documentation of software, schemas and protocols.
G2_SOURCES = {"model", "cleynen", "libretexts", "skillscommons"}
# Held for the PI's decision, as the three books held in libretexts.py: v1 records of books first published on
# BCcampus Pressbooks (robots.txt there carries ai-train=no) and collected from the LibreTexts copy. Basic HVAC
# (Lee, Camosun College) is certain; Sim Labs (Beyenir and Boskovic, BCIT) is probable and to be confirmed.
HOLD_SOURCES = {"bccampus_basic_hvac", "libretexts_workforce_hvac"}


def grade_kind(group, source):
    s = source or ""
    if group == "swdocs":
        return "G3", "software or schema documentation"
    if group in ("oer", "open_b_libretexts"):
        return "G2", "open textbook"
    if group == "open_b_skillscommons":
        return "G2", "course material"
    if group == "onet":
        return "G1", "occupational database"
    if group == "open_b" and s in G2_SOURCES:
        return "G2", "open textbook"
    if s == "nist":
        return "G1", "government research report"
    if s == "iea":
        return "G1", "agency report"
    if "ufgs" in s or s.startswith("nasa") and "spec" in s:
        return "G1", "guide specification"
    if "ecfr" in s or s in ("epa_section608",):
        return "G1", "regulation"
    return "G1", "manual, criteria or guidance"


def year_of(r):
    m = re.search(r"(19[5-9]\d|20[0-2]\d)", str(r.get("date") or r.get("version") or ""))
    return int(m.group(1)) if m else None


def main():
    os.makedirs(OUT, exist_ok=True)
    recs, order = {}, []
    for g in PRIORITY:
        for line in open(os.path.join(ROOT, "text", f"{g}.jsonl")):
            r = json.loads(line)
            r["group"] = g
            r["text"] = norm_text(r.get("text", ""))
            r["n_chars"] = len(r["text"])
            r["tier"] = r.get("tier") or "B"
            rid = r["id"] if r["id"] not in recs else f"{g}:{r['id']}"
            r["id"] = rid
            recs[rid] = r
            order.append(rid)
    rank = {g: i for i, g in enumerate(PRIORITY)}
    order.sort(key=lambda i: (TIER_RANK.get(recs[i]["tier"], 3), rank[recs[i]["group"]]))
    keep, dec = set(order), {}
    for rid in order:
        if recs[rid]["n_chars"] < 400:
            dec[rid] = dict(drop="short", n=recs[rid]["n_chars"])
            keep.discard(rid)
    for rid in order:
        if recs[rid].get("source") in HOLD_SOURCES and rid in keep:
            dec[rid] = dict(drop="held_first_publisher_signal")
            keep.discard(rid)
    seen = {}
    for rid in order:
        if rid not in keep:
            continue
        h = hashlib.sha256(re.sub(r"\s+", " ", recs[rid]["text"]).lower().encode()).hexdigest()
        recs[rid]["sha256"] = h
        if h in seen:
            dec[rid] = dict(drop="exact_dup", of=seen[h])
            keep.discard(rid)
        else:
            seen[h] = rid
    from datasketch import MinHashLSH
    ids = [rid for rid in order if rid in keep]
    with ProcessPoolExecutor(48) as ex:
        hv = dict(ex.map(minhash, [(rid, recs[rid]["text"]) for rid in ids], chunksize=32))
    lsh = MinHashLSH(threshold=0.8, num_perm=128)
    for rid in ids:
        hit = sorted(((hv[rid].jaccard(hv[o]), o) for o in lsh.query(hv[rid])), reverse=True)   # LSH is approximate
        if hit and hit[0][0] >= 0.8:
            dec[rid] = dict(drop="near_dup", of=hit[0][1], jaccard=round(hit[0][0], 3))
            keep.discard(rid)
        else:
            lsh.insert(rid, hv[rid])

    st = collections.defaultdict(collections.Counter)
    with open(os.path.join(OUT, "decisions.jsonl"), "w") as f:
        for rid, d in dec.items():
            f.write(json.dumps(dict(id=rid, group=recs[rid]["group"], title=recs[rid].get("title", ""), **d), ensure_ascii=False) + "\n")
    cols = ("id", "group", "source", "title", "url", "publisher", "year", "license", "tier", "licence_basis", "grade",
            "kind", "n_chars", "n_words", "relevance", "sha256")
    with open(os.path.join(OUT, "K_knowledge.jsonl"), "w") as fk, open(os.path.join(OUT, "manifest.jsonl"), "w") as fm:
        for rid in order:
            r = recs[rid]
            g = r["group"]
            st[g]["in_docs"] += 1
            st[g]["in_chars"] += r["n_chars"]
            if rid not in keep:
                st[g]["drop_" + dec[rid]["drop"]] += 1
                st[g]["drop_chars"] += r["n_chars"]
                continue
            r["grade"], r["kind"] = grade_kind(g, r.get("source"))
            r["year"] = year_of(r)
            r["n_words"] = len(r["text"].split())
            r["relevance"] = round(relevance(r["text"]), 3)
            r.setdefault("licence_basis", "collector record (v1)")
            row = {k: r.get(k) for k in cols}
            fm.write(json.dumps(row, ensure_ascii=False) + "\n")
            fk.write(json.dumps(dict(row, license_evidence=r.get("license_evidence", ""), notes=r.get("notes", ""),
                                     text=r["text"]), ensure_ascii=False) + "\n")
            st[g]["docs"] += 1
            st[g]["chars"] += r["n_chars"]
            st[g]["words"] += r["n_words"]

    kept = [recs[i] for i in order if i in keep]

    def agg(key):
        c = collections.defaultdict(lambda: [0, 0, 0])
        for r in kept:
            k = key(r)
            c[k][0] += 1
            c[k][1] += r["n_chars"]
            c[k][2] += r["n_words"]
        return {str(k): dict(docs=v[0], chars=v[1], words=v[2]) for k, v in sorted(c.items(), key=lambda x: -x[1][1])}

    rel = sorted(r["relevance"] for r in kept)
    lens = sorted(r["n_chars"] for r in kept)
    q = lambda a, p: a[min(len(a) - 1, int(p * len(a)))]
    out = dict(
        note="tokens are estimated as characters / 4 wherever they are quoted; characters and words are exact",
        total=dict(docs=len(kept), chars=sum(lens), words=sum(r["n_words"] for r in kept)),
        input=dict(docs=len(order), chars=sum(recs[i]["n_chars"] for i in order)),
        dropped=dict(collections.Counter(d["drop"] for d in dec.values())),
        by_group={g: dict(st[g]) for g in PRIORITY},
        by_grade=agg(lambda r: r["grade"]), by_tier=agg(lambda r: r["tier"]), by_kind=agg(lambda r: r["kind"]),
        by_grade_tier=agg(lambda r: r["grade"] + " " + r["tier"]),
        by_licence_basis=agg(lambda r: r.get("licence_basis")),
        by_publisher_top=dict(list(agg(lambda r: (r.get("publisher") or "")[:70]).items())[:40]),
        by_decade=agg(lambda r: "unknown" if not r["year"] else f"{r['year'] // 10 * 10}s"),
        year_2023_or_later=agg(lambda r: "2023+" if (r["year"] or 0) >= 2023 else "earlier or unknown"),
        doc_chars_quantiles={p: q(lens, p) for p in (0.05, 0.25, 0.5, 0.75, 0.95)},
        relevance_quantiles={p: q(rel, p) for p in (0.05, 0.25, 0.5, 0.75, 0.95)},
        relevance_below_1_per_100_words=dict(docs=sum(1 for r in kept if r["relevance"] < 1.0),
                                             chars=sum(r["n_chars"] for r in kept if r["relevance"] < 1.0)),
    )
    json.dump(out, open(STATS, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("total", "input", "dropped", "by_grade", "by_tier")}, indent=1))
    for g in PRIORITY:
        print(g, dict(st[g]))


if __name__ == "__main__":
    main()
