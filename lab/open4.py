"""Isolated test: open postings once (one employer at a time, a pause between requests, stop at refusals) and keep facts and short
requirement sentences. Then look at each unread Workday employer's OWN career site once for another public feed."""
import csv, gzip, json, re, sys, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "checker"))
from adapters import detect, detect_phenom  # noqa: E402
from run import session  # noqa: E402
from v2 import details, facts  # noqa: E402
OUT = ROOT / "lab_out"; OUT.mkdir(exist_ok=True)
resolved = json.loads((ROOT / "data/resolved.json").read_text())
CO = {c["id"]: c for c in csv.DictReader(open(ROOT / "data/companies.csv", encoding="utf-8"))}
SENS = re.compile(r"sponsor|\bvisas?\b|citizen|clearance|\bOPT\b|\bCPT\b|green card|permanent resident|[Uu]\.?[Ss]\.? person|ITAR|[Ee]xport|immigration|work authoriz|authorized to work|eligible to work|public trust|graduat|[Ss]tart date|start(ing|s)? (in|on)|returning to|enrolled|deadline|applications? (close|due|accepted)|class of 20")
REQ = re.compile(r"\byears?\b|experience|degree|bachelor|proficien|knowledge of|ability to|familiar|certif|required|must\b|skills?", re.I)
items = json.load(gzip.open(ROOT / "lab/items4.json.gz")); groups = defaultdict(list)
for it in items:
    d = detect(it["url"]); cfg = resolved.get(it["cid"]) or {}
    it["cfg"] = d[0] if d and d[0]["adapter"] in ("greenhouse", "lever", "ashby", "smartrecruiters", "workday", "oracle") else cfg if cfg.get("adapter") == it["system"].replace("+page", "") and it["system"] != "board" else {}
    groups[json.dumps(it["cfg"], sort_keys=True) if it["cfg"] else urlparse(it["url"]).netloc].append(it)
class Cached:
    def __init__(self): self.s = session(); self.c = {}
    def get(self, u, **k):
        if u not in self.c: self.c[u] = self.s.get(u, **k)
        return self.c[u]
def work(g):
    s, out, ref = Cached(), [], 0
    for it in g:
        if ref >= 2: out.append(dict(i=it["i"], status="unreadable", note="skipped after refusals")); continue
        r = details.read(s, it["url"], it["cfg"]); ref += (r["note"] or "").startswith("unreadable")
        S = facts.sentences(r["text"])
        pay = re.search(r"\$\s?\d[\d,.]*(?:k|K)?\s*(?:-|–|—|to)\s*\$?\s?\d[\d,.]*(?:k|K)?(?: ?(?:per|an|/) ?(?:hour|year|hr))?", r["text"])
        out.append(dict(i=it["i"], status=r["status"], note=r["note"], locations=r["locations"][:12], remote=r["remote"], req_id=r["req_id"], posted=str(r["posted"] or "")[:25], chars=len(r["text"]), facts=facts.extract(r["text"]), work_type=facts.work_type(r["text"]),
                        sentences=[x[:420] for x in S if SENS.search(x)][:18], reqs=[x[:260] for x in S if REQ.search(x) and len(x) < 400][:16], pay=pay.group(0) if pay else None))
        time.sleep(0.6)
    return out
with ThreadPoolExecutor(8) as ex: res = [o for g in ex.map(work, groups.values()) for o in g]
json.dump(res, gzip.open(OUT / "details4.json.gz", "wt")); print("details", len(res), sum(r["status"] == "open" for r in res))

IT = re.compile(r"help-?desk|service-?desk|desktop|it-support|technical-support|support-(specialist|analyst|engineer|technician)|-analyst|information-tech|cyber|systems-|network|data-|intern|graduate|rotation|technology", re.I)
def probe(cid):
    c = CO[cid]; u = c["url"]; row = {"cid": cid, "company": c["company"], "priority": c["priority"], "url": u}
    host = urlparse(u).netloc
    if "myworkdayjobs" in host: return dict(row, result="career page is Workday itself")
    s = session()
    try:
        r = s.get(u, timeout=20); row["status"] = r.status_code
        if r.status_code in (403, 429): return dict(row, result="refused")
        t = r.text; D = [d for d in detect(t + " " + r.url) if d["adapter"] != "workday"]; ph = detect_phenom(t, r.url)
        row.update(final=r.url, other_systems=[d["adapter"] for d in D][:4] + (["phenom"] if ph else []), cfg=(D[:1] or [ph])[0], vendor=[v for v in ("phenom", "radancy", "tmpwebeng", "talentbrew", "jibe", "symphonytalent", "paradox", "attrax", "clinch", "happydance", "avature", "successfactors", "eightfold", "icims") if v in t.lower()])
        base = f"{urlparse(r.url).scheme}://{urlparse(r.url).netloc}"; time.sleep(0.5)
        rb = s.get(base + "/robots.txt", timeout=15); maps = re.findall(r"(?im)^sitemap:\s*(\S+)", rb.text) if rb.ok else []
        jobs = set(); q = (maps or [base + "/sitemap.xml"])[:3]; n = 0
        while q and n < 5:
            m = q.pop(0); n += 1; time.sleep(0.5); x = s.get(m, timeout=25)
            if not x.ok or m.endswith(".gz"): continue
            L = re.findall(r"<loc>\s*(.*?)\s*</loc>", x.text)
            q += [l for l in L if l.endswith(".xml") and re.search(r"job|req|posting|career", l, re.I)][:3]
            jobs |= {l for l in L if re.search(r"/(job|jobs|job-detail|requisition|position)s?/[^/]*[\w-]{6,}", l)}
        row.update(sitemaps=maps[:3], sitemap_jobs=len(jobs), it_jobs=sorted(j for j in jobs if IT.search(j))[:400], result="ok")
    except Exception as e: row["result"] = f"{type(e).__name__}: {str(e)[:80]}"
    return row
P = [k for k, v in resolved.items() if v.get("adapter") == "workday" and k in CO]
with ThreadPoolExecutor(8) as ex: pr = list(ex.map(probe, P))
json.dump(pr, gzip.open(OUT / "alt.json.gz", "wt")); print("alt", len(pr), sum((r.get("sitemap_jobs") or 0) > 0 for r in pr), sum(bool(r.get("other_systems")) for r in pr))
