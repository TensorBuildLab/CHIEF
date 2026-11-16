"""Faithfulness audit for L2 items: is every claim in the answer supported by the source passage?

    python -m chief.gen.judge --qa data/chief/gen/qa.jsonl --passages data/chief/gen/passages.jsonl \
        --out data/chief/gen/judge.jsonl --n 1000

The teacher judges in reasoning mode (thinking on), at low concurrency so generation keeps priority.
Labels: supported / minor_addition (small general-knowledge extra, not wrong) / unsupported (claim not in the
passage) / wrong (contradicts the passage). Used (1) to report the error rate of the generated data in the paper
and (2) as a filter: train only on `supported` and `minor_addition`.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import re

JUDGE = """You check training data for building operators. Compare the ANSWER with the SOURCE passage.

<source>
{passage}
</source>

QUESTION: {question}
ANSWER: {answer}

Label the answer:
- "supported": every factual claim is stated in or directly follows from the source.
- "minor_addition": essentially supported, but adds a small piece of general knowledge that is correct.
- "unsupported": contains a substantive claim (number, threshold, rule, step, cause) that is not in the source.
- "wrong": contradicts the source or is technically incorrect.
Also say whether the question is self-contained (understandable without the source).
Return only JSON: {{"label": "...", "self_contained": true, "issue": "<one sentence, empty if supported>"}}"""


async def run(a):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local")
    ps = {}
    need = set()
    rows = [json.loads(l) for l in open(a.qa)]
    items = [(r["pid"], r["group"], i) for r in rows for i in r["items"]]
    random.Random(a.seed).shuffle(items)
    items = items[: a.n]
    need = {pid for pid, _, _ in items}
    for l in open(a.passages):
        p = json.loads(l)
        if p["pid"] in need:
            ps[p["pid"]] = p["text"]
    sem = asyncio.Semaphore(a.concurrency)
    out = open(a.out, "w")

    async def one(pid, group, it):
        async with sem:
            try:
                r = await client.chat.completions.create(
                    model="deepseek-v4-flash", temperature=0.0, max_tokens=4000,
                    messages=[{"role": "user", "content": JUDGE.format(passage=ps[pid], question=it["question"],
                                                                         answer=it["answer"])}])
                raw = r.choices[0].message.content or ""
                m = re.search(r"\{.*\}", raw, re.S)
                v = json.loads(m.group(0)) if m else {"label": "parse_error"}
            except Exception as e:                       # noqa: BLE001
                v = {"label": "error", "issue": str(e)[:200]}
        out.write(json.dumps(dict(pid=pid, group=group, type=it["type"], question=it["question"],
                                  answer=it["answer"], **v), ensure_ascii=False) + "\n")
        out.flush()

    await asyncio.gather(*(one(*x) for x in items))
    out.close()
    import collections
    res = [json.loads(l) for l in open(a.out)]
    print(collections.Counter(r["label"] for r in res))
    for t in sorted({r["type"] for r in res}):
        c = collections.Counter(r["label"] for r in res if r["type"] == t)
        print(t, dict(c))
    print("self_contained", collections.Counter(r.get("self_contained") for r in res))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default="data/chief/gen/qa.jsonl"); ap.add_argument("--passages", default="data/chief/gen/passages.jsonl")
    ap.add_argument("--out", default="data/chief/gen/judge.jsonl"); ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--concurrency", type=int, default=16); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--url", default="http://127.0.0.1:8011/v1")
    asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    main()
