"""Does retrieval from the corpus help a small model answer human-written questions?

    python -m chief.eval.rag_utility index K            # passages + BM25 index (also: v1_general)
    python -m chief.eval.rag_utility retrieve           # top passages per question and condition
    python -m chief.eval.rag_utility run --name qwen3.5-4b --url http://127.0.0.1:8100/v1 --model qwen3.5-4b
    python -m chief.eval.rag_utility score              # accuracy, intervals and paired tests -> paper/rag_utility.json
    python -m chief.eval.rag_utility analyse            # sources of retrieved passages, changed answers

Questions: the multiple-choice questions of the NRC generic fundamentals examination banks that are complete, need
no drawing and are on topics shared with building plant (data/chief/qa/nrc_gfe.jsonl). They are written by NRC
examiners and are not part of the knowledge text.
Conditions: none (closed book); K (CHIEF-K, all tiers); K_open (tiers A and A-SA only); v1_general (the research
papers, Wikipedia articles and Stack Exchange threads of corpus version 1, after its cleaning step).
Retrieval: BM25 (k1 1.2, b 0.75) over passages of about 1,200 characters; query = question and options; top 5.
A passage that repeats 10 consecutive words of the question is not used, and such cases are counted.
The model, the prompt and the sampling settings are the same in every condition: the model's separate reasoning mode
is off, temperature 0, at most 4,096 output tokens (the prompt still asks for the reasoning before the answer). When
an output has no answer line, usually because it was cut off, the model is asked once, with its own output in the
conversation, to state the final answer, and its reply is constrained to continue the line "Answer:"; the number of
such follow-ups is reported per condition.
Two pilots were stopped because of cut-off answers and their output is not used: reasoning mode on with 8,000
tokens (163 of the first 974 closed-book answers of one model cut off, no other condition run), and reasoning mode
off with 2,048 tokens and no follow-up (one model, closed book and retrieval from K complete: 191 of 1,279 answers
cut off in each, accuracy 67.7% and 68.3% with cut-off answers counted as wrong).
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import json
import math
import os
import pickle
import random
import re

ROOT = "/srv/data1/liangzhang/open-model-exploration"
D = f"{ROOT}/data/chief"
W = f"{D}/rag_utility"
OUT = f"{ROOT}/results/rag_utility"
CONDS = ["none", "K", "K_open", "v1_general"]
K1, B, TOPK, PLEN = 1.2, 0.75, 5, 1200
SYSTEM = ("You answer multiple-choice questions from an operator examination on plant components, fluid flow, heat "
          "transfer and thermodynamics. Exactly one option is correct.")
SYSTEM_REF = SYSTEM + (" Reference passages are given before the question. They were found by keyword search and may "
                       "or may not be relevant; use them when they help.")
FMT = "\n\nThink it through, then finish with a final line exactly of the form 'Answer: <letter>'."
LET = re.compile(r"Answer:\s*\**\s*\(?([A-D])\b")
FINAL = "Stop here. State your final answer now as a single line of the form 'Answer: <letter>' and nothing else."


def letter(r):
    """Final letter of a result row: from the answer line, else from the follow-up reply, else None."""
    m = LET.findall(r["text"])
    if m:
        return m[-1]
    m = LET.findall(r.get("forced") or "") or re.findall(r"\b([A-D])\b", r.get("forced") or "")
    return m[-1] if m else None


def questions():
    out = []
    for l in open(f"{D}/qa/nrc_gfe.jsonl"):
        r = json.loads(l)
        if r["building_relevant"] and r["complete"] and not r["needs_figure"]:
            out.append(r)
    return out


def sources(corpus):
    if corpus == "K":
        for l in open(f"{D}/v2/K_knowledge.jsonl"):
            r = json.loads(l)
            yield r["id"], r.get("title") or "", r["tier"], r["text"]
    elif corpus == "v1_general":
        for g in ("papers", "wiki", "stackexchange"):
            for l in open(f"{D}/clean/{g}.jsonl"):
                r = json.loads(l)
                yield r["id"], r.get("title") or "", r.get("tier") or "", r["text"]
    else:
        raise SystemExit("unknown corpus " + corpus)


def chunks(text):
    buf = ""
    for para in text.split("\n"):
        while len(para) > 2 * PLEN:                      # a very long line (table dumps): hard split
            yield para[:PLEN]
            para = para[PLEN:]
        if len(buf) + len(para) > PLEN and buf.strip():
            yield buf
            buf = ""
        buf += para + "\n"
    if len(buf.strip()) >= 200:
        yield buf


def index(corpus):
    import numpy as np
    import scipy.sparse as sp
    from sklearn.feature_extraction.text import CountVectorizer
    os.makedirs(W, exist_ok=True)
    meta, texts = [], []
    for did, title, tier, text in sources(corpus):
        for c in chunks(text):
            meta.append((did, title[:120], tier))
            texts.append(c)
    print(corpus, len(texts), "passages", sum(map(len, texts)) / 4e6, "M tokens (chars/4)", flush=True)
    cv = CountVectorizer(lowercase=True, token_pattern=r"(?u)\b[a-zA-Z0-9][a-zA-Z0-9\-]+\b", stop_words="english",
                         min_df=2, dtype=np.float32)
    X = cv.fit_transform(texts).tocsr()
    n = X.shape[0]
    dl = np.asarray(X.sum(axis=1)).ravel()
    df = np.bincount(X.indices, minlength=X.shape[1])
    idf = np.log(1 + (n - df + 0.5) / (df + 0.5)).astype(np.float32)
    rows = np.repeat(np.arange(n), np.diff(X.indptr))
    tf = X.data
    X.data = (tf * (K1 + 1) / (tf + K1 * (1 - B + B * dl[rows] / dl.mean()))) * idf[X.indices]
    pickle.dump(dict(vocab=cv.vocabulary_, M=sp.csc_matrix(X), meta=meta, texts=texts,
                     analyzer_pattern=cv.token_pattern), open(f"{W}/index_{corpus}.pkl", "wb"), protocol=4)
    print("indexed", X.shape, "nnz", X.nnz, flush=True)


def _norm(t):
    return re.findall(r"[a-z0-9]+", t.lower())


def retrieve():
    import numpy as np
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
    qs = questions()
    res = {q["id"]: {} for q in qs}
    stats = {}
    for corpus in ("K", "v1_general"):
        ix = pickle.load(open(f"{W}/index_{corpus}.pkl", "rb"))
        M, vocab, meta, texts = ix["M"], ix["vocab"], ix["meta"], ix["texts"]
        open_mask = np.array([m[2] in ("A", "A-SA") for m in meta])
        tok = re.compile(ix["analyzer_pattern"])
        leak = collections.Counter()
        for q in qs:
            query = q["question"] + " " + " ".join(q["options"].values())
            terms = {vocab[t] for t in (w.lower() for w in tok.findall(query)) if t in vocab and t not in ENGLISH_STOP_WORDS}
            if not terms:
                continue
            s = np.asarray(M[:, sorted(terms)].sum(axis=1)).ravel()
            qw = _norm(q["question"])
            grams = {" ".join(qw[i:i + 10]) for i in range(max(0, len(qw) - 9))}
            for cond, mask in ((corpus, None), ("K_open", open_mask)) if corpus == "K" else ((corpus, None),):
                sc = s if mask is None else np.where(mask, s, 0)
                top = np.argpartition(-sc, 40)[:40]
                top = top[np.argsort(-sc[top])]
                keep = []
                for i in top:
                    if sc[i] <= 0 or len(keep) == TOPK:
                        break
                    pw = " ".join(_norm(texts[i]))
                    if any(g in pw for g in grams):
                        leak[cond] += 1
                        continue
                    keep.append(dict(doc=meta[i][0], title=meta[i][1], tier=meta[i][2], score=float(sc[i]), text=texts[i].strip()))
                res[q["id"]][cond] = keep
        stats[corpus] = dict(passages=len(texts), leak_skipped=dict(leak))
        print(corpus, stats[corpus], flush=True)
    with open(f"{W}/retrieved.jsonl", "w") as f:
        for q in qs:
            f.write(json.dumps(dict(id=q["id"], ctx=res[q["id"]]), ensure_ascii=False) + "\n")
    json.dump(stats, open(f"{W}/retrieve_stats.json", "w"), indent=1)


def prompt(q, ctx):
    opts = "\n".join(f"{k}. {v}" for k, v in sorted(q["options"].items()))
    body = f"{q['question']}\n\n{opts}{FMT}"
    if not ctx:
        return body
    ref = "\n\n".join(f"[{i + 1}] {c['title']}\n{c['text']}" for i, c in enumerate(ctx))
    return f"Reference passages:\n\n{ref}\n\nQuestion:\n{body}"


async def _run(a):
    from openai import AsyncOpenAI
    cli = AsyncOpenAI(base_url=a.url, api_key="none", timeout=3600)
    qs = {q["id"]: q for q in questions()}
    ctx = {json.loads(l)["id"]: json.loads(l)["ctx"] for l in open(f"{W}/retrieved.jsonl")}
    os.makedirs(f"{OUT}/{a.name}", exist_ok=True)
    sem = asyncio.Semaphore(a.concurrency)
    for cond in a.conds.split(","):
        path = f"{OUT}/{a.name}/{cond}.jsonl"
        done = {json.loads(l)["id"] for l in open(path)} if os.path.exists(path) else set()
        todo = [i for i in qs if i not in done][: a.limit or None]
        f = open(path, "a")

        async def one(i):
            c = [] if cond == "none" else ctx[i].get(cond, [])
            msgs = [dict(role="system", content=SYSTEM_REF if cond != "none" else SYSTEM),
                    dict(role="user", content=prompt(qs[i], c))]
            async with sem:
                try:
                    r = await cli.chat.completions.create(model=a.model, messages=msgs, temperature=a.temperature,
                                                          max_tokens=a.max_tokens, seed=a.seed,
                                                          extra_body=dict(chat_template_kwargs=dict(enable_thinking=a.thinking)))
                    ch = r.choices[0]
                    text, fin, usage = ch.message.content or "", ch.finish_reason, (r.usage.completion_tokens if r.usage else 0)
                    forced = ""
                    if not LET.search(text):               # no answer line (usually cut off): ask for the final answer
                        r2 = await cli.chat.completions.create(   # the reply continues an answer line already begun
                            model=a.model, temperature=0.0, max_tokens=4, seed=a.seed,
                            messages=msgs + [dict(role="assistant", content=text), dict(role="user", content=FINAL),
                                             dict(role="assistant", content="Answer:")],
                            extra_body=dict(add_generation_prompt=False, continue_final_message=True,
                                            chat_template_kwargs=dict(enable_thinking=False)))
                        forced = "Answer:" + (r2.choices[0].message.content or "")
                    err = None
                except Exception as e:
                    text, fin, usage, err = "", "error", 0, repr(e)[:200]
            if err is None:
                f.write(json.dumps(dict(id=i, cond=cond, n_ctx=len(c), text=text, finish=fin, out_tokens=usage, forced=forced),
                                   ensure_ascii=False) + "\n")
                f.flush()
            return err
        errs = [e for e in await asyncio.gather(*(one(i) for i in todo)) if e]
        f.close()
        print(a.name, cond, "ran", len(todo), "errors", len(errs), errs[:2], flush=True)


def _wilson(k, n, z=1.96):
    if not n:
        return (0, 0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def _mcnemar(b, c):
    """Exact two-sided McNemar test on discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n * 2
    return min(1.0, p)


