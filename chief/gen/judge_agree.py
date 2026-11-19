"""Agreement between the per-item judge (judge.py) and the per-passage judge (judge_all.py) on the same items."""
import collections, json, sys

per_item = {(r["pid"], r["question"]): r for r in map(json.loads, open(sys.argv[1]))}
qa = {r["pid"]: r for r in map(json.loads, open(sys.argv[2]))}
ok = {"supported", "minor_addition"}
conf = collections.Counter(); n = agree = agree_bin = 0
for r in map(json.loads, open(sys.argv[3])):
    for v, it in zip(r["verdicts"], qa[r["pid"]]["items"]):
        a = per_item.get((r["pid"], it["question"]))
        if not a or a["label"] not in ok | {"unsupported", "wrong"}:
            continue
        n += 1; conf[(a["label"], v["label"])] += 1
        agree += a["label"] == v["label"]; agree_bin += (a["label"] in ok) == (v["label"] in ok)
print(f"n={n} exact agreement {agree/n:.3f}  keep/drop agreement {agree_bin/n:.3f}")
for k, c in sorted(conf.items()):
    print(k, c)
print("batched labels", collections.Counter(v["label"] for r in map(json.loads, open(sys.argv[3])) for v in r["verdicts"]))
