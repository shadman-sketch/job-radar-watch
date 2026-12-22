"""Dry run (no commits). Part A: does a cookie session fix a 429 right away (same tenant, no waiting)?
Part B: time-boxed run of the checker's Workday adapter over all tenants; one summary line per part."""
import json, sys, time, collections, re, requests
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, "checker")
import run
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
r = json.load(open("data/resolved.json"))
items = [(cid, v) for cid, v in r.items() if v.get("adapter") == "workday"]
dc = lambda v: (re.search(r"\.(wd\d+)\.", v["host"]) or [None, "other"])[1]
body = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": "help desk"}
# Part A: 8 tenants on wd1/wd3/wd5 from the end of the list (not touched by earlier probes)
a = collections.Counter()
for cid, v in [x for x in items if dc(x[1]) in ("wd1", "wd3", "wd5")][-8:]:
    api = f"https://{v['host']}/wday/cxs/{v['tenant']}/{v['site']}/jobs"; page = f"https://{v['host']}/{v['site']}"
    p = requests.post(api, json=body, headers={"User-Agent": UA, "Accept": "application/json"}, timeout=25).status_code
    s2 = requests.Session(); s2.headers["User-Agent"] = UA
    try: s2.get(page, timeout=25)
    except Exception: pass
    c = s2.post(api, json=body, headers={"Accept": "application/json", "Content-Type": "application/json", "Origin": f"https://{v['host']}", "Referer": page}, timeout=25).status_code
    a[f"plain {p} -> cookie {c}"] += 1
    time.sleep(1)
print("PART A (same tenant, immediately):", dict(a))
# Part B: the real adapter, 4 workers, stop submitting after 14 minutes
t0 = time.time(); res = []; by_dc = collections.defaultdict(collections.Counter)
def one(a):
    cid, cfg = a
    if time.time() - t0 > 14 * 60: return cid, cfg, None, "not tried (time box)"
    _, _, jobs, err = run.fetch({"id": cid}, cfg)
    return cid, cfg, jobs, err
with ThreadPoolExecutor(4) as ex:
    for f in as_completed([ex.submit(one, x) for x in items]):
        cid, cfg, jobs, err = f.result(); res.append((jobs, err))
        by_dc[dc(cfg)]["ok" if err is None else ("skipped" if err.startswith("not tried") else "fail")] += 1
ok = sum(1 for j, e in res if e is None); fail = sum(1 for j, e in res if e and not e.startswith("not tried")); skip = len(res) - ok - fail
errs = collections.Counter((e or "")[:50] for j, e in res if e and not e.startswith("not tried"))
print(f"PART B: tenants {len(items)} | ok {ok} | failed {fail} | not tried {skip} | jobs {sum(len(j or []) for j, e in res if e is None)} | {time.time()-t0:.0f}s | errors {dict(errs.most_common(3))} | by dc {json.dumps({k: dict(v) for k, v in sorted(by_dc.items())})}")
