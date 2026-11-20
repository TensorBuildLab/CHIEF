"""Build the CHIEF knowledge benchmark (part of L6) from held-out documents.

    python -m chief.bench.build overlap     # passage-level 13-gram overlap of held-out passages with training text
    python -m chief.bench.build convert     # teacher: MCQ (fact/why) and rubric (scenario/procedure/judgement)
    python -m chief.bench.build verify      # teacher answers each MCQ with the passage; keep if correct + unambiguous
    python -m chief.bench.build finalize    # select, balance, add canary -> data/chief/bench/knowledge_{mcq,open}.jsonl

Inputs: held-out docs (chief.bench.split), their L2 items and judge verdicts (judge_heldout.jsonl). Only items judged
"supported" with a self-contained question are used. Items whose source passage is >= 30 % covered by training text
(13-grams) are marked contaminated and excluded. Benchmark items are later reviewed by domain experts (sample).
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import glob
import json
import random
import re
from multiprocessing import Pool

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
B = f"{ROOT}/bench"
CANARY = "CHIEF-BENCH canary 7d1e3b52-2c9f-4a58-9f1d-6e0a8b3c4d21"
N = 13
MCQ_TYPES = {"fact", "why"}
OPEN_TYPES = {"scenario", "procedure", "judgement"}


def grams(text):
    w = re.findall(r"\w+", text.lower())
    return [hash(" ".join(w[i:i + N])) for i in range(max(0, len(w) - N + 1))]


# ------------------------------------------------------------------ overlap
G = None


def _hits(line):
    r = json.loads(line)
    if r["id"] in G["held"]:
        return set()
    return set(grams(r["text"])) & G["grams"]


def overlap(_):
    global G
    held = set(json.load(open(f"{B}/heldout_docs.json"))["docs"])
    pids = {json.loads(l)["pid"] for l in open(f"{B}/qa_heldout.jsonl")}
    pg = {}
    for l in open(f"{ROOT}/gen/passages.jsonl"):
        p = json.loads(l)
        if p["pid"] in pids:
            pg[p["pid"]] = set(grams(p["text"]))
    G = dict(held=held, grams=set().union(*pg.values()))
    found = set()
    files = [f for f in sorted(glob.glob(f"{ROOT}/clean/*.jsonl")) if not f.endswith("decisions.jsonl")]
    with Pool(24) as pool:
        for f in files:
            for h in pool.imap_unordered(_hits, open(f), chunksize=64):
                found |= h
    out = {pid: round(len(g & found) / max(1, len(g)), 4) for pid, g in pg.items()}
    json.dump(out, open(f"{B}/passage_overlap.json", "w"))
    v = sorted(out.values())
    print(f"{len(v)} passages; overlap median {v[len(v)//2]:.3f}, >=0.3: {sum(x >= 0.3 for x in v)}")


# ------------------------------------------------------------------ candidates
def candidates():
    passages = {}
    pids = {json.loads(l)["pid"] for l in open(f"{B}/qa_heldout.jsonl")}
    for l in open(f"{ROOT}/gen/passages.jsonl"):
        p = json.loads(l)
        if p["pid"] in pids:
            passages[p["pid"]] = p
    verdict = {json.loads(l)["pid"]: json.loads(l)["verdicts"] for l in open(f"{B}/judge_heldout.jsonl")}
    ov = json.load(open(f"{B}/passage_overlap.json"))
    out = []
    for l in open(f"{B}/qa_heldout.jsonl"):
        r = json.loads(l)
        vs = verdict.get(r["pid"])
        if not vs:
            continue
        for k, (it, v) in enumerate(zip(r["items"], vs)):
            if v["label"] != "supported" or not v.get("self_contained"):
                continue
            out.append(dict(qid=f"{r['pid']}::{k}", pid=r["pid"], doc=r["doc"], group=r["group"],
                            license=r["license"], tier=r["tier"], url=r["url"], overlap=ov.get(r["pid"], 0.0),
                            passage=passages[r["pid"]]["text"], **it))
    return out


# ------------------------------------------------------------------ teacher calls
MCQ = """You write exam questions for building operators. Source passage:
<source>
{passage}
</source>
QUESTION: {question}
CORRECT ANSWER (from the source): {answer}

