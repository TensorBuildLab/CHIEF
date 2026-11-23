"""CHIEF benchmark runner (single-turn parts): knowledge MCQ, knowledge open, calculations, FDD.

    # local / open-weight model behind an OpenAI-compatible server (vLLM)
    python -m chief.eval.run --name qwen3.5-4b --backend openai --url http://127.0.0.1:8100/v1 --model qwen3.5-4b
    # Claude (Message Batches API, 50 % price); key read from ~/.config/chief/keys.env
    python -m chief.eval.run --name claude-opus-5-5 --backend anthropic --model claude-opus-5-5 --effort high
    python -m chief.eval.score --name qwen3.5-4b          # scores every finished part

Every model gets the same system prompt, the same items and the same answer-format instruction. Reasoning is
left on where the model has it (budget --max-tokens); an answer cut off by the budget counts as wrong.
Raw responses go to results/eval/<name>/<part>.jsonl (resumable: finished ids are skipped).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import time

ROOT = "/srv/data1/liangzhang/open-model-exploration"
D = f"{ROOT}/data/chief"
OUT = f"{ROOT}/results/eval"
SYSTEM = ("You are CHIEF, an experienced chief engineer and facility manager. You help building operators run, "
          "maintain and troubleshoot buildings safely and efficiently. Be precise, practical and honest about "
          "uncertainty; recommend a technician or specialist when a task needs hands-on work.")
L = "ABCDEFGHIJKLMNOP"

FMT = {
    "mcq": "\n\nThink it through, then finish with a final line exactly of the form 'Answer: <letter>'.",
    "calc": "\n\nWork it out step by step, then finish with a final line exactly of the form 'Answer: <number> <unit>'.",
    "fdd_letter": "\n\nReason from the data, then finish with a final line exactly of the form 'Answer: <letter>'.",
    "fdd_compare": ("\n\nReason from the data, then finish with a final line exactly of the form "
                    "'Answer: <faulted unit letter>, <fault option letter>'."),
    "fdd_evidence": ("\n\nReason from the data, then finish with a final line exactly of the form "
                     "'Answer: <point>, <point>, ...' listing the point names (as written in the data), strongest "
                     "deviation first, at most 5."),
    "open": "\n\nAnswer as you would brief a building operator: correct, specific and complete, in at most 250 words.",
}


def items():
    """All single-turn benchmark items as dicts {part, id, prompt, meta}."""
    out = []
    for r in map(json.loads, open(f"{D}/bench/knowledge_mcq_final.jsonl")):
        opts = "\n".join(f"{L[i]}. {o}" for i, o in enumerate(r["options"]))
        out.append(dict(part="mcq", id=r["id"], prompt=f"{r['question']}\n\n{opts}" + FMT["mcq"],
                        meta=dict(answer=r["answer"], taxonomy=r["taxonomy"], type=r["type"], group=r["group"])))
    for r in map(json.loads, open(f"{D}/bench/knowledge_open_final.jsonl")):
        out.append(dict(part="open", id=r["id"], prompt=r["question"] + FMT["open"],
                        meta=dict(question=r["question"], reference=r["reference"], key_points=r["key_points"],
                                  errors=r["errors"], taxonomy=r["taxonomy"], type=r["type"])))
    calc = [json.loads(l) for l in open(f"{D}/bench/calc_test.jsonl")]
    iid = [r for r in calc if r["split"] == "test_iid"]
    random.Random(7).shuffle(iid)
    for r in sorted(iid[:600], key=lambda r: r["id"]) + [r for r in calc if r["split"] == "test_ood_family"]:
        out.append(dict(part="calc", id=r["id"], prompt=r["question"] + FMT["calc"],
                        meta=dict(answer=float(r["answer"]), tol_rel=float(r["tol_rel"]), split=r["split"],
                                  family=r["family"], unit=r["unit"])))
    for r in map(json.loads, open(f"{D}/gen/fdd_test.jsonl")):
        tt = r["task_type"]
        fmt = FMT["fdd_compare"] if tt == "compare" else FMT["fdd_evidence"] if tt == "evidence" else FMT["fdd_letter"]
        out.append(dict(part="fdd", id=r["id"], prompt=r["prompt"] + fmt,
                        meta=dict(task_type=tt, answer_key=r["answer_key"], system_family=r["system_family"],
                                  data_origin=r["data_origin"], dataset=r["dataset"],
                                  seen=r.get("condition_seen_in_train"), n_options=len(r.get("options") or []) or None)))
    return out


def done_ids(path):
    if not os.path.exists(path):
        return set()
    return {json.loads(l)["id"] for l in open(path)}


# ------------------------------------------------------------------ OpenAI-compatible (vLLM)
async def run_openai(a, todo, out_dir):
    from openai import AsyncOpenAI
    client = AsyncOpenAI(base_url=a.url, api_key="local", timeout=7200, max_retries=1)
    sem = asyncio.Semaphore(a.concurrency)
    files = {p: open(f"{out_dir}/{p}.jsonl", "a") for p in {x["part"] for x in todo}}
    extra = json.loads(a.chat_kwargs) if a.chat_kwargs else None
    st = dict(n=0, err=0); t0 = time.time()

    async def one(x):
        async with sem:
            kw = dict(model=a.model, temperature=a.temperature, max_tokens=a.max_tokens,
                      messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": x["prompt"]}])
            if extra:
                kw["extra_body"] = {"chat_template_kwargs": extra}
            if a.top_p:
                kw["top_p"] = a.top_p
            try:
                r = await client.chat.completions.create(**kw)
            except Exception as e:                    # noqa: BLE001
                st["err"] += 1
                print("error", x["id"], str(e)[:200], flush=True)
                return
        m = r.choices[0].message
        ex = getattr(m, "model_extra", None) or {}
        rec = dict(id=x["id"], part=x["part"], text=m.content or "",
                   reasoning_chars=len(ex.get("reasoning_content") or ex.get("reasoning") or ""),
                   finish=r.choices[0].finish_reason, out_tokens=r.usage.completion_tokens,
                   in_tokens=r.usage.prompt_tokens)
        files[x["part"]].write(json.dumps(rec, ensure_ascii=False) + "\n"); files[x["part"]].flush()
        st["n"] += 1
        if st["n"] % 200 == 0:
            print(f"{st} {st['n'] / (time.time() - t0) * 3600:.0f}/h", flush=True)

    await asyncio.gather(*(one(x) for x in todo))
    print("final", st, flush=True)


# ------------------------------------------------------------------ Anthropic (Message Batches)
def anthropic_key():
    kv = {}
    for line in open(os.path.expanduser("~/.config/chief/keys.env")):
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.strip().split("=", 1)
            kv[k.strip()] = v.strip().strip('"').strip("'")
    return kv["ANTHROPIC_API_KEY"]


def run_anthropic(a, todo, out_dir):
    import anthropic
    client = anthropic.Anthropic(api_key=anthropic_key())
    state_p = f"{out_dir}/batches.json"
    state = json.load(open(state_p)) if os.path.exists(state_p) else {}
    by_id = {x["id"]: x for x in todo}
    pending = [b for b, s in state.items() if s != "collected"]
    if not pending and todo:
        reqs = []
        for i, x in enumerate(todo):
            params = dict(model=a.model, max_tokens=a.max_tokens, system=SYSTEM,
                          messages=[{"role": "user", "content": x["prompt"]}])
            if a.effort:
                params["output_config"] = {"effort": a.effort}
            reqs.append({"custom_id": f"r{i}", "params": params})
        idmap = {f"r{i}": x["id"] for i, x in enumerate(todo)}
        for k in range(0, len(reqs), 5000):
            b = client.messages.batches.create(requests=reqs[k:k + 5000])
            state[b.id] = "submitted"
            json.dump(idmap, open(f"{out_dir}/idmap_{b.id}.json", "w"))
            print("submitted batch", b.id, len(reqs[k:k + 5000]), flush=True)
        json.dump(state, open(state_p, "w"))
        pending = [b for b, s in state.items() if s != "collected"]
    files = {}
    for bid in pending:
        while True:
            b = client.messages.batches.retrieve(bid)
            if b.processing_status == "ended":
                break
            print(bid, b.processing_status, dict(b.request_counts), flush=True)
            time.sleep(120)
        idmap = json.load(open(f"{out_dir}/idmap_{bid}.json"))
        for res in client.messages.batches.results(bid):
            iid = idmap[res.custom_id]
            x = by_id.get(iid)
            if x is None:                             # already collected in an earlier run
                continue
            if res.result.type != "succeeded":
                rec = dict(id=iid, part=x["part"], text="", finish=f"batch_{res.result.type}", out_tokens=0, in_tokens=0)
            else:
                m = res.result.message
                text = "".join(getattr(c, "text", "") for c in m.content if c.type == "text")
                rec = dict(id=iid, part=x["part"], text=text, finish=m.stop_reason,
                           out_tokens=m.usage.output_tokens, in_tokens=m.usage.input_tokens)
            f = files.setdefault(x["part"], open(f"{out_dir}/{x['part']}.jsonl", "a"))
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        state[bid] = "collected"; json.dump(state, open(state_p, "w"))
        print("collected", bid, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True); ap.add_argument("--backend", choices=["openai", "anthropic"], required=True)
    ap.add_argument("--model", required=True); ap.add_argument("--url", default="http://127.0.0.1:8011/v1")
    ap.add_argument("--parts", default="mcq,open,calc,fdd"); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-tokens", type=int, default=16000); ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--top-p", type=float, default=0.95); ap.add_argument("--concurrency", type=int, default=128)
    ap.add_argument("--chat-kwargs", default=None, help='JSON for chat_template_kwargs, e.g. {"enable_thinking": true}')
    ap.add_argument("--effort", default=None, help="Claude output_config.effort")
    a = ap.parse_args()
    out_dir = f"{OUT}/{a.name}"; os.makedirs(out_dir, exist_ok=True)
    parts = a.parts.split(",")
    allx = [x for x in items() if x["part"] in parts]
    if a.limit:
        allx = [x for p in parts for x in [y for y in allx if y["part"] == p][:a.limit]]
    done = {p: done_ids(f"{out_dir}/{p}.jsonl") for p in parts}
    todo = [x for x in allx if x["id"] not in done[x["part"]]]
    json.dump(vars(a), open(f"{out_dir}/config.json", "w"), indent=1)
    print(f"{len(todo)} items to run ({len(allx) - len(todo)} done)", flush=True)
    if a.backend == "openai":
        asyncio.run(run_openai(a, todo, out_dir))
    else:
        run_anthropic(a, todo, out_dir)


if __name__ == "__main__":
    main()
