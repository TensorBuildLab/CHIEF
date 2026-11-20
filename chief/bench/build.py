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


REBAL = """You edit multiple-choice exam questions so that the options give no surface clues.

QUESTION: {question}
CORRECT: {correct}
WRONG 1: {w1}
WRONG 2: {w2}
WRONG 3: {w3}

Rewrite the four options so that:
- all four have nearly the same length (within 4 words of each other) and the same grammatical form and level of
  detail; the correct option must NOT be the most detailed or most hedged one;
- no option uses absolute words (only, always, never, all, entirely, solely, completely) unless the correct one does too;
- the correct option keeps exactly its technical meaning; each wrong option stays clearly wrong for a competent
  operator (a specific wrong mechanism, component, direction or number), but sounds just as plausible.
Return only JSON: {{"correct": "...", "wrong": ["...", "...", "..."]}}"""

TELL = re.compile(r"\b(only|always|never|all|entirely|solely|completely)\b", re.I)


def tells(opts, k):
    """True if the option set still gives a surface clue to the key k (index)."""
    n = [len(o.split()) for o in opts]
    longest_unique = n[k] == max(n) and sorted(n)[-2] < n[k] - 2
    spread = max(n) / max(1, min(n)) > 1.35
    abs_wrong = any(TELL.search(o) for i, o in enumerate(opts) if i != k) and not TELL.search(opts[k])
    return longest_unique or spread or abs_wrong


async def rebalance(a):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=900)
    sem = asyncio.Semaphore(a.concurrency)
    rows = [json.loads(l) for l in open(f"{B}/knowledge_mcq_general.jsonl")]
    passages = {}
    need = {r["source"]["pid"] for r in rows}
    for l in open(f"{ROOT}/gen/passages.jsonl"):
        p = json.loads(l)
        if p["pid"] in need:
            passages[p["pid"]] = p["text"]
    rng = random.Random(23)
    L = "ABCD"
    out = open(f"{B}/knowledge_mcq_rebal.jsonl", "w")
    st = collections.Counter()

    async def one(r):
        k = L.index(r["answer"]); wrong = [o for i, o in enumerate(r["options"]) if i != k]
        prompt = REBAL.format(question=r["question"], correct=r["options"][k], w1=wrong[0], w2=wrong[1], w3=wrong[2])
        msgs = [{"role": "user", "content": prompt}]
        new = None
        for attempt in range(4):
            async with sem:
                try:
                    resp = await client.chat.completions.create(
                        model="deepseek-v4-flash", temperature=0.3, max_tokens=1500, messages=msgs,
                        extra_body={"chat_template_kwargs": {"thinking": False}})
                    raw = resp.choices[0].message.content or ""
                    m = re.search(r"\{.*\}", raw, re.S); v = json.loads(m.group(0)) if m else None
                except Exception:                    # noqa: BLE001
                    v = None
            if not v or not v.get("correct") or not isinstance(v.get("wrong"), list) or len(v["wrong"]) != 3:
                continue
            opts = [v["correct"]] + v["wrong"]
            n = [len(o.split()) for o in opts]; c = [len(o) for o in opts]
            ok_len = max(c) - min(c) <= 0.2 * max(c) and c[0] < max(c[1:]) + 8 and max(n) - min(n) <= 4
            ok_abs = not (any(TELL.search(o) for o in opts[1:]) and not TELL.search(opts[0]))
            if ok_len and ok_abs:
                new = opts; break
            st[f"retry{attempt}"] += 1
            target = n[0]
            msgs += [{"role": "assistant", "content": raw},
                     {"role": "user", "content": (f"Not yet balanced. Word counts: correct {n[0]}, wrong {n[1:]}; "
                                                  f"characters: correct {c[0]}, wrong {c[1:]}. Make every option "
                                                  f"{max(8, target - 2)}-{target + 2} words, the correct one no longer "
                                                  "than the longest wrong one"
                                                  + ("" if ok_abs else ", and remove absolute words from wrong options")
                                                  + ". Return the JSON again.")}]
        if not new:
            st["still_tells"] += 1; return
        order = list(range(4)); rng.shuffle(order)
        shuffled = [new[j] for j in order]; key = order.index(0)
        chk = await call(client, sem, CHECK.format(passage=passages[r["source"]["pid"]], question=r["question"],
                                                   options="\n".join(f"{L[i]}. {o}" for i, o in enumerate(shuffled))),
                         True, 6000)
        if not chk or chk.get("answer") != L[key] or chk.get("ambiguous"):
            st["verify_failed"] += 1; return
        st["kept"] += 1
        out.write(json.dumps(dict(r, options=shuffled, answer=L[key], options_v1=r["options"], answer_v1=r["answer"]),
                             ensure_ascii=False) + "\n"); out.flush()

    await asyncio.gather(*(one(r) for r in rows))
    out.close()
    print(dict(st))


