"""Isolated test: Workday employers that refuse the shared address, read instead through the public job sitemap or public search page of
their OWN career site. One employer at a time, a pause between requests, at most 45 postings each, stop at the first refusals."""
import gzip, json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlparse
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "checker"))
from run import session  # noqa: E402
from v2 import details, facts  # noqa: E402
from v2.geo import parse  # noqa: E402
from v2.readers import phenom  # noqa: E402
from v2.titles import classify  # noqa: E402
src = (ROOT / "lab/open4.py").read_text(); exec(src[src.index("SENS ="):src.index("items =")])
OUT = ROOT / "lab_out"; OUT.mkdir(exist_ok=True)
A = json.load(open(ROOT / "lab/alt_in.json"))
def slug(u):
    parts = [p for p in unquote(urlparse(u).path).split("/") if p]
    c = [p.replace("-", " ") for p in parts if re.search(r"[a-z]", p, re.I) and "-" in p]
    return max(c, key=len) if c else ""
DFW = re.compile(r"dallas|irving|plano|fort-worth|arlington|frisco|richardson|westlake|southlake|addison|carrollton|lewisville|remote|austin|houston|san-antonio", re.I)
def one(a):
    s = session(); row = dict(cid=a["cid"], company=a["company"], priority=a["priority"]); jobs = []; ref = 0
    try:
        if a.get("phenom"):
            L = phenom(s, a["phenom"]); row.update(route="own site search (Phenom)", listed=len(L)); C = []
            for j in L:
                c = classify(j["title"] or ""); g = parse(j["location"], j["remote"], j["title"], j["url"])
                if c["decision"] == "accept" and g["tier"] not in ("non_us", "other_us") or c["decision"] == "review" and c["early_career"] and g["tier"] not in ("non_us", "other_us"): C.append((j["url"], j["title"], j["location"], j["remote"], j["posted"]))
        else:
            base = f"{urlparse(a['final']).scheme}://{urlparse(a['final']).netloc}"; q = (a["maps"] or [base + "/sitemap.xml"])[:3]; U = set(); n = 0
            while q and n < 8:
                m = q.pop(0); n += 1; time.sleep(0.5); x = s.get(m, timeout=30)
                if not x.ok or m.endswith(".gz"): continue
                L = re.findall(r"<loc>\s*(.*?)\s*</loc>", x.text); q += [l for l in L if l.endswith(".xml") and re.search(r"job|req|posting|career", l, re.I)][:5]
                U |= {l for l in L if re.search(r"/(job|jobs|job-detail|requisition|position)s?/", l)}
            row.update(route="own site sitemap", listed=len(U)); C = []
            for u in U:
                t = slug(u); c = classify(t)
                if c["decision"] == "accept" or (c["decision"] == "review" and c["early_career"]): C.append((u, t, None, None, None))
            C.sort(key=lambda x: (not DFW.search(x[0]), not re.search("2027|graduat|rotation", x[0], re.I)))
        row["title_matches"] = len(C)
        for u, t, l, rm, p in C[:45]:
            if ref >= 2: break
            time.sleep(0.6); r = details.read(s, u, {}); ref += (r["note"] or "").startswith("unreadable"); S = facts.sentences(r["text"])
            jobs.append(dict(cid=a["cid"], company=a["company"], url=u, title=t, listed_location=l, status=r["status"], note=r["note"], locations=r["locations"][:10] or ([l] if l else []), remote=r["remote"] or rm, posted=str(r["posted"] or p or "")[:25], chars=len(r["text"]), facts=facts.extract(r["text"]),
                             sentences=[x[:420] for x in S if SENS.search(x)][:18], reqs=[x[:260] for x in S if REQ.search(x) and len(x) < 400][:14]))
        row["result"] = "ok"
    except Exception as e: row["result"] = f"{type(e).__name__}: {str(e)[:100]}"
    return row, jobs
with ThreadPoolExecutor(8) as ex: R = list(ex.map(one, A))
json.dump({"employers": [r for r, _ in R], "jobs": [j for _, js in R for j in js]}, gzip.open(OUT / "alt6.json.gz", "wt"))
print("employers", len(R), "opened", sum(len(j) for _, j in R))
