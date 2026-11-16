"""L2: grounded instruction data generated from corpus passages by a local open-weight teacher.

    python -m chief.gen.qa passages --out data/chief/gen/passages.jsonl     # chunk cleaned docs
    python -m chief.gen.qa generate --passages data/chief/gen/passages.jsonl --out data/chief/gen/qa.jsonl \
        --n 2000 --concurrency 64

Teacher: DeepSeek-V4-Flash (MIT licence; outputs may be used for training), served by vLLM on 127.0.0.1:8011
(chief/serve/teacher.sh). Each passage yields 3-6 items of mixed types. Every item must carry an `evidence`
quote copied from the passage; items whose quote is not found in the passage (fuzzy match) are rejected, so the
data stays grounded in licensed sources. Items inherit the passage's licence and tier (share-alike sources give
share-alike items).
"""
from __future__ import annotations

import argparse
import asyncio
import difflib
import json
import os
import random
import re
import time

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
GROUPS = ["federal", "oer", "onet", "swdocs", "papers", "wiki", "stackexchange"]
TYPES = {
    "fact": "a factual question an operator might ask, with a precise answer",
    "why": "a 'why' or 'how does it work' question whose answer explains the mechanism or physics",
    "scenario": "a realistic operating situation (symptom, alarm, complaint or reading) and what a competent "
                "operator should check or do, in order",
    "procedure": "a request for a procedure, checklist or step-by-step method, answered as numbered steps",
    "judgement": "a decision question (trade-off, priority, risk, when to escalate to a specialist) with a "
                 "reasoned recommendation",
}
TAXONOMY = ("T1 building systems; T2 controls & BAS; T3 daily operations & rounds; T4 maintenance management; "
            "T5 troubleshooting & FDD; T6 IEQ & comfort; T7 energy management, utility analysis & M&V; "
            "T8 safety & compliance; T9 emergency & resilience; T10 commissioning & retro-commissioning; "
            "T11 planning, budgeting & capital renewal; T12 people, communication & tenant relations; "
            "T13 sustainability & decarbonisation; T14 data & digital tools")

SYSTEM = ("You are an experienced chief engineer and facility manager who trains building operators. You write "
          "training material that is technically exact, practical and grounded only in the source passage you are given.")

PROMPT = """Source passage (from "{title}", {publisher}):
<passage>
{text}
</passage>

Write up to {k} training items for building operators and facility managers, based ONLY on facts in this passage.
Choose the item types that genuinely fit this passage (use each type at most twice). Type definitions:
{type_defs}
Do not invent an operational setting the passage does not support: if the passage is pure physics or theory,
write fact/why items about it rather than a fake procedure or scenario.

Rules:
- Each question must stand alone: never say "the passage", "the text", "the author" or "this study". Give the
  context the reader needs (equipment, conditions, numbers).
- The answer must be correct according to the passage, complete, and useful in practice (2-8 sentences, or
  numbered steps for procedures). Every claim in the answer must be supported by the passage: no extra advice,
  numbers, thresholds or safety rules from general knowledge. Keep units.
- "evidence": copy one short span (10-40 words) from the passage, character for character (same words, same
  punctuation), that supports the answer.
- "taxonomy": 1-2 codes from: {taxonomy}
- If the passage has too little operational content for an item type, skip that item.
- "relevance": how useful the item is for operating, maintaining or managing buildings and their plants
  (incl. data centers): 3 = core operator knowledge, 2 = useful background (physics, equipment theory, energy
  economics), 1 = marginal, 0 = unrelated (e.g. nuclear reactors, radiation detection, aircraft, medicine).
- If the passage is not useful for building operations at all, return [].

Return only a JSON list: [{{"type": "...", "question": "...", "answer": "...", "evidence": "...", "taxonomy": ["T.."], "relevance": 0}}]"""


# ------------------------------------------------------------------ passages
def chunk(text, target=6000, hard=9000):
    """Split on headings / blank lines into ~target-char passages."""
    paras = re.split(r"\n(?=#{1,4} )|\n\n", text)
    out, cur = [], ""
    for p in paras:
        if len(cur) + len(p) > target and len(cur) > 1500:
            out.append(cur.strip()); cur = ""
        cur += p + "\n\n"
        while len(cur) > hard:
            out.append(cur[:target].strip()); cur = cur[target:]
    if len(cur.strip()) > 800 or not out:
        out.append(cur.strip())
    return out


def make_passages(args):
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    n = 0
    with open(args.out, "w") as f:
        for g in GROUPS:
            p = os.path.join(ROOT, "clean", f"{g}.jsonl")
            if not os.path.exists(p):
                continue
            for line in open(p):
                r = json.loads(line)
                for i, t in enumerate(chunk(r["text"])):
                    if len(t) < 800:
                        continue
                    f.write(json.dumps(dict(pid=f"{r['id']}#{i}", doc=r["id"], group=g, title=r.get("title", ""),
                                            publisher=r.get("publisher", r.get("venue", "")) or g,
                                            license=r.get("license", ""), tier=r.get("tier", ""),
                                            url=r.get("url", ""), text=t), ensure_ascii=False) + "\n")
                    n += 1
    print(f"{n} passages -> {args.out}")


