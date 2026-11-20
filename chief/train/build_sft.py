"""Assemble training files from the corpus layers, excluding everything held out for the benchmark.

    python -m chief.train.build_sft        # -> data/chief/train/{cpt,sft}.jsonl + stats.json

cpt.jsonl  L1 cleaned text (held-out docs removed), for continued pretraining. One record per document.
sft.jsonl  chat records {messages, layer, group, license, tier, id}:
           L2 items judged supported/minor_addition (held-out docs removed),
           L3 calc_train problems (worked solution as the answer),
           L4 fdd_train tasks.
L2 items whose source passage is unjudged (judge failed) are dropped. Share-alike (A-SA) and research-only (B) records
keep their tier so release shards can be split later; the licence filter for public release is applied at export.
"""
import collections
import json
import os
import random

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
SYSTEM = ("You are CHIEF, an experienced chief engineer and facility manager. You help building operators run, "
          "maintain and troubleshoot buildings safely and efficiently. Be precise, practical and honest about "
          "uncertainty; recommend a technician or specialist when a task needs hands-on work.")
KEEP = {"supported", "minor_addition"}


def main():
    out = f"{ROOT}/train"; os.makedirs(out, exist_ok=True)
    held = set(json.load(open(f"{ROOT}/bench/heldout_docs.json"))["docs"])
    st = collections.Counter()
    # ---- L1
    with open(f"{out}/cpt.jsonl", "w") as f:
        for g in ["federal", "oer", "onet", "swdocs", "papers", "wiki", "stackexchange"]:
            for l in open(f"{ROOT}/clean/{g}.jsonl"):
                r = json.loads(l)
                if r["id"] in held:
                    st["cpt_heldout_dropped"] += 1; continue
                f.write(json.dumps(dict(id=r["id"], group=g, license=r.get("license", ""), tier=r.get("tier", ""),
                                        text=r["text"]), ensure_ascii=False) + "\n")
                st["cpt_docs"] += 1; st["cpt_chars"] += len(r["text"])
    recs = []
    # ---- L2
    verdicts = {}
    for l in open(f"{ROOT}/gen/judge_all.jsonl"):
        r = json.loads(l); verdicts[r["pid"]] = r["verdicts"]
    for l in open(f"{ROOT}/gen/qa.jsonl"):
        r = json.loads(l)
        if r["doc"] in held:
            st["l2_heldout_dropped"] += len(r["items"]); continue
        vs = verdicts.get(r["pid"])
        for k, it in enumerate(r["items"]):
            lab = vs[k]["label"] if vs and k < len(vs) else "unjudged"
            st["l2_" + lab] += 1
            if lab not in KEEP:
                continue
            recs.append(dict(id=f"{r['pid']}::{k}", layer="L2", group=r["group"], type=it["type"],
                             taxonomy=it["taxonomy"], license=r["license"], tier=r["tier"], source_url=r["url"],
                             messages=[{"role": "system", "content": SYSTEM},
                                       {"role": "user", "content": it["question"]},
                                       {"role": "assistant", "content": it["answer"]}]))
    # ---- L3
    for l in open(f"{ROOT}/gen/calc_train.jsonl"):
        r = json.loads(l)
        recs.append(dict(id=r["id"], layer="L3", group="calc", type=r["family"], taxonomy=r["taxonomy"],
                         license=r["license"], tier=r["tier"],
                         messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": r["question"]},
                                   {"role": "assistant", "content": r["solution"]}]))
    # ---- L4
    for l in open(f"{ROOT}/gen/fdd_train.jsonl"):
        r = json.loads(l)
        ans = r["answer"] if isinstance(r["answer"], str) else json.dumps(r["answer"], ensure_ascii=False)
        recs.append(dict(id=r["id"], layer="L4", group=r["source"], type=r["task_type"], taxonomy=r["taxonomy"],
                         license=r["license"], tier="A", data_origin=r["data_origin"],
                         messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": r["prompt"]},
                                   {"role": "assistant", "content": ans}]))
    random.Random(0).shuffle(recs)
    with open(f"{out}/sft.jsonl", "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            st[f"sft_{r['layer']}"] += 1
    st["cpt_tokens_M"] = round(st.pop("cpt_chars") / 4e6, 1)
    json.dump(dict(st), open(f"{out}/stats.json", "w"), indent=1)
    print(dict(st))


if __name__ == "__main__":
    main()
