"""Isolated test: career pages with no job sitemap. Read the public page, follow at most three of its own 'search jobs' links, and note any
public job system or job sitemap behind them. Stops at the first refusal."""
import json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlparse
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "checker"))
from adapters import detect, detect_phenom  # noqa: E402
from run import session  # noqa: E402
from v2 import altsites  # noqa: E402
def one(h):
    s, row = session(), dict(h, found=[], links=[])
    try:
        t = altsites._get(s, h["url"]).text
        L = [(urljoin(h["url"], a), re.sub(r"<[^>]+>|\s+", " ", b).strip()) for a, b in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', t, re.S)]
        L = [(a, b) for a, b in L if a.startswith("http") and re.search(r"search|open(ing|\s)|job|apply|opportunit|position|professional|corporate|student|graduate", a + " " + b, re.I) and not re.search(r"linkedin|facebook|twitter|instagram|youtube|glassdoor|privacy|\.pdf", a)]
        L.sort(key=lambda x: (urlparse(x[0]).netloc == urlparse(h["url"]).netloc, not re.search(r"search|view|job", x[1], re.I))); done = set()
        for a, b in L:
            if a in done or len(done) >= 3: continue
            done.add(a); row["links"].append([a[:160], b[:50]])
            if "myworkday" in a: row["found"].append(dict(adapter="workday", via=a[:160])); continue
            time.sleep(0.6); r = altsites._get(s, a, 20); D = [d for d in detect(r.text + " " + r.url) if d["adapter"] != "workday"]; p = detect_phenom(r.text, r.url)
            row["found"] += [dict(d, via=r.url[:160]) for d in D[:3]] + ([dict(p, via=r.url[:160])] if p else [])
            b0 = f"{urlparse(r.url).scheme}://{urlparse(r.url).netloc}"
            if b0 != f"{urlparse(h['url']).scheme}://{urlparse(h['url']).netloc}":
                try: row["found"].append(dict(adapter="sitemap", base=b0, jobs=len(altsites.sitemap(s, b0, None, 4))))
                except RuntimeError: pass
        row["result"] = "ok"
    except Exception as e: row["result"] = f"{type(e).__name__}: {str(e)[:100]}"
    return row
with ThreadPoolExecutor(6) as ex: R = list(ex.map(one, json.load(open(ROOT / "lab/hop_in.json"))))
json.dump(R, open(ROOT / "lab_out/hop.json", "w"), indent=1); print("hop", len(R), sum(bool(r["found"]) for r in R))
