"""Diagnostic only (no commits): why Workday job feeds fail from GitHub runners.
Usage: python tools/wd_probe.py [N]  -> samples N Workday tenants, prints status codes."""
import json, sys, time, collections, requests
sys.path.insert(0, "checker")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
r = json.load(open("data/resolved.json"))
wd = [v for v in r.values() if v.get("adapter") == "workday"][:n]
s = requests.Session(); s.headers.update({"User-Agent": UA, "Accept": "application/json", "Accept-Language": "en-US,en;q=0.9"})
def post(v, term, hdr=None):
    api = f"https://{v['host']}/wday/cxs/{v['tenant']}/{v['site']}/jobs"
    return s.post(api, json={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": term}, headers=hdr or {}, timeout=25)
codes = collections.Counter(); samples = {}
for v in wd:
    try:
        x = post(v, "help desk"); codes[x.status_code] += 1
        samples.setdefault(x.status_code, (v["host"], x.text[:200].replace("\n", " ")))
    except Exception as e:
        k = type(e).__name__; codes[k] += 1; samples.setdefault(k, (v["host"], str(e)[:200]))
    time.sleep(0.3)
print("sequential, 1 term each:", dict(codes))
for k, (h, t) in samples.items(): print("sample", k, h, "|", t)
v = wd[0]
for hdr in ({"Content-Type": "application/json"}, {"Content-Type": "application/json", "Origin": f"https://{v['host']}", "Referer": f"https://{v['host']}/{v['site']}"}):
    x = post(v, "help desk", hdr); print("headers", sorted(hdr), x.status_code, x.text[:150].replace("\n", " "))
# burst: 18 terms back to back on one tenant (what the checker does)
burst = collections.Counter()
from adapters import SEARCH_TERMS
for t in SEARCH_TERMS:
    try: burst[post(v, t).status_code] += 1
    except Exception as e: burst[type(e).__name__] += 1
print("burst of", len(SEARCH_TERMS), "terms on one tenant:", dict(burst))
