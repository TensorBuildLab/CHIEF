"""Score CHIEF benchmark responses written by chief.eval.run.

    python -m chief.eval.score --name qwen3.5-4b               # mcq, calc, fdd (+ open if judged)
    python -m chief.eval.score --name qwen3.5-4b --judge-open  # grade open answers (Claude Opus 5.5 batch judge)
    python -m chief.eval.score --table                         # summary over all models -> results/eval/summary.json

Open items are graded against the item's rubric (key points + listed errors) by one fixed judge for every model
(claude-opus-5-5 via the Message Batches API). Score = covered key points / all key points - 0.5 * (listed errors
made / listed errors), clipped to [0, 1].
"""
from __future__ import annotations

import argparse
import ast
import collections
import json
import os
import re
import time

from chief.eval.run import OUT, anthropic_key, items

LET = re.compile(r"Answer:\s*\**\s*\(?([A-P])\b")
NUM = re.compile(r"Answer:\s*\**\s*([-+]?\d[\d,]*\.?\d*(?:[eE][-+]?\d+)?)")
PAIR = re.compile(r"Answer:\s*\**\s*(?:Unit\s*)?\(?([A-P])\)?\s*[,;/ ]\s*(?:Fault\s*)?\(?([A-P])\b", re.I)


def as_obj(v):
    if isinstance(v, str):
        try:
            return ast.literal_eval(v)
        except (ValueError, SyntaxError):
            return v
    return v


def score_item(x, text):
    m = x["meta"]
    if x["part"] == "mcq":
        f = LET.findall(text)
        return float(bool(f) and f[-1] == m["answer"])
    if x["part"] == "calc":
        f = NUM.findall(text)
        if not f:
            return 0.0
        try:
            v = float(f[-1].replace(",", ""))
        except ValueError:
            return 0.0
        return float(abs(v - m["answer"]) <= max(abs(m["answer"]) * m["tol_rel"], 1e-6))
    if x["part"] == "fdd":
        key = as_obj(m["answer_key"])
        if m["task_type"] == "compare":
            f = PAIR.findall(text)
            return float(bool(f) and f[-1][0].upper() == key["faulted_unit"] and f[-1][1].upper() == key["fault"])
        if m["task_type"] == "evidence":
            i = text.rfind("Answer:")
            if i < 0:
                return 0.0
            pred = [p.strip(" .*`'\"") for p in re.split(r"[,;\n]", text[i + 7:].split("\n")[0])]
            pred = [p for p in pred if p]
            key = list(key)
            return len(set(pred[:len(key) + 2]) & set(key)) / max(1, len(key))
        f = LET.findall(text)
        return float(bool(f) and f[-1] == key)
    raise ValueError(x["part"])


JUDGE = """You grade an answer to an exam question for building operators against a rubric.

QUESTION: {question}
REFERENCE ANSWER: {reference}
KEY POINTS (each should be covered, in substance, by a good answer):
{kp}
ERRORS (statements that must be penalised if the answer makes them):
{er}

ANSWER TO GRADE:
<answer>
{answer}
</answer>

For each key point decide whether the answer covers it (same meaning; wording may differ). For each listed error
decide whether the answer makes it. Ignore style and length. Return only JSON:
{{"covered": [true/false per key point], "errors_made": [true/false per error], "other_serious_error": "<one sentence or empty>"}}"""


def judge_open(name, model="claude-opus-5-5"):
    import anthropic
    client = anthropic.Anthropic(api_key=anthropic_key())
    xs = {x["id"]: x for x in items() if x["part"] == "open"}
    resp = [json.loads(l) for l in open(f"{OUT}/{name}/open.jsonl")]
    out_p = f"{OUT}/{name}/open_judged.jsonl"
    done = {json.loads(l)["id"] for l in open(out_p)} if os.path.exists(out_p) else set()
    resp = [r for r in resp if r["id"] not in done]
    if not resp:
        return
    reqs, idmap = [], {}
    for i, r in enumerate(resp):
        m = xs[r["id"]]["meta"]
        kp, er = as_obj(m["key_points"]), as_obj(m["errors"])
        prompt = JUDGE.format(question=m["question"], reference=m["reference"],
                              kp="\n".join(f"{k + 1}. {p}" for k, p in enumerate(kp)),
                              er="\n".join(f"{k + 1}. {p}" for k, p in enumerate(er)) or "(none)",
                              answer=r["text"] or "(no answer)")
        reqs.append({"custom_id": f"j{i}", "params": dict(model=model, max_tokens=4000, output_config={"effort": "low"},
                                                          messages=[{"role": "user", "content": prompt}])})
        idmap[f"j{i}"] = (r["id"], len(kp), len(er))
    b = client.messages.batches.create(requests=reqs)
    print("judge batch", b.id, len(reqs), flush=True)
    while client.messages.batches.retrieve(b.id).processing_status != "ended":
        time.sleep(60)
    with open(out_p, "a") as f:
        for res in client.messages.batches.results(b.id):
            iid, nk, ne = idmap[res.custom_id]
            v = None
            if res.result.type == "succeeded":
                t = "".join(getattr(c, "text", "") for c in res.result.message.content if c.type == "text")
                mm = re.search(r"\{.*\}", t, re.S)
                try:
                    v = json.loads(mm.group(0)) if mm else None
                except json.JSONDecodeError:
                    v = None
            if not v:
                f.write(json.dumps(dict(id=iid, score=None, judge="failed")) + "\n"); continue
            cov = sum(bool(c) for c in v.get("covered", [])[:nk]) / max(1, nk)
            err = sum(bool(c) for c in v.get("errors_made", [])[:ne]) / max(1, ne) if ne else 0.0
            f.write(json.dumps(dict(id=iid, score=max(0.0, min(1.0, cov - 0.5 * err)), coverage=cov, error_rate=err,
                                    other=v.get("other_serious_error", "")), ensure_ascii=False) + "\n")


