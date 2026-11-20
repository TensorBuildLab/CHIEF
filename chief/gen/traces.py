"""Rejection-sampled reasoning traces for verifiable tasks (L3 calculations, L4 FDD diagnosis).

    python -m chief.gen.traces --task calc --n 15000 --k 2      # -> data/chief/gen/traces_calc.jsonl
    python -m chief.gen.traces --task fdd  --n 6504  --k 2      # -> data/chief/gen/traces_fdd.jsonl

The teacher (DeepSeek-V4-Flash, thinking on) solves each training problem k times. A sample is kept only if its
final answer is verifiably correct (numeric tolerance from the generator, or the labelled FDD option). The kept
reasoning + answer becomes a thinking-mode SFT example, so the student learns reasoning that reached correct
results. Per-problem pass rates are also saved: they are the difficulty signal for RL curricula (problems the teacher
always solves are easy; never solves -> check the generator).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import time

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
CALC_SUFFIX = ("\n\nWork it out step by step, then finish with a final line exactly of the form "
               "'Answer: <number> <unit>'.")
FDD_SUFFIX = ("\n\nReason from the data, then finish with a final line exactly of the form 'Answer: <letter>'.")
NUM = re.compile(r"Answer:\s*\**\s*([-+]?\d[\d,]*\.?\d*(?:[eE][-+]?\d+)?)")
LET = re.compile(r"Answer:\s*\**\s*\(?([A-H])\b")


def load(task, n, seed):
    if task == "calc":
        rows = [json.loads(l) for l in open(f"{ROOT}/gen/calc_train.jsonl")]
    else:
        rows = [json.loads(l) for l in open(f"{ROOT}/gen/fdd_train.jsonl")]
        rows = [r for r in rows if r["task_type"] == "diagnose"]
    random.Random(seed).shuffle(rows)
    return rows[:n]


def check(task, r, text):
    if task == "calc":
        m = NUM.findall(text)
        if not m:
            return False
        try:
            v = float(m[-1].replace(",", ""))
        except ValueError:
            return False
        a = float(r["answer"])
        return abs(v - a) <= max(abs(a) * r["tol_rel"], 1e-6)
    m = LET.findall(text)
    return bool(m) and m[-1] == r["answer_key"]


async def run(a):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=7200, max_retries=0)
    rows = load(a.task, a.n, a.seed)
    out_p = a.out or f"{ROOT}/gen/traces_{a.task}.jsonl"
    done = set()
    if os.path.exists(out_p):
        done = {json.loads(l)["id"] for l in open(out_p)}
    rows = [r for r in rows if r["id"] not in done]
    print(f"{len(rows)} problems ({len(done)} done)", flush=True)
    sem = asyncio.Semaphore(a.concurrency)
    out = open(out_p, "a")
    st = dict(problems=0, solved=0, samples=0, correct=0); t0 = time.time()

    async def sample(prompt):
        async with sem:
          for _try in range(2):
            try:
                resp = await client.chat.completions.create(
                    model="deepseek-v4-flash", temperature=0.6, max_tokens=12000,
                    messages=[{"role": "user", "content": prompt}])
                msg = resp.choices[0].message
                extra = getattr(msg, "model_extra", None) or {}
                reasoning = getattr(msg, "reasoning_content", None) or extra.get("reasoning_content") \
                    or extra.get("reasoning") or ""
                return reasoning, msg.content or "", resp.usage.completion_tokens, resp.choices[0].finish_reason
            except Exception:                        # noqa: BLE001
                st["errors"] = st.get("errors", 0) + 1
          return None

    async def one(r):
        prompt = (r["question"] + CALC_SUFFIX) if a.task == "calc" else (r["prompt"] + FDD_SUFFIX)
        res = await asyncio.gather(*(sample(prompt) for _ in range(a.k)))
        samples = []; n_trunc = sum(1 for x in res if x and x[3] == "length")
        if all(x is None for x in res):           # server errors only: leave for a resumed run
            return
        for x in res:
            if not x:
                continue
            reasoning, content, ntok, fin = x
            if fin == "length":                     # ran out of tokens: not an answer, not counted
                st["truncated"] = st.get("truncated", 0) + 1
                continue
            samples.append(dict(reasoning=reasoning, answer=content, tokens=ntok,
                                correct=check(a.task, r, content)))
        ok = [s for s in samples if s["correct"]]
        st["problems"] += 1; st["samples"] += len(samples); st["correct"] += len(ok); st["solved"] += bool(ok)
        out.write(json.dumps(dict(id=r["id"], task=a.task, prompt=prompt, pass_rate=len(ok) / max(1, len(samples)),
                                  kept=min(ok, key=lambda s: s["tokens"]) if ok else None,
                                  n_samples=len(samples), n_truncated=n_trunc), ensure_ascii=False) + "\n")
        out.flush()
        if st["problems"] % 200 == 0:
            print(f"{st} {st['problems'] / (time.time() - t0) * 3600:.0f} problems/h", flush=True)

    await asyncio.gather(*(one(r) for r in rows))
    out.close()
    print("final", st, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["calc", "fdd"], required=True)
    ap.add_argument("--n", type=int, default=15000); ap.add_argument("--k", type=int, default=2)
    ap.add_argument("--concurrency", type=int, default=64); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None); ap.add_argument("--url", default="http://127.0.0.1:8011/v1")
    asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    main()