Turn this into a 4-option multiple-choice question.
- "question": the question, self-contained (never mention the source, passage or text); you may tighten wording.
- "correct": the correct option, at most 35 words, faithful to the source.
- "distractors": 3 wrong options of similar length and style that a weak operator might choose (common
  misconceptions, wrong direction, wrong component, wrong number). Each must be clearly wrong according to the
  source or established engineering, not merely incomplete or debatable.
Return only JSON: {{"question": "...", "correct": "...", "distractors": ["...", "...", "..."]}}"""

RUBRIC = """You write exam questions for building operators. Source passage:
<source>
{passage}
</source>
QUESTION: {question}
REFERENCE ANSWER (from the source): {answer}

Write a grading rubric for open answers to this question.
- "question": the question, self-contained (never mention the source, passage or text); you may tighten wording.
- "key_points": 2-6 points a correct answer must contain, each one short sentence, each supported by the source.
- "errors": 0-3 specific wrong or unsafe statements that should be penalised if an answer makes them.
Return only JSON: {{"question": "...", "key_points": ["..."], "errors": ["..."]}}"""

CHECK = """Source passage:
<source>
{passage}
</source>
{question}
{options}
Using the source and sound engineering practice, which option is correct? If more than one option is defensible,
or none is, say so. Return only JSON: {{"answer": "A|B|C|D", "ambiguous": false, "reason": "<one sentence>"}}"""


async def call(client, sem, prompt, thinking, max_tokens):
    async with sem:
        for _ in range(2):
            try:
                kw = {} if thinking else dict(extra_body={"chat_template_kwargs": {"thinking": False}})
                r = await client.chat.completions.create(model="deepseek-v4-flash", temperature=0.0,
                                                         max_tokens=max_tokens,
                                                         messages=[{"role": "user", "content": prompt}], **kw)
                raw = r.choices[0].message.content or ""
                m = re.search(r"\{.*\}", raw, re.S)
                if m:
                    return json.loads(m.group(0))
            except Exception:                        # noqa: BLE001
                pass
    return None


async def convert(a):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=900)
    sem = asyncio.Semaphore(a.concurrency)
    cands = [c for c in candidates() if c["overlap"] < 0.3]
    print(len(cands), "candidates", collections.Counter(c["type"] for c in cands), flush=True)
    out = open(f"{B}/converted.jsonl", "w")

    async def one(c):
        if c["type"] in MCQ_TYPES:
            v = await call(client, sem, MCQ.format(passage=c["passage"], question=c["question"], answer=c["answer"]),
                           False, 1500)
            ok = v and isinstance(v.get("distractors"), list) and len(v["distractors"]) == 3 and v.get("correct")
            fmt = "mcq"
        else:
            v = await call(client, sem, RUBRIC.format(passage=c["passage"], question=c["question"],
                                                      answer=c["answer"]), False, 1500)
            ok = v and isinstance(v.get("key_points"), list) and 2 <= len(v["key_points"]) <= 6
            fmt = "open"
        if ok:
            out.write(json.dumps(dict(c, format=fmt, conv=v), ensure_ascii=False) + "\n"); out.flush()

    await asyncio.gather(*(one(c) for c in cands))
    out.close()


async def verify(a):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=900)
    sem = asyncio.Semaphore(a.concurrency)
    rows = [json.loads(l) for l in open(f"{B}/converted.jsonl")]
    rng = random.Random(7)
    out = open(f"{B}/verified.jsonl", "w")

    async def one(r):
        if r["format"] == "mcq":
            opts = [r["conv"]["correct"]] + r["conv"]["distractors"]
            order = list(range(4)); rng.shuffle(order)
            letters = "ABCD"
            key = letters[order.index(0)]
            options = "\n".join(f"{letters[i]}. {opts[j]}" for i, j in enumerate(order))
            v = await call(client, sem, CHECK.format(passage=r["passage"], question=r["conv"]["question"],
                                                     options=options), True, 6000)
            r["options"] = [opts[j] for j in order]; r["key"] = key
            r["check"] = v
            r["valid"] = bool(v) and v.get("answer") == key and not v.get("ambiguous")
        else:
            r["valid"] = True
        out.write(json.dumps(r, ensure_ascii=False) + "\n"); out.flush()

    await asyncio.gather(*(one(r) for r in rows))
    out.close()
    rows = [json.loads(l) for l in open(f"{B}/verified.jsonl")]
    print(collections.Counter((r["format"], r["valid"]) for r in rows))


def finalize(a):
    rows = [json.loads(l) for l in open(f"{B}/verified.jsonl") if json.loads(l)["valid"]]
    rng = random.Random(11); rng.shuffle(rows)
    per_doc = collections.Counter(); keep = []
    for r in rows:                                    # at most 12 items per source document
        if per_doc[r["doc"]] >= 12:
            continue
        per_doc[r["doc"]] += 1; keep.append(r)
    mcq = open(f"{B}/knowledge_mcq.jsonl", "w"); opn = open(f"{B}/knowledge_open.jsonl", "w")
    for k, r in enumerate(keep):
        base = dict(id=f"chief-bench/knowledge/{k:05d}", taxonomy=r["taxonomy"], type=r["type"], group=r["group"],
                    source=dict(doc=r["doc"], pid=r["pid"], url=r["url"], license=r["license"], tier=r["tier"]),
                    evidence=r["evidence"], passage_overlap=r["overlap"], canary=CANARY)
        if r["format"] == "mcq":
            mcq.write(json.dumps(dict(base, question=r["conv"]["question"], options=r["options"], answer=r["key"]),
                                 ensure_ascii=False) + "\n")
        else:
            opn.write(json.dumps(dict(base, question=r["conv"]["question"], reference=r["answer"],
                                      key_points=r["conv"]["key_points"], errors=r["conv"].get("errors", [])),
                                 ensure_ascii=False) + "\n")
    mcq.close(); opn.close()
    c = collections.Counter(r["format"] for r in keep)
    tax = collections.Counter(t for r in keep for t in r["taxonomy"])
    print(dict(c), "taxonomy", dict(sorted(tax.items(), key=lambda x: int(x[0][1:]))))


GENERAL = """You review exam questions for building operators and facility managers.

