"""Is the L4 diagnose label recoverable from what the prompt shows?

    python -m chief.bench.fdd_solvability

Per dataset, a gradient-boosted classifier is trained on summary statistics of the trend window that appears in
the prompt (train split) and scored on the test split as the same 4-option MCQ (argmax over the offered options).
A second model also gets the generator's deviation-from-fault-free-reference features (`evidence`), which the
prompt does NOT show. If (1) is near chance but (2) is not, the tasks need a reference window in the prompt.
"""
from __future__ import annotations

import collections
import io
import json
import re

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

ROOT = "/srv/data1/liangzhang/open-model-exploration/data/chief"
NONE = "Normal operation (no fault)"


def table(prompt):
    m = re.search(r"\n(time,[^\n]*\n(?:\d[^\n]*\n?)+)", prompt)
    df = pd.read_csv(io.StringIO(m.group(1)), na_values=["nan"]) if m else pd.DataFrame()
    const = re.search(r"Constant during the window: ([^\n]*)", prompt)
    if const:
        for kv in const.group(1).split(", "):
            if "=" in kv:
                k, v = kv.split("=", 1)
                try:
                    df[k.strip()] = float(v)
                except ValueError:
                    pass
    return df.drop(columns=["time"], errors="ignore")


def feats(t, use_ref):
    df = table(t["prompt"]).apply(pd.to_numeric, errors="coerce")
    f = {}
    for c in df.columns:
        x = df[c].to_numpy(float)
        if np.isnan(x).all():
            continue
        f[f"{c}:mean"] = np.nanmean(x); f[f"{c}:std"] = np.nanstd(x)
        f[f"{c}:min"] = np.nanmin(x); f[f"{c}:max"] = np.nanmax(x)
        f[f"{c}:nan"] = np.isnan(x).mean()
    cols = list(df.columns)
    for a in cols:                                   # sensor-vs-setpoint style differences
        if a.endswith(("SPT", "_SP", "STPT", "SETPOINT")) or "SPT" in a:
            base = a.replace("SPSPT", "SP").replace("TEMPSPT", "TEMP").replace("_SPT", "")
            if base in df and base != a:
                f[f"{base}-{a}"] = np.nanmean(df[base] - df[a])
    for a, b in [("MA_TEMP", "OA_TEMP"), ("MA_TEMP", "RA_TEMP"), ("SA_TEMP", "MA_TEMP")]:
        A = [c for c in cols if c.endswith(a)]; Bc = [c for c in cols if c.endswith(b)]
        if A and Bc:
            f[f"{a}-{b}"] = np.nanmean(df[A[0]] - df[Bc[0]])
    if use_ref:
        for e in t.get("evidence") or []:
            if isinstance(e, dict) and "point" in e:
                f[f"ref:{e['point']}:dev"] = e.get("mean", np.nan) - e.get("ref_mean", np.nan)
                f[f"ref:{e['point']}:score"] = e.get("score", np.nan)
    return f


def run(use_ref):
    tr = [json.loads(l) for l in open(f"{ROOT}/gen/fdd_train.jsonl")]
    te = [json.loads(l) for l in open(f"{ROOT}/gen/fdd_test.jsonl")]
    tr = [t for t in tr if t["task_type"] == "diagnose"]; te = [t for t in te if t["task_type"] == "diagnose"]
    res = {}
    for ds in sorted({t["dataset"] for t in te}):
        a = [t for t in tr if t["dataset"] == ds]; b = [t for t in te if t["dataset"] == ds]
        if len(a) < 40 or len(b) < 10:
            continue
        lab = lambda t: t["fault"]["name"] if t["fault"].get("is_fault") else NONE   # noqa: E731
        Xa = pd.DataFrame([feats(t, use_ref) for t in a]); Xb = pd.DataFrame([feats(t, use_ref) for t in b])
        Xb = Xb.reindex(columns=Xa.columns)
        ya = [lab(t) for t in a]
        clf = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1, random_state=0).fit(Xa, ya)
        P = clf.predict_proba(Xb); cls = list(clf.classes_)
        hit = 0; none_hit = 0
        for t, p in zip(b, P):
            sc = {o: (p[cls.index(o)] if o in cls else -1) for o in t["options"]}
            hit += max(sc, key=sc.get) == lab(t)
            none_hit += (NONE in t["options"]) and lab(t) == NONE
        res[ds] = dict(n_train=len(a), n_test=len(b), acc=round(hit / len(b), 3),
                       chance=round(np.mean([1 / len(t["options"]) for t in b]), 3),
                       share_no_fault=round(none_hit / len(b), 3))
    return res


if __name__ == "__main__":
    for use_ref in (False, True):
        r = run(use_ref)
        print("=== prompt-only" if not use_ref else "=== + hidden reference deviations")
        for ds, v in r.items():
            print(f"{v['acc']:.3f} (chance {v['chance']:.2f}, no-fault {v['share_no_fault']:.2f}, n={v['n_test']})  {ds[:80]}")
        n = sum(v["n_test"] for v in r.values())
        print("weighted acc", round(sum(v["acc"] * v["n_test"] for v in r.values()) / n, 3))
