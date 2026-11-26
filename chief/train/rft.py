"""Rejection-sampling fine-tuning data (ReST-EM / expert iteration) with verifiable rewards.

    python -m chief.train.rft --url http://127.0.0.1:8100/v1 --model chief-4b-sft --task calc --n 6000 --k 4 \
        --out data/chief/train/rft/r1_calc.jsonl

The current policy samples k answers per training problem (thinking on); a programmatic verifier (the same scorer
as the benchmark) marks each correct or not. For each problem with at least one correct sample we keep one correct
sample (the shortest), preferring problems the policy does not always solve. Output rows
{id, task, messages, reasoning, answer, pass_rate} are added to the next SFT round by chief.train.prep --extra.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import time

from chief.eval.run import FMT, SYSTEM
from chief.eval.score import score_item
from chief.train.prep import D, l4_suffix


def problems(task, n, seed):
    rng = random.Random(seed)
    out = []
    if task == "calc":
        for r in map(json.loads, open(f"{D}/gen/calc_train.jsonl")):
            out.append(dict(part="calc", id=r["id"], prompt=r["question"] + FMT["calc"],
                            meta=dict(answer=float(r["answer"]), tol_rel=float(r["tol_rel"]))))
    else:
        for r in map(json.loads, open(f"{D}/gen/fdd_train.jsonl")):
            out.append(dict(part="fdd", id=r["id"], prompt=r["prompt"] + l4_suffix(r["task_type"]),
                            meta=dict(task_type=r["task_type"], answer_key=r["answer_key"])))
    rng.shuffle(out)
    return out[:n]


async def run(a):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=7200, max_retries=1)
    sem = asyncio.Semaphore(a.concurrency)
    ps = problems(a.task, a.n, a.seed)
    out = open(a.out, "w")
    st = dict(problems=0, kept=0, all_correct=0, none_correct=0); t0 = time.time()

    async def sample(x):
        async with sem:
            try:
                r = await client.chat.completions.create(
                    model=a.model, temperature=a.temperature, top_p=0.95, max_tokens=a.max_tokens,
                    messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": x["prompt"]}])
            except Exception:                         # noqa: BLE001
                return None
        m = r.choices[0].message
        ex = getattr(m, "model_extra", None) or {}
        if r.choices[0].finish_reason == "length":
            return dict(ok=False)
        text = m.content or ""
        return dict(ok=score_item(x, text) >= 0.999, answer=text,
                    reasoning=ex.get("reasoning_content") or ex.get("reasoning") or "", tokens=r.usage.completion_tokens)

    async def one(x):
        res = [s for s in await asyncio.gather(*(sample(x) for _ in range(a.k))) if s]
        ok = [s for s in res if s["ok"]]
        st["problems"] += 1
        pr = len(ok) / max(1, len(res))
        if not ok:
            st["none_correct"] += 1
        elif pr == 1.0 and random.random() > a.keep_easy:
            st["all_correct"] += 1
        else:
            best = min(ok, key=lambda s: s["tokens"])
            out.write(json.dumps(dict(id=x["id"], task=a.task, pass_rate=pr,
                                      messages=[{"role": "system", "content": SYSTEM},
                                                {"role": "user", "content": x["prompt"]}],
                                      reasoning=best["reasoning"], answer=best["answer"]), ensure_ascii=False) + "\n")
            out.flush(); st["kept"] += 1
        if st["problems"] % 200 == 0:
            print(st, f"{st['problems'] / (time.time() - t0) * 3600:.0f}/h", flush=True)

    await asyncio.gather(*(one(x) for x in ps))
    print("final", st, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True); ap.add_argument("--model", required=True)
    ap.add_argument("--task", choices=["calc", "fdd"], required=True); ap.add_argument("--n", type=int, default=5000)
    ap.add_argument("--k", type=int, default=4); ap.add_argument("--out", required=True)
    ap.add_argument("--temperature", type=float, default=0.8); ap.add_argument("--max-tokens", type=int, default=12000)
    ap.add_argument("--concurrency", type=int, default=256); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--keep-easy", type=float, default=0.3, help="share of always-solved problems still kept")
    asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    main()
