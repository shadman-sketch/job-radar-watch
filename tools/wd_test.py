"""Dry run (no commits): run the Workday adapter over every Workday tenant with the checker's settings."""
import json, sys, time, collections
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "checker")
import run, adapters
r = json.load(open("data/resolved.json"))
items = [(cid, v) for cid, v in r.items() if v.get("adapter") == "workday"]
t0 = time.time()
def one(a):
    cid, cfg = a
    _, _, jobs, err = run.fetch({"id": cid}, cfg)
    return cid, jobs, err
res = list(ThreadPoolExecutor(4).map(one, items))
ok = [x for x in res if x[2] is None]; bad = [x for x in res if x[2]]
errs = collections.Counter((e or "")[:40] for _, _, e in bad)
print(f"workday tenants {len(items)} | ok {len(ok)} | failed {len(bad)} | jobs {sum(len(j or []) for _, j, _ in ok)} | {time.time()-t0:.0f}s | errors {dict(errs.most_common(4))}")
