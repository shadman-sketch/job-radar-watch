"""Diagnostic only (no commits): Workday 429 behaviour by datacenter and pacing."""
import json, sys, time, collections, re, requests
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
r = json.load(open("data/resolved.json"))
wd = [v for v in r.values() if v.get("adapter") == "workday"]
by_dc = collections.defaultdict(list)
for v in wd: by_dc[re.search(r"\.(wd\d+)\.", v["host"]).group(1) if re.search(r"\.(wd\d+)\.", v["host"]) else "other"].append(v)
out = []
print("tenants per datacenter:", {k: len(v) for k, v in sorted(by_dc.items())})
s = requests.Session(); s.headers.update({"User-Agent": UA, "Accept": "application/json", "Content-Type": "application/json"})
def post(v, term="help desk"):
    api = f"https://{v['host']}/wday/cxs/{v['tenant']}/{v['site']}/jobs"
    return s.post(api, json={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": term}, timeout=25)
RUN1 = False
# 1) one request per tenant, 6 tenants per datacenter, 2 s apart; show Retry-After
for dc, vs in (sorted(by_dc.items()) if RUN1 else []):
    c = collections.Counter(); ra = set()
    for v in vs[:6]:
        try:
            x = post(v); c[x.status_code] += 1
            if x.status_code == 429: ra.add(x.headers.get("Retry-After")); ra.add(x.headers.get("x-ratelimit-reset") or "")
        except Exception as e: c[type(e).__name__] += 1
        time.sleep(2)
    print(f"{dc}: {dict(c)} retry-after={sorted(str(a) for a in ra)}")
# 2) after a 429, how long until the same tenant answers 200?
v = by_dc.get("wd5", wd)[0]
t0 = time.time(); got = None
for wait in (0, 5, 10, 20, 40, 60):
    time.sleep(wait)
    try: code = post(v).status_code
    except Exception as e: code = type(e).__name__
    out.append(f"+{wait}s:{code}")
    if code == 200: break
# 3) GET of the public careers page (HTML) for a 429 tenant
try:
    x = s.get(f"https://{v['host']}/{v['site']}", timeout=25, headers={"Accept": "text/html"}); out.append(f"page GET {x.status_code} {len(x.text)}")
except Exception as e: print("careers page GET error", e)

# 4) browser-like session: load careers page first to get cookies, then POST
s2 = requests.Session(); s2.headers.update({"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
try:
    g = s2.get(f"https://{v['host']}/{v['site']}", timeout=25); out.append(f"cookie page {g.status_code} cookies={len(s2.cookies)}")
    p = s2.post(f"https://{v['host']}/wday/cxs/{v['tenant']}/{v['site']}/jobs", json={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": "help desk"}, headers={"Accept": "application/json", "Content-Type": "application/json", "Origin": f"https://{v['host']}", "Referer": f"https://{v['host']}/{v['site']}"}, timeout=25)
    out.append(f"post with cookies {p.status_code}")
except Exception as e: out.append(f"cookie test error {e}")
print(" | ".join(out))
