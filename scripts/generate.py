"""Generate DC-Gym episodes in parallel.   python scripts/generate.py --start 0 --n 1000 --workers 100 --out data/dcgym_v0"""
import argparse, json, os, sys, time, traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SPLIT_OFFSET = {"train": 0, "val": 10_000_000, "test": 20_000_000}

def one(seed, out, split, version=0):
    from dcgym import sim, climates
    cl = climates.load(split)
    p = os.path.join(out, f"ep_{seed:07d}.json")
    if os.path.exists(p):
        return seed, "skip", 0
    try:
        m = sim.run_episode(seed, out, climates=cl, version=version)
        ok = m["steps"] == m["expected_steps"] and m["eplus_exit"] == 0 and not m["handle_error"]
        return seed, "ok" if ok else "bad", m["wall_s"]
    except BaseException:
        return seed, "error: " + traceback.format_exc()[-300:], 0

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=0); ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--workers", type=int, default=100); ap.add_argument("--out", default="data/dcgym_v0")
    ap.add_argument("--split", default="train", choices=list(SPLIT_OFFSET))
    ap.add_argument("--version", type=int, default=0, help="DC-Gym physics version (1 = rack dT + server temp response)")
    a = ap.parse_args(); a.out = os.path.join(a.out, a.split); os.makedirs(a.out, exist_ok=True)
    off = SPLIT_OFFSET[a.split]
    t0 = time.time(); done = 0
    with ProcessPoolExecutor(a.workers) as ex, open(os.path.join(a.out, "manifest.jsonl"), "a") as log:
        futs = [ex.submit(one, off + s, a.out, a.split, a.version) for s in range(a.start, a.start + a.n)]
        for f in as_completed(futs):
            seed, status, w = f.result(); done += 1
            log.write(json.dumps(dict(seed=seed, status=status, wall_s=w)) + "\n"); log.flush()
            if done % 100 == 0 or done == a.n:
                el = time.time() - t0
                print(f"{done}/{a.n} episodes, {el/60:.1f} min, {done/el*3600:.0f} episodes/h", flush=True)
