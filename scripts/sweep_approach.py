import sys, os, re, subprocess, itertools
sys.path.insert(0, '.')
from concurrent.futures import ProcessPoolExecutor
from dcgym import design as D
def job(args):
    (site, epw, ddy), appr, plant = args
    d = D.Design(seed=0, site=site, epw=epw, ddy=ddy, plant=plant, approach=appr, t_chw=10.0 if plant == "base" else 15.5)
    p = f"/dev/shm/sw_{abs(hash((site, appr, plant)))}"; os.makedirs(p, exist_ok=True)
    D.write_idf(d, p + "/in.idf")
    t = open(p + "/in.idf", encoding="latin-1").read()
    t = re.sub(r"(RunPeriod,\s*\n\s*Annual,.*?\n\s*1,.*?\n\s*1,.*?\n.*?\n\s*)12(,.*?\n\s*)31", r"\g<1>1\g<2>2", t, flags=re.S)
    open(p + "/in.idf", "w", encoding="latin-1").write(t)
    subprocess.run(["/srv/data1/EnergyPlus-22-2-0/energyplus", "-w", epw, "-d", p, p + "/in.idf"], capture_output=True)
    ok = "Completed Successfully" in open(p + "/eplusout.err", errors="ignore").read()
    subprocess.run(["rm", "-rf", p])
    return site[:28], appr, plant, ok
cl = D.list_climates()
jobs = list(itertools.product(cl, [2.8, 3.2, 3.6, 3.9, 4.3, 4.8, 5.6], ["base", "modern"]))
with ProcessPoolExecutor(100) as ex:
    res = list(ex.map(job, jobs))
import collections
tab = collections.defaultdict(dict)
for s, a, p, ok in res: tab[(s, p)][a] = "ok" if ok else "--"
for k in sorted(tab): print(f"{k[0]:30s} {k[1]:7s}", " ".join(f"{a}:{tab[k][a]}" for a in sorted(tab[k])))