def score():
    qs = {q["id"]: q for q in questions()}
    out = dict(n_questions=len(qs), retrieval=json.load(open(f"{W}/retrieve_stats.json")), models={})
    allok = {}
    for name in sorted(os.listdir(OUT)):
        ok, res = {}, {}
        for cond in CONDS:
            p = f"{OUT}/{name}/{cond}.jsonl"
            if not os.path.exists(p):
                continue
            rows = {}
            for l in open(p):
                r = json.loads(l)
                rows[r["id"]] = r
            if len(rows) < len(qs):
                print(name, cond, "incomplete", len(rows))
                continue
            c = {}
            for i, r in rows.items():
                c[i] = letter(r) == qs[i]["answer"]
            ok[cond] = c
            k = sum(c.values())
            lo, hi = _wilson(k, len(c))
            res[cond] = dict(correct=k, n=len(c), acc=k / len(c), ci95=[lo, hi],
                             follow_up=sum(1 for r in rows.values() if not LET.search(r["text"])),
                             no_answer=sum(1 for r in rows.values() if letter(r) is None),
                             truncated=sum(1 for r in rows.values() if r["finish"] == "length"),
                             mean_out_tokens=sum(r["out_tokens"] for r in rows.values()) / len(rows))
        pairs = {}
        for x, y in (("K", "none"), ("K_open", "none"), ("v1_general", "none"), ("K", "v1_general"), ("K", "K_open")):
            if x in ok and y in ok:
                b = sum(1 for i in qs if ok[x][i] and not ok[y][i])
                c = sum(1 for i in qs if ok[y][i] and not ok[x][i])
                pairs[f"{x} vs {y}"] = dict(only_first=b, only_second=c, diff_points=100 * (b - c) / len(qs), p_mcnemar=_mcnemar(b, c))
        topics = {}
        for t in sorted({q["topic"] for q in qs.values()}):
            ids = [i for i in qs if qs[i]["topic"] == t]
            topics[t] = dict(n=len(ids), **{c: sum(ok[c][i] for i in ids) / len(ids) for c in ok})
        out["models"][name] = dict(conditions=res, paired=pairs, topics=topics)
        allok[name] = ok
        print(name, {c: round(v["acc"], 4) for c, v in res.items()}, {k: (v["diff_points"], v["p_mcnemar"]) for k, v in pairs.items()})
    # Exploratory, not planned before the runs: the three models pooled. For each question the difference in the
    # number of models answering correctly (-3..3) between two conditions; two-sided sign-flip permutation test.
    import numpy as np
    rng = np.random.default_rng(7)
    full = [m for m in allok if all(c in allok[m] for c in CONDS)]
    out["pooled"] = dict(models=full, note="exploratory; sign-flip permutation test on per-question differences, 100,000 draws")
    ids = sorted(qs)
    for x, y in (("K", "none"), ("K_open", "none"), ("v1_general", "none"), ("K", "v1_general")):
        d = np.array([sum(allok[m][x][i] - allok[m][y][i] for m in full) for i in ids], dtype=float)
        obs = d.mean()
        sims = (rng.choice([-1.0, 1.0], size=(100000, len(d))) * d).mean(axis=1) if len(full) else np.zeros(1)
        out["pooled"][f"{x} vs {y}"] = dict(diff_points=100 * obs / max(1, len(full)), p_permutation=float((np.abs(sims) >= abs(obs) - 1e-12).mean()),
                                            acc_first=float(np.mean([allok[m][x][i] for m in full for i in ids])),
                                            acc_second=float(np.mean([allok[m][y][i] for m in full for i in ids])))
    # Holm correction over the per-model paired tests
    tests = sorted((v["p_mcnemar"], m, k) for m, r in out["models"].items() for k, v in r["paired"].items())
    holm, worst = {}, 0.0
    for j, (pv, m, k) in enumerate(tests):
        worst = max(worst, min(1.0, pv * (len(tests) - j)))
        holm[f"{m}: {k}"] = worst
        out["models"][m]["paired"][k]["p_holm"] = worst
    print("pooled", {k: (round(v["diff_points"], 2), v["p_permutation"]) for k, v in out["pooled"].items() if isinstance(v, dict)})
    print("Holm < 0.05:", [k for k, v in holm.items() if v < 0.05])
    json.dump(out, open(f"{ROOT}/chief/paper/rag_utility.json", "w"), indent=1)