def tax_of(x):
    t = as_obj(x["meta"].get("taxonomy"))
    return t if isinstance(t, list) else []


def score(name):
    xs = {x["id"]: x for x in items()}
    res = {}
    rows = []
    for part in ("mcq", "calc", "fdd"):
        p = f"{OUT}/{name}/{part}.jsonl"
        if not os.path.exists(p):
            continue
        rs = {}
        for l in open(p):
            r = json.loads(l); rs[r["id"]] = r
        exp = [x for x in xs.values() if x["part"] == part]
        for x in exp:
            r = rs.get(x["id"])
            s = score_item(x, r["text"]) if r else None
            rows.append(dict(id=x["id"], part=part, score=s, truncated=bool(r and r.get("finish") in ("length", "max_tokens")),
                             out_tokens=r.get("out_tokens") if r else None, meta=x["meta"], tax=tax_of(x)))
    jp = f"{OUT}/{name}/open_judged.jsonl"
    if os.path.exists(jp):
        js = {json.loads(l)["id"]: json.loads(l) for l in open(jp)}
        for x in xs.values():
            if x["part"] == "open" and x["id"] in js:
                rows.append(dict(id=x["id"], part="open", score=js[x["id"]]["score"], truncated=False,
                                 out_tokens=None, meta=x["meta"], tax=tax_of(x)))

    def agg(sel):
        v = [r["score"] if r["score"] is not None else 0.0 for r in sel]
        return dict(n=len(v), acc=round(sum(v) / len(v), 4)) if v else None

    for part in ("mcq", "open", "calc", "fdd"):
        sel = [r for r in rows if r["part"] == part]
        if not sel:
            continue
        missing = sum(r["score"] is None for r in sel)
        res[part] = dict(agg(sel), missing=missing, truncated=round(sum(r["truncated"] for r in sel) / len(sel), 4),
                         mean_out_tokens=round(sum(r["out_tokens"] or 0 for r in sel) / len(sel)))
    sub = collections.defaultdict(list)
    for r in rows:
        m = r["meta"]
        if r["part"] == "calc":
            sub[f"calc/{m['split']}"].append(r)
        if r["part"] == "fdd":
            sub[f"fdd/{m['task_type']}"].append(r); sub[f"fdd/origin={m['data_origin']}"].append(r)
            sub[f"fdd/family={m['system_family']}"].append(r)
            if m["task_type"] == "diagnose":
                sub[f"fdd/diagnose/seen={m['seen']}"].append(r)
        if r["part"] in ("mcq", "open"):
            for t in r["tax"]:
                sub[f"knowledge/{t}"].append(r)
            sub[f"{r['part']}/type={m['type']}"].append(r)
    res["sub"] = {k: agg(v) for k, v in sorted(sub.items())}
    json.dump(res, open(f"{OUT}/{name}/scores.json", "w"), indent=1)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name"); ap.add_argument("--judge-open", action="store_true"); ap.add_argument("--table", action="store_true")
    a = ap.parse_args()
    if a.judge_open:
        judge_open(a.name)
    if a.name:
        r = score(a.name)
        print(json.dumps({k: v for k, v in r.items() if k != "sub"}, indent=1))
    if a.table:
        tab = {}
        for n in sorted(os.listdir(OUT)):
            if os.path.isdir(f"{OUT}/{n}"):
                r = score(n)
                tab[n] = {k: v["acc"] for k, v in r.items() if k != "sub" and v}
        json.dump(tab, open(f"{OUT}/summary.json", "w"), indent=1)
        for n, v in tab.items():
            print(f"{n:32s} " + " ".join(f"{k}={v.get(k, float('nan')):.3f}" for k in ("mcq", "open", "calc", "fdd") if k in v))


if __name__ == "__main__":
    main()
