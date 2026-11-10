"""Frozen climate catalog with a site-level train/val/test split (stratified by design-condition bins)."""
import json, os, random
from . import design as D, set_design_days as S
CAT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "climates_v0.json")
FORCE_TEST = ["USA_AZ_Tucson"]           # the lab's home climate is always unseen in training

def build(seed=0):
    rows = []
    for site, epw, ddy in D.list_climates():
        try:
            loc, dds, info = S.pick_design_days(S.read_text(ddy))
        except BaseException:
            continue
        # cooling design dry-bulb / wet-bulb (0.4%) -> bins: hot-dry, hot-humid, mild, cold
        db, wb = info.get("db_db") or info.get("wb_db"), info.get("wb_wb")
        hot, humid = db >= 35, wb >= 25
        b = "hot_humid" if (humid and db >= 30) else "hot_dry" if hot else "mild" if db >= 28 else "cool"
        rows.append(dict(site=site, epw=epw, ddy=ddy, design_db=db, design_wb=wb, bin=b))
    rng = random.Random(seed)
    for b in sorted({r["bin"] for r in rows}):
        g = [r for r in rows if r["bin"] == b]; rng.shuffle(g)
        n = len(g); nt = max(1, round(0.12 * n)); nv = max(1, round(0.08 * n))
        for i, r in enumerate(g):
            r["split"] = "test" if i < nt else "val" if i < nt + nv else "train"
    for r in rows:
        if any(k in r["site"] for k in FORCE_TEST):
            r["split"] = "test"
    json.dump(rows, open(CAT, "w"), indent=1)
    return rows

def load(split=None):
    rows = json.load(open(CAT))
    return [(r["site"], r["epw"], r["ddy"]) for r in rows if split is None or r["split"] == split]

if __name__ == "__main__":
    rows = build()
    import collections
    print(collections.Counter((r["bin"], r["split"]) for r in rows))
    print([r["site"][:35] for r in rows if r["split"] == "test"])
