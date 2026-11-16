"""L4 prep: convert the LBNL FDD CSV files to 5-minute parquet and audit them.

    python -I chief/gen/fdd_prep.py --root data/chief/raw/fdd convert   # CSV -> parquet5/<dataset>/<stem>.parquet
    python -I chief/gen/fdd_prep.py --root data/chief/raw/fdd audit     # md5 duplicates, per-column stats

Run with `python -I` (the CSVs are untrusted downloads). Raw files stay outside git.
The 1-minute data are averaged to 5-minute means (status/mode points become the fraction of the interval
they were on), which is the finest resolution the L4 tasks use.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd


def md5(path, bs=1 << 22):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(bs), b""):
            h.update(b)
    return h.hexdigest()


def read_csv(path):
    with open(path, "r", errors="replace") as f:
        f.readline()
        first = f.readline()
    df = pd.read_csv(path, dtype=str, na_values=["NAN", "NaN", "nan", "", "NA"], keep_default_na=True,
                     low_memory=False)
    tcol = df.columns[0]
    fmt = "%m/%d/%Y %H:%M" if "/" in first.split(",")[0] else None
    ts = pd.to_datetime(df[tcol], format=fmt, errors="coerce")
    df = df.drop(columns=[tcol]).apply(pd.to_numeric, errors="coerce").astype("float32")
    df.index = ts
    df = df[~df.index.isna()].sort_index()
    df = df[~df.index.duplicated()]
    return df


def convert_one(args):
    src, dst = args
    if os.path.exists(dst):
        return dst, "exists"
    df = read_csv(src)
    r = df.resample("5min").mean()
    # keep only intervals that had data (field/lab files have gaps)
    r = r[df.notna().any(axis=1).resample("5min").sum() > 0]
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    r.to_parquet(dst + ".tmp")
    os.replace(dst + ".tmp", dst)
    meta = {"src": src, "md5": md5(src), "rows_1min": int(len(df)), "rows_5min": int(len(r)),
            "start": str(df.index.min()), "end": str(df.index.max()), "columns": list(df.columns)}
    with open(dst[:-8] + ".meta.json", "w") as f:
        json.dump(meta, f)
    return dst, f"{len(df)} -> {len(r)}"


def list_csvs(root):
    out = []
    ex = os.path.join(root, "extracted")
    for ds in sorted(os.listdir(ex)):
        for dp, _, fs in os.walk(os.path.join(ex, ds)):
            for fn in sorted(fs):
                if fn.lower().endswith(".csv"):
                    sub = os.path.relpath(dp, os.path.join(ex, ds)).replace(" ", "_")
                    stem = fn[:-4]
                    out.append((ds, sub, stem, os.path.join(dp, fn)))
    return out


FF_RE = re.compile(r"(fault_?free|baseline|unfaulted|^ERTU|^AHU_annual$|^BoilerPlant$|^ChillerPlant$)", re.I)


def stats(root, files):
    """Per dataset/sub: compare each column in fault-free files against the spread over fault files.
    Columns whose fault-free level is far outside every fault file (or that are constant/implausible)
    point to export artefacts, not fault signatures."""
    pd.set_option("display.width", 250)
    groups = {}
    for ds, sub, stem, src in files:
        groups.setdefault((ds, sub), []).append(stem)
    for (ds, sub), stems in groups.items():
        rows = {}
        for stem in stems:
            d = pd.read_parquet(os.path.join(root, "parquet5", ds, sub, stem + ".parquet"))
            q = d.quantile([0.05, 0.5, 0.95])
            rows[stem] = (q, d.isna().mean(), d.std())
        ff = [s for s in stems if FF_RE.search(s)]
        print(f"===== {ds}/{sub}: {len(stems)} files, fault-free: {ff}")
        cols = sorted(set().union(*[set(r[0].columns) for r in rows.values()]))
        out = []
        for c in cols:
            med = {s: r[0][c].iloc[1] for s, r in rows.items() if c in r[0]}
            p95 = {s: r[0][c].iloc[2] for s, r in rows.items() if c in r[0]}
            nan = {s: r[1][c] for s, r in rows.items() if c in r[1]}
            sd = {s: r[2][c] for s, r in rows.items() if c in r[2]}
            fm = [v for s, v in med.items() if s not in ff]
            out.append(dict(col=c, ff_med=np.mean([med[s] for s in ff if s in med]) if ff else np.nan,
                            ff_p95=np.mean([p95[s] for s in ff if s in p95]) if ff else np.nan,
                            flt_med_min=np.min(fm) if fm else np.nan, flt_med_med=np.median(fm) if fm else np.nan,
                            flt_med_max=np.max(fm) if fm else np.nan,
                            flt_p95_med=np.median([p95[s] for s in p95 if s not in ff]) if fm else np.nan,
                            sd_ff=np.mean([sd[s] for s in ff if s in sd]) if ff else np.nan,
                            nan_max=max(nan.values()), n_files=len(med)))
        print(pd.DataFrame(out).set_index("col").round(3).to_string())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("stage", choices=["convert", "audit", "stats"])
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--datasets", nargs="*", default=None)
    a = ap.parse_args()
    files = [x for x in list_csvs(a.root) if not a.datasets or x[0] in a.datasets]
    if a.stage == "convert":
        jobs = [(src, os.path.join(a.root, "parquet5", ds, sub, stem + ".parquet")) for ds, sub, stem, src in files]
        with ProcessPoolExecutor(a.workers) as ex:
            for dst, msg in ex.map(convert_one, jobs):
                print(dst, msg, flush=True)
    elif a.stage == "stats":
        stats(a.root, files)
    else:
        by = {}
        for ds, sub, stem, src in files:
            m = json.load(open(os.path.join(a.root, "parquet5", ds, sub, stem + ".meta.json")))
            by.setdefault(m["md5"], []).append(f"{ds}/{sub}/{stem}")
        for h, v in by.items():
            if len(v) > 1:
                print("DUPLICATE", h, v)


if __name__ == "__main__":
    sys.exit(main())
