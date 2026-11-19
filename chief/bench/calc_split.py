"""L3 train/test split. Test = fresh instances (seed 777, 100 per family, inputs never seen in training) and
4 whole families held out of training to test transfer to unseen calculation types.

    python -m chief.bench.calc_split
"""
import collections
import json

from chief.gen.calc import make

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
OOD = {"tower_water_balance", "motor_upgrade_savings", "degree_day_baseline", "superheat_subcool"}
CANARY = "CHIEF-BENCH canary 7d1e3b52-2c9f-4a58-9f1d-6e0a8b3c4d21"


def main():
    train = [json.loads(l) for l in open(f"{ROOT}/gen/calc.jsonl")]
    seen = {r["question"] for r in train}
    with open(f"{ROOT}/gen/calc_train.jsonl", "w") as f:
        n = 0
        for r in train:
            if r["family"] not in OOD:
                f.write(json.dumps(r, ensure_ascii=False) + "\n"); n += 1
    per = collections.Counter(); test = []
    for r in make(20000, seed=777):
        if per[r["family"]] >= 100 or r["question"] in seen:
            continue
        per[r["family"]] += 1
        r["id"] = r["id"].replace("calc/", "calc-test/")
        r["split"] = "test_ood_family" if r["family"] in OOD else "test_iid"
        r["canary"] = CANARY
        test.append(r)
    with open(f"{ROOT}/bench/calc_test.jsonl", "w") as f:
        for r in test:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"train {n} (dropped {len(train) - n} OOD-family items); test {len(test)}",
          collections.Counter(r["split"] for r in test))


if __name__ == "__main__":
    main()