# ------------------------------------------------------------------ generation
def found(evidence, passage, thr=0.85):
    """Fuzzy containment of the evidence span in the passage."""
    e = re.sub(r"\s+", " ", evidence).strip().lower()
    p = re.sub(r"\s+", " ", passage).lower()
    if len(e) < 20:
        return False
    if e in p:
        return True
    sm = difflib.SequenceMatcher(None, p, e, autojunk=False)
    m = sm.find_longest_match(0, len(p), 0, len(e))
    if m.size >= 0.6 * len(e):                    # anchor, then compare the aligned window
        a = max(0, m.a - m.b)
        win = p[a:a + len(e) + 20]
        return difflib.SequenceMatcher(None, win, e, autojunk=False).ratio() >= thr
    return False


BAD = re.compile(r"\b(the|this) (passage|text|document|study|paper|author|article)\b", re.I)


def parse_items(raw, passage):
    raw = raw.strip()
    m = re.search(r"\[.*\]", raw, re.S)
    if not m:
        return [], "no_json"
    try:
        items = json.loads(m.group(0))
    except json.JSONDecodeError:
        return [], "bad_json"
    good, why = [], []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict) or not all(k in it for k in ("type", "question", "answer", "evidence")):
            why.append("fields"); continue
        if it["type"] not in TYPES:
            why.append("type"); continue
        if BAD.search(it["question"]) or BAD.search(it["answer"]):
            why.append("refers_to_passage"); continue
        if len(it["answer"]) < 60 or len(it["question"]) < 20:
            why.append("too_short"); continue
        if not found(it["evidence"], passage):
            why.append("evidence_not_found"); continue
        try:
            rel = int(it.get("relevance", 0))
        except (TypeError, ValueError):
            rel = 0
        if rel < 2:
            why.append("low_relevance"); continue
        tax = [t for t in it.get("taxonomy", []) if isinstance(t, str) and re.fullmatch(r"T(1[0-4]|[1-9])", t)]
        good.append(dict(type=it["type"], question=it["question"].strip(), answer=it["answer"].strip(),
                         evidence=it["evidence"].strip(), taxonomy=tax[:2], relevance=rel))
    return good, ",".join(why)


async def generate(args):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=args.url, api_key="local")
    ps = [json.loads(l) for l in open(args.passages)]
    rng = random.Random(args.seed)
    # per-group quotas (None = all passages); curated groups first so a partial run still covers them
    quota = dict(federal=None, oer=None, onet=None, swdocs=None, papers=40000, wiki=10000, stackexchange=20000)
    rng.shuffle(ps)
    by = {}
    for p in ps:
        by.setdefault(p["group"], []).append(p)
    pool = []
    for g in GROUPS:
        lst = by.get(g, [])
        pool += lst if quota.get(g) is None else lst[:quota[g]]
    head = [p for p in pool if p["group"] in ("federal", "oer", "onet", "swdocs")]
    tail = [p for p in pool if p["group"] not in ("federal", "oer", "onet", "swdocs")]
    rng.shuffle(tail)
    pool = head + tail
    done = set()
    if os.path.exists(args.out):
        for l in open(args.out):
            done.add(json.loads(l)["pid"])
    todo = [p for p in pool if p["pid"] not in done][: args.n]
    print(f"{len(todo)} passages to generate ({len(done)} already done)", flush=True)
    sem = asyncio.Semaphore(args.concurrency)
    stats = dict(passages=0, items=0, rejected=0, errors=0)
    out = open(args.out, "a")
    t0 = time.time()

    async def one(p):
        k = 5 if len(p["text"]) > 3000 else 3
        types = list(TYPES)
        prompt = PROMPT.format(title=p["title"][:200], publisher=p["publisher"][:100], text=p["text"], k=k,
                               type_defs="\n".join(f"- {t}: {TYPES[t]}" for t in types), taxonomy=TAXONOMY)
        async with sem:
            try:
                r = await client.chat.completions.create(
                    model="deepseek-v4-flash", temperature=0.7, max_tokens=3000,
                    messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                    extra_body={"chat_template_kwargs": {"thinking": False}})
                raw = r.choices[0].message.content or ""
            except Exception as e:                       # noqa: BLE001
                stats["errors"] += 1
                return
        items, why = parse_items(raw, p["text"])
        stats["passages"] += 1; stats["items"] += len(items); stats["rejected"] += max(0, k - len(items))
        out.write(json.dumps(dict(pid=p["pid"], doc=p["doc"], group=p["group"], license=p["license"], tier=p["tier"],
                                  url=p["url"], requested=types, rejected=why, items=items,
                                  teacher="deepseek-v4-flash"), ensure_ascii=False) + "\n")
        out.flush()
        if stats["passages"] % 100 == 0:
            el = time.time() - t0
            print(f"{stats} {stats['passages']/el*3600:.0f} passages/h", flush=True)

    await asyncio.gather(*(one(p) for p in todo))
    out.close()
    print("final", stats, flush=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("passages"); a.add_argument("--out", default=f"{ROOT}/gen/passages.jsonl")
    b = sub.add_parser("generate")
    b.add_argument("--passages", default=f"{ROOT}/gen/passages.jsonl"); b.add_argument("--out", default=f"{ROOT}/gen/qa.jsonl")
    b.add_argument("--n", type=int, default=10 ** 9); b.add_argument("--concurrency", type=int, default=64)
    b.add_argument("--url", default="http://127.0.0.1:8011/v1"); b.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    if args.cmd == "passages":
        make_passages(args)
    else:
        asyncio.run(generate(args))


if __name__ == "__main__":
    main()