DISTRACT = """You write wrong options (distractors) for a multiple-choice exam for building operators.
Source passage:
<source>
{passage}
</source>
QUESTION: {question}
CORRECT ANSWER ({n} words): {correct}

Write 8 wrong options. Each must be clearly wrong according to the source and sound engineering practice (a
specific wrong mechanism, component, direction, value or step), yet plausible to a novice, in the same grammatical
form and register as the correct answer. Vary the length: about half shorter than the correct answer
({lo}-{n} words) and half longer ({n}-{hi} words), with the same level of technical detail. No absolute words
(only, always, never, all, entirely, solely, completely) unless the correct answer uses one. Do not paraphrase the
correct answer. Return only JSON: {{"wrong": ["...", "...", "...", "...", "...", "...", "...", "..."]}}"""


def pick(correct, cands, rank, rng):
    """Choose 3 distractors so that exactly `rank` of them are shorter (chars) than the correct option.
    Prefer candidates close in length; reject anything > 1.6x or < 0.6x the correct length."""
    c = len(correct)
    ok = [w for w in dict.fromkeys(cands) if 0.6 * c <= len(w) <= 1.6 * c and w.strip().lower() != correct.strip().lower()]
    if TELL.search(correct) is None:
        ok = [w for w in ok if not TELL.search(w)]
    shorter = sorted([w for w in ok if len(w) < c], key=lambda w: c - len(w))
    longer = sorted([w for w in ok if len(w) > c], key=lambda w: len(w) - c)
    if len(shorter) < rank or len(longer) < 3 - rank:
        return None
    return shorter[:rank] + longer[:3 - rank]


async def distract(a):
    """Length-balanced MCQ: overgenerate distractors, select in code so the key's length rank is uniform, re-verify."""
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=1800)
    sem = asyncio.Semaphore(a.concurrency)
    rows = [json.loads(l) for l in open(f"{B}/knowledge_mcq_general.jsonl")]
    need = {r["source"]["pid"] for r in rows}
    passages = {}
    for l in open(f"{ROOT}/gen/passages.jsonl"):
        p = json.loads(l)
        if p["pid"] in need:
            passages[p["pid"]] = p["text"]
    rng = random.Random(29)
    L = "ABCD"
    fill = collections.Counter()               # how many kept items per key length rank
    out = open(f"{B}/knowledge_mcq_bal.jsonl", "w")
    st = collections.Counter()

    async def one(idx, r):
        k = L.index(r["answer"]); correct = r["options"][k]
        orig = [o for i, o in enumerate(r["options"]) if i != k]
        n = len(correct.split())
        v = await call(client, sem, DISTRACT.format(passage=passages[r["source"]["pid"]], question=r["question"],
                                                    correct=correct, n=n, lo=max(3, round(0.65 * n)),
                                                    hi=round(1.45 * n) + 1), False, 2500)
        cands = [w.strip() for w in (v or {}).get("wrong", []) if isinstance(w, str) and w.strip()] + orig
        ranks = sorted(range(4), key=lambda q: (fill[q], (q - idx) % 4))   # least-filled rank first
        chosen = None
        for q in ranks:
            chosen = pick(correct, cands, q, rng)
            if chosen:
                break
        if not chosen:
            st["no_fit"] += 1; return
        opts = [correct] + chosen
        order = list(range(4)); rng.shuffle(order)
        shuffled = [opts[j] for j in order]; key = order.index(0)
        chk = await call(client, sem, CHECK.format(passage=passages[r["source"]["pid"]], question=r["question"],
                                                   options="\n".join(f"{L[i]}. {o}" for i, o in enumerate(shuffled))),
                         True, 6000)
        if not chk or chk.get("answer") != L[key] or chk.get("ambiguous"):
            st["verify_failed"] += 1; return
        fill[q] += 1; st["kept"] += 1
        out.write(json.dumps(dict(r, options=shuffled, answer=L[key], key_len_rank=q, options_v1=r["options"],
                                  answer_v1=r["answer"]), ensure_ascii=False) + "\n"); out.flush()

    await asyncio.gather(*(one(i, r) for i, r in enumerate(rows)))
    out.close()
    print(dict(st), dict(fill))