QUESTION: {question}
{extra}

Answer two things:
1. "general": can a knowledgeable building professional answer this from general domain knowledge (engineering,
   codes and standards in principle, standard practice, physics), WITHOUT having read one specific report or paper?
   Questions about the results, numbers or conclusions of one particular study, product, site or software version
   are NOT general. Software how-to for widely used building tools (e.g. EnergyPlus, Modelica Buildings, Brick,
   BACnet) counts as general.
2. "useful": 0-3, how useful the knowledge is for operating, maintaining or managing buildings (3 = core).
Return only JSON: {{"general": true, "useful": 3, "reason": "<short>"}}"""


async def generality(a):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=900)
    sem = asyncio.Semaphore(a.concurrency)
    res = {}

    async def one(r):
        extra = ("OPTIONS:\n" + "\n".join(r["options"])) if "options" in r else ("REFERENCE: " + r["reference"])
        v = await call(client, sem, GENERAL.format(question=r["question"], extra=extra), True, 4000)
        res[r["id"]] = v or {}

    rows = [json.loads(l) for f in ("knowledge_mcq", "knowledge_open") for l in open(f"{B}/{f}.jsonl")]
    await asyncio.gather(*(one(r) for r in rows))
    json.dump(res, open(f"{B}/generality.json", "w"))
    for f in ("knowledge_mcq", "knowledge_open"):
        rs = [json.loads(l) for l in open(f"{B}/{f}.jsonl")]
        keep = [r for r in rs if res.get(r["id"], {}).get("general") is True
                and int(res.get(r["id"], {}).get("useful", 0) or 0) >= 2]
        with open(f"{B}/{f}_general.jsonl", "w") as o:
            for r in keep:
                o.write(json.dumps(r, ensure_ascii=False) + "\n")
        g = collections.Counter(r["group"] for r in rs); gk = collections.Counter(r["group"] for r in keep)
        print(f, len(rs), "->", len(keep), {k: f"{gk[k]}/{g[k]}" for k in g})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["overlap", "convert", "verify", "finalize", "generality"])
    ap.add_argument("--concurrency", type=int, default=24)
    ap.add_argument("--url", default="http://127.0.0.1:8011/v1")
    a = ap.parse_args()
    if a.cmd == "overlap":
        overlap(a)
    elif a.cmd == "finalize":
        finalize(a)
    elif a.cmd == "generality":
        asyncio.run(generality(a))
    else:
        asyncio.run(convert(a) if a.cmd == "convert" else verify(a))


if __name__ == "__main__":
    main()
