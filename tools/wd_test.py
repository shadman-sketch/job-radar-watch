"""Dry run (no commits): can a headless browser read Workday search pages when the API returns 429?"""
import json, re, time, collections
from playwright.sync_api import sync_playwright
r = json.load(open("data/resolved.json"))
items = [v for v in r.values() if v.get("adapter") == "workday" and re.search(r"\.wd(1|3|5)\.", v["host"])][-12:]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
res = collections.Counter(); links_total = 0; t0 = time.time(); xhr = collections.Counter()
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(user_agent=UA)
    for v in items:
        pg = ctx.new_page()
        pg.on("response", lambda resp: xhr.update([resp.status]) if "/wday/cxs/" in resp.url else None)
        try:
            pg.goto(f"https://{v['host']}/{v['site']}?q=help%20desk", timeout=30000, wait_until="domcontentloaded")
            pg.wait_for_timeout(6000)
            n = len(pg.eval_on_selector_all("a[href*='/job/']", "els => els.map(e => e.href)"))
            res["links>0" if n else "no links"] += 1; links_total += n
        except Exception as e:
            res[type(e).__name__] += 1
        pg.close()
print(f"PART C browser search pages: {dict(res)} | job links {links_total} | cxs responses {dict(xhr)} | {time.time()-t0:.0f}s")