LONGER = """You write wrong options (distractors) for a multiple-choice exam for building operators.
Source passage:
<source>
{passage}
</source>
QUESTION: {question}
CORRECT ANSWER ({n} words, {c} characters): {correct}

Write 6 wrong options that are each a little LONGER than the correct answer: {lo}-{hi} words, i.e. 10-40 % more
characters. Each must be clearly wrong according to the source and sound engineering practice (a specific wrong
mechanism, component, direction, value or step), yet plausible to a novice, same grammatical form and level of
detail. Add length through specific (wrong) technical content, not filler or hedging. No absolute words (only,
always, never, all, entirely, solely, completely). Do not paraphrase the correct answer.
Return only JSON: {{"wrong": ["...", "...", "...", "...", "...", "..."]}}"""


async def distract2(a):
    """Second pass for items whose key is still the longest: get longer distractors, assign the missing ranks."""
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=1800)
    sem = asyncio.Semaphore(a.concurrency)
    rows = [json.loads(l) for l in open(f"{B}/knowledge_mcq_bal.jsonl")]
    rng = random.Random(31)
    L = "ABCD"
    by = collections.defaultdict(list)
    for r in rows:
        by[r["key_len_rank"]].append(r)
    rng.shuffle(by[3])
    target = len(rows) // 4
    keep3, redo = by[3][:target], by[3][target:]
    deficit = [q for q in (0, 1, 2) for _ in range(max(0, target - len(by[q])))]
    rng.shuffle(deficit)
    need = {r["source"]["pid"] for r in redo}
    passages = {}
    for l in open(f"{ROOT}/gen/passages.jsonl"):
        p = json.loads(l)
        if p["pid"] in need:
            passages[p["pid"]] = p["text"]
    st = collections.Counter(); fixed = []

    async def one(r, q):
        k = L.index(r["answer"]); correct = r["options"][k]
        cur = [o for i, o in enumerate(r["options"]) if i != k]          # current (all shorter) distractors
        n, c = len(correct.split()), len(correct)
        v = await call(client, sem, LONGER.format(passage=passages[r["source"]["pid"]], question=r["question"],
                                                  correct=correct, n=n, c=c, lo=n + 1, hi=round(1.4 * n) + 2),
                       False, 2500)
        cands = [w.strip() for w in (v or {}).get("wrong", []) if isinstance(w, str) and w.strip()]
        longer = sorted([w for w in cands if c < len(w) <= 1.6 * c and not TELL.search(w)], key=len)
        if len(longer) < 3 - q:
            st["no_fit"] += 1; return
        opts = [correct] + rng.sample(cur, q) + longer[:3 - q]
        order = list(range(4)); rng.shuffle(order)
        shuffled = [opts[j] for j in order]; key = order.index(0)
        chk = await call(client, sem, CHECK.format(passage=passages[r["source"]["pid"]], question=r["question"],
                                                   options="\n".join(f"{L[i]}. {o}" for i, o in enumerate(shuffled))),
                         True, 6000)
        if not chk or chk.get("answer") != L[key] or chk.get("ambiguous"):
            st["verify_failed"] += 1; return
        st["kept"] += 1
        fixed.append(dict(r, options=shuffled, answer=L[key], key_len_rank=q))

    await asyncio.gather(*(one(r, q) for r, q in zip(redo, deficit)))
    final = by[0] + by[1] + by[2] + keep3 + fixed
    final.sort(key=lambda r: r["id"])
    with open(f"{B}/knowledge_mcq_bal2.jsonl", "w") as f:
        for r in final:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(dict(st), collections.Counter(r["key_len_rank"] for r in final), len(final))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["overlap", "convert", "verify", "finalize", "generality", "rebalance", "distract", "distract2"])
    ap.add_argument("--concurrency", type=int, default=24)
    ap.add_argument("--url", default="http://127.0.0.1:8011/v1")
    a = ap.parse_args()
    if a.cmd == "overlap":
        overlap(a)
    elif a.cmd == "finalize":
        finalize(a)
    elif a.cmd == "distract2":
        asyncio.run(distract2(a))
    elif a.cmd == "distract":
        asyncio.run(distract(a))
    elif a.cmd == "rebalance":
        asyncio.run(rebalance(a))
    elif a.cmd == "generality":
        asyncio.run(generality(a))
    else:
        asyncio.run(convert(a) if a.cmd == "convert" else verify(a))


if __name__ == "__main__":
    main()