def analyse():
    """Where the retrieved passages come from, and which questions change between conditions."""
    qs = {q["id"]: q for q in questions()}
    man = {}
    for l in open(f"{D}/v2/manifest.jsonl"):
        r = json.loads(l)
        man[r["id"]] = r
    ctx = {json.loads(l)["id"]: json.loads(l)["ctx"] for l in open(f"{W}/retrieved.jsonl")}
    kind, tier, title, grp = (collections.Counter() for _ in range(4))
    for i in qs:
        for p in ctx[i].get("K", []):
            m = man.get(p["doc"], {})
            kind[m.get("kind", "?")] += 1
            tier[m.get("tier", "?")] += 1
            title[re.sub(r":? ?DOE-HDBK-\d+/\d-\d+.*", "", p["title"])[:70]] += 1
        for p in ctx[i].get("v1_general", []):
            grp[p["doc"].split("/")[0]] += 1
    out = dict(K_passages_by_kind=dict(kind.most_common()), K_passages_by_tier=dict(tier.most_common()),
               K_passages_top_titles=dict(title.most_common(15)), v1_general_passages_by_group=dict(grp.most_common()),
               models={})
    for name in sorted(os.listdir(OUT)):
        ok = {}
        for cond in CONDS:
            p = f"{OUT}/{name}/{cond}.jsonl"
            if os.path.exists(p):
                ok[cond] = {}
                for l in open(p):
                    r = json.loads(l)
                    ok[cond][r["id"]] = letter(r) == qs[r["id"]]["answer"]
        if not {"none", "K"} <= set(ok) or len(ok["K"]) < len(qs):
            continue
        helped = [i for i in qs if ok["K"][i] and not ok["none"][i]]
        hurt = [i for i in qs if ok["none"][i] and not ok["K"][i]]
        calc = lambda i: bool(re.search(r"\d", " ".join(qs[i]["options"].values())) and re.search(r"approximate|calculat|how many|what is the", qs[i]["question"], re.I))
        num = [i for i in qs if calc(i)]
        out["models"][name] = dict(
            helped=len(helped), hurt=len(hurt),
            numeric_questions=dict(n=len(num), **{c: sum(ok[c][i] for i in num) / max(1, len(num)) for c in ok}),
            other_questions=dict(n=len(qs) - len(num), **{c: sum(ok[c][i] for i in qs if i not in set(num)) / max(1, len(qs) - len(num)) for c in ok}),
            helped_by_topic=dict(collections.Counter(qs[i]["topic"] for i in helped).most_common()),
            hurt_by_topic=dict(collections.Counter(qs[i]["topic"] for i in hurt).most_common()),
            examples_helped=helped[:8], examples_hurt=hurt[:8])
    json.dump(out, open(f"{ROOT}/chief/paper/rag_utility_analysis.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "models"}, indent=1)[:1500])
    for n, v in out["models"].items():
        print(n, "helped", v["helped"], "hurt", v["hurt"], "numeric", v["numeric_questions"], "other", v["other_questions"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["index", "retrieve", "run", "score", "analyse"])
    ap.add_argument("corpus", nargs="?", default="K")
    ap.add_argument("--name"); ap.add_argument("--url", default="http://127.0.0.1:8100/v1"); ap.add_argument("--model")
    ap.add_argument("--conds", default=",".join(CONDS)); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-tokens", type=int, default=4096); ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--thinking", action="store_true", help="leave the model's separate reasoning mode on")
    ap.add_argument("--seed", type=int, default=7); ap.add_argument("--concurrency", type=int, default=128)
    a = ap.parse_args()
    if a.cmd == "index":
        index(a.corpus)
    elif a.cmd == "retrieve":
        retrieve()
    elif a.cmd == "run":
        asyncio.run(_run(a))
    elif a.cmd == "analyse":
        analyse()
    else:
        score()
