"""Clean the collected text: normalise, drop near-empty records, remove exact and near duplicates across all
groups, and score domain relevance.

    python -m chief.process.clean            # reads data/chief/text/*.jsonl, writes data/chief/clean/

Duplicates are resolved by source priority (curated manuals and books beat papers, papers beat wiki/Q&A),
so the copy with the clearest licence and best text survives. Relevance = density of building-operations
terms; wiki and Stack Exchange records below a threshold are dropped (they were collected by category/tag,
which lets some off-topic pages through). All decisions are logged in data/chief/clean/decisions.jsonl.
"""
from __future__ import annotations

import collections
import glob
import hashlib
import json
import os
import re
import unicodedata
from concurrent.futures import ProcessPoolExecutor

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
PRIORITY = ["federal", "oer", "onet", "swdocs", "papers", "wiki", "stackexchange"]
MIN_CHARS = {"stackexchange": 300, "wiki": 800}

TERMS = r"""hvac|chiller|boiler|cooling tower|air[- ]handl|ahu|vav|rtu|rooftop unit|damper|duct|fan coil|heat pump|
compressor|refrigerant|condenser|evaporator|economi[sz]er|thermostat|setpoint|set point|bas|bms|building automation|
bacnet|modbus|brick schema|haystack|control sequence|pid|psychrometric|humidity|dew point|enthalpy|ventilation|
indoor air|iaq|co2|thermal comfort|occupant|zone|supply air|return air|outdoor air|chilled water|hot water|
condenser water|steam|pump|valve|vfd|variable speed|motor|electrical|kwh|kw|demand charge|utility|energy use|
energy efficiency|energy management|retro-?commissioning|commissioning|fault detection|fdd|maintenance|
work order|preventive|inspection|building|facility|facilities|insulation|envelope|window|lighting|plumbing|
water heater|legionella|backflow|filter|coil|heat exchanger|heat transfer|thermodynamic|load|tonnage|btu|
data cent(er|re)|ups|generator|fire|sprinkler|elevator|roof|moisture|mold|condensation|lockout|confined space"""
TERM_RE = re.compile(TERMS.replace("\n", ""), re.I)


def norm_text(t):
    t = unicodedata.normalize("NFC", t)
    t = t.replace("\r\n", "\n").replace(" ", " ")
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def relevance(t):
    sample = t[:20000]
    words = max(1, len(sample.split()))
    return len(TERM_RE.findall(sample)) / words * 100        # domain terms per 100 words


def shingles(t, k=5):
    w = re.findall(r"\w+", t.lower()[:60000])
    return {" ".join(w[i:i + k]) for i in range(0, max(1, len(w) - k + 1))}


def minhash(args):
    rid, text = args
    from datasketch import MinHash
    m = MinHash(num_perm=128, seed=1)
    for s in shingles(text):
        m.update(s.encode())
    return rid, m


def main():
    out_dir = os.path.join(ROOT, "clean")
    os.makedirs(out_dir, exist_ok=True)
    recs = {}
    order = []
    for g in PRIORITY:
        p = os.path.join(ROOT, "text", f"{g}.jsonl")
        if not os.path.exists(p):
            continue
        for line in open(p):
            r = json.loads(line)
            r["group"] = g
            r["text"] = norm_text(r.get("text", ""))
            r["n_chars"] = len(r["text"])
            recs[r["id"]] = r
            order.append(r["id"])
    dec = open(os.path.join(out_dir, "decisions.jsonl"), "w")

    def drop(rid, why, **kw):
        dec.write(json.dumps(dict(id=rid, drop=why, **kw)) + "\n")
        keep.discard(rid)

    keep = set(order)
    # 1) too short / irrelevant
    for rid in order:
        r = recs[rid]; g = r["group"]
        if r["n_chars"] < MIN_CHARS.get(g, 400):
            drop(rid, "short", n=r["n_chars"]); continue
        r["relevance"] = round(relevance(r["text"]), 3)
        # lenient: keyword density only removes clearly off-topic pages; a learned classifier comes later.
        # DIY Stack Exchange was collected by HVAC/plumbing/electrical tags, so it is kept whole.
        site = rid.split("/")[1] if g == "stackexchange" else ""
        thr = {"wiki": 0.8, "stackexchange": None if site == "diy" else 0.6}.get(g)
        if thr is not None and r["relevance"] < thr:
            drop(rid, "low_relevance", score=r["relevance"])
    # 2) exact duplicates (priority order = first wins)
    seen = {}
    for rid in order:
        if rid not in keep:
            continue
        h = hashlib.sha1(re.sub(r"\s+", " ", recs[rid]["text"]).lower().encode()).hexdigest()
        if h in seen:
            drop(rid, "exact_dup", of=seen[h])
        else:
            seen[h] = rid
    # 3) near duplicates with MinHash LSH (Jaccard >= 0.8 on 5-word shingles)
    from datasketch import MinHash, MinHashLSH
    ids = [rid for rid in order if rid in keep]
    with ProcessPoolExecutor(48) as ex:
        hv = dict(ex.map(minhash, [(rid, recs[rid]["text"]) for rid in ids], chunksize=64))
    lsh = MinHashLSH(threshold=0.8, num_perm=128)
    for rid in ids:                                  # priority order: earlier records are kept
        m = hv[rid]
        hit = lsh.query(m)
        if hit:
            drop(rid, "near_dup", of=hit[0])
        else:
            lsh.insert(rid, m)
    dec.close()
    # write
    stats = collections.defaultdict(lambda: collections.Counter())
    files = {}
    for rid in order:
        r = recs[rid]; g = r["group"]
        stats[g]["in"] += 1; stats[g]["in_chars"] += r["n_chars"]
        if rid in keep:
            if g not in files:
                files[g] = open(os.path.join(out_dir, f"{g}.jsonl"), "w")
            files[g].write(json.dumps(r, ensure_ascii=False) + "\n")
            stats[g]["out"] += 1; stats[g]["out_chars"] += r["n_chars"]
    for f in files.values():
        f.close()
    for line in open(os.path.join(out_dir, "decisions.jsonl")):
        d = json.loads(line)
        stats[recs[d["id"]]["group"]]["drop_" + d["drop"]] += 1
    summary = {g: dict(s) for g, s in stats.items()}
    json.dump(summary, open(os.path.join(out_dir, "stats.json"), "w"), indent=1)
    tot_in = sum(s["in_chars"] for s in stats.values()) / 4e6
    tot_out = sum(s["out_chars"] for s in stats.values()) / 4e6
    for g, s in summary.items():
        print(f"{g:14s} {s['in']:6d} -> {s.get('out', 0):6d} docs, {s['out_chars']/4e6:6.1f} M tok  "
              + " ".join(f"{k}={v}" for k, v in s.items() if k.startswith("drop_")))
    print(f"total {tot_in:.1f} -> {tot_out:.1f} M tokens")


if __name__ == "__main__":
    main()
