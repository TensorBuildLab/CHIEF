"""Full faithfulness audit of L2: one teacher call per passage judges all of its items at once.

    python -m chief.gen.judge_all --qa data/chief/gen/qa.jsonl --out data/chief/gen/judge_all.jsonl

Same labels as chief/gen/judge.py (supported / minor_addition / unsupported / wrong + self_contained), but the
passage is sent once per passage instead of once per item (~3x fewer tokens). Agreement with the per-item judge
is measured on the pilot (--qa data/chief/gen/qa_pilot2.jsonl) and reported in the paper. Resumable by pid.
Output: one line per passage {pid, group, verdicts: [{i, label, self_contained, issue}]}.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import time

JUDGE = """You check training data for building operators. Compare each ANSWER with the SOURCE passage.

<source>
{passage}
</source>

{items}

For each item, label the answer:
- "supported": every factual claim is stated in or directly follows from the source.
- "minor_addition": essentially supported, but adds a small piece of general knowledge that is correct.
- "unsupported": contains a substantive claim (number, threshold, rule, step, cause) that is not in the source.
- "wrong": contradicts the source or is technically incorrect.
Also say whether the question is self-contained (understandable without the source).
Judge every item independently. Return only a JSON list with one object per item, in order:
[{{"i": 1, "label": "...", "self_contained": true, "issue": "<one sentence, empty if supported>"}}]"""

LABELS = {"supported", "minor_addition", "unsupported", "wrong"}


def fmt_items(items):
    return "\n\n".join(f"ITEM {k}\nQUESTION: {it['question']}\nANSWER: {it['answer']}"
                       for k, it in enumerate(items, 1))


def parse(raw, n):
    m = re.search(r"\[.*\]", raw, re.S)
    if not m:
        return None
    try:
        v = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(v, list) or len(v) != n:
        return None
    out = []
    for k, x in enumerate(v, 1):
        if not isinstance(x, dict) or x.get("label") not in LABELS:
            return None
        out.append(dict(i=k, label=x["label"], self_contained=bool(x.get("self_contained", True)),
                        issue=str(x.get("issue", ""))[:300]))
    return out


async def run(a):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=900)
    rows = [json.loads(l) for l in open(a.qa)]
    rows = [r for r in rows if r["items"]]
    done = set()
    if os.path.exists(a.out):
        done = {json.loads(l)["pid"] for l in open(a.out)}
    rows = [r for r in rows if r["pid"] not in done][: a.n]
    need = {r["pid"] for r in rows}
    ps = {}
    for l in open(a.passages):
        p = json.loads(l)
        if p["pid"] in need:
            ps[p["pid"]] = p["text"]
    print(f"{len(rows)} passages to judge ({len(done)} done)", flush=True)
    sem = asyncio.Semaphore(a.concurrency)
    out = open(a.out, "a")
    st = dict(passages=0, items=0, failed=0)
    t0 = time.time()

    async def one(r):
        prompt = JUDGE.format(passage=ps[r["pid"]], items=fmt_items(r["items"]))
        v = None
        async with sem:
            for attempt in range(2):
                try:
                    resp = await client.chat.completions.create(
                        model="deepseek-v4-flash", temperature=0.0, max_tokens=8000,
                        messages=[{"role": "user", "content": prompt}],
                        **({"extra_body": {"chat_template_kwargs": {"thinking": False}}} if a.no_think else {}))
                    v = parse(resp.choices[0].message.content or "", len(r["items"]))
                except Exception:                    # noqa: BLE001
                    v = None
                if v:
                    break
        if not v:
            st["failed"] += 1
            v = [dict(i=k, label="judge_failed", self_contained=None, issue="") for k in range(1, len(r["items"]) + 1)]
        out.write(json.dumps(dict(pid=r["pid"], group=r["group"], verdicts=v), ensure_ascii=False) + "\n")
        out.flush()
        st["passages"] += 1; st["items"] += len(v)
        if st["passages"] % 200 == 0:
            el = time.time() - t0
            print(f"{st} {st['passages']/el*3600:.0f} passages/h", flush=True)

    await asyncio.gather(*(one(r) for r in rows))
    out.close()
    print("final", st, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default="data/chief/gen/qa.jsonl")
    ap.add_argument("--passages", default="data/chief/gen/passages.jsonl")
    ap.add_argument("--out", default="data/chief/gen/judge_all.jsonl")
    ap.add_argument("--n", type=int, default=10 ** 9)
    ap.add_argument("--concurrency", type=int, default=48)
    ap.add_argument("--url", default="http://127.0.0.1:8011/v1")
    ap.add_argument("--no-think", action="store_true", help="judge without reasoning (cheaper; agreement measured)")
    asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    main()
