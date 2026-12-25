"""Isolated extra lanes, run after the side-by-side engines. Each lane is counted on its own and nothing here changes the shared read:
  readers  corrected Phenom and Oracle readers     alt  employers' own career sites     lists  public 2027 graduate lists
Then open the descriptions of priority postings that were never opened before (memory: opened.json). Every opened record keeps short
requirement sentences and facts only. Usage: lanes.py <stamp> [max_details]"""
import csv, gzip, json, re, sys, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "checker"))
from adapters import detect  # noqa: E402
from match import parse_date  # noqa: E402
from run import session  # noqa: E402
from v2 import altsites, details, facts, pipeline as P  # noqa: E402
from v2.readers import FIXED  # noqa: E402
OUT = ROOT / "lab_out"; OUT.mkdir(exist_ok=True)
STAMP = sys.argv[1]; MAX = int(sys.argv[2]) if len(sys.argv) > 2 else 450; TODAY = date.today().isoformat()
CO = {c["id"]: c for c in csv.DictReader(open(ROOT / "data/companies.csv", encoding="utf-8"))}
RES = json.loads((ROOT / "data/resolved.json").read_text()); ALT = json.loads((ROOT / "data/alt_sites.json").read_text())
src = (ROOT / "lab/open5.py").read_text(); exec(src[src.index("SENS ="):src.index("items =")])
T0 = time.time(); TIME = {}
def tick(n):
    global T0
    TIME[n] = round(time.time() - T0); T0 = time.time()
def run(fn, items, workers):
    def one(i):
        t = time.time()
        try: return i, fn(i), None, round(time.time() - t)
        except Exception as e: return i, None, f"{type(e).__name__}: {str(e)[:140]}", round(time.time() - t)
    with ThreadPoolExecutor(workers) as ex: return list(ex.map(one, items))
S, recs = {"readers": [], "alt": [], "lists": []}, []
def add(lane, cid, company, adapter, jobs, page_only=False, **k):
    for j in jobs:
        r = P.decide(j, {"adapter": adapter, "page_only": page_only}, company, TODAY, parse_date); r.update(company_id=cid, lane=lane, priority=(CO.get(cid) or {}).get("priority"), **k); recs.append(r)
for (cid, c), jobs, err, sec in run(lambda a: FIXED[a[1]["adapter"]](session(), a[1]), [(k, v) for k, v in RES.items() if v.get("adapter") in FIXED], 6):
    S["readers"].append(dict(cid=cid, company=CO.get(cid, {}).get("company"), adapter=c["adapter"], listings=len(jobs or []), error=err, seconds=sec)); add("readers", cid, CO.get(cid, {}).get("company") or cid, c["adapter"], jobs or [])
tick("readers")
for a, jobs, err, sec in run(lambda a: altsites.read(session(), a), ALT, 6):
    S["alt"].append(dict(cid=a["cid"], company=a["company"], kind=a["kind"], batch=a["batch"], listings=len(jobs or []), error=err, seconds=sec)); add("alt", a["cid"], a["company"], "phenom" if a["kind"] == "phenom" else "own site", jobs or [])
tick("alt")
G = "https://raw.githubusercontent.com/"
LISTS = [("SimplifyJobs/New-Grad-Positions", G + "SimplifyJobs/New-Grad-Positions/dev/.github/scripts/listings.json"), ("vanshb03/New-Grad-2027", G + "vanshb03/New-Grad-2027/dev/.github/scripts/listings.json")]
for (n, u), rows, err, sec in run(lambda a: session().get(a[1], timeout=60).json(), LISTS, 2):
    L = [x for x in rows or [] if x.get("active") and x.get("is_visible", True) and "go.vansh.nyc" not in x["url"]]
    S["lists"].append(dict(list=n, listings=len(L), error=err, seconds=sec))
    for x in L: add("lists", "", x["company_name"], "public list", [dict(id=x["url"], title=x["title"], location=" / ".join(x.get("locations") or []), remote=False, url=x["url"], posted=datetime.fromtimestamp(x["date_posted"], timezone.utc).date().isoformat())], list=n)
tick("lists")
recs = P.dedupe(recs)
# what the side-by-side run already has: those records are not credited to a lane
base = {}
for f in ("active", "verification_queue"):
    for j in json.load(open(OUT / f"shadow_{STAMP}_{f}.json"))["jobs"]: base[j["canonical_url"]] = j
base_req = {(P.company_key(j["company"]), j["req_id"]) for j in base.values() if j.get("req_id")}
for r in recs: r["in_shadow_run"] = r["canonical_url"] in base or bool(r["req_id"] and (P.company_key(r["company"]), r["req_id"]) in base_req)
KEEP = ("lane", "list", "company_id", "company", "priority", "title", "url", "canonical_url", "req_id", "location", "places", "geo_tier", "work_mode", "state", "reason_code", "reason", "title_decision", "family", "group", "early_career", "level", "posted", "freshness", "age_days", "system", "source_kind", "checks", "in_shadow_run")
keep = [{k: r.get(k) for k in KEEP} for r in recs if r["state"] in (P.ACTIVE, P.VERIFY)]
# descriptions: shadow active first, then lanes, then the verification queue; best places and early-career titles first
op = OUT / "opened.json"; opened = json.loads(op.read_text()) if op.exists() else {}
want = json.load(gzip.open(ROOT / "lab/priority.json.gz")) if (ROOT / "lab/priority.json.gz").exists() else []
Q, seen = [], set()
def queue(o, lane, rank):
    k = P.canonical(o["url"])
    if k in seen or k in opened: return
    seen.add(k); Q.append(dict(rank=rank, k=k, lane=lane, cid=str(o.get("company_id") or ""), company=o["company"], title=o["title"], url=o["url"], system=o.get("system") or "", posted=o.get("posted")))
for o in want: queue(o, o["lane"], (0, 0))
GEO = {"dfw": 0, "remote": 1, "tx_metro": 2, "relocation": 3, "primary": 0, "remote_us": 1, "secondary": 2, "verify": 4, "unknown": 4}
for j in base.values():
    act = j["state"] == P.ACTIVE; g = GEO.get(j["location_kind"], 4)
    queue(j, "shadow", (1 if act else 3 if g <= 2 or j["early_career"] else 4, g, not j["early_career"]))
for r in keep:
    if r["in_shadow_run"]: continue
    g = GEO.get(r["geo_tier"], 4); dfw = re.search(r"dallas|irving|plano|fort-worth|arlington|frisco|richardson|westlake|southlake|addison|carrollton|lewisville|remote|austin|houston|san-antonio|2027|graduat|rotation", r["url"], re.I)
    queue(r, r["lane"], (2 if r["title_decision"] == "accept" or r["early_career"] or g <= 2 else 4, 0 if g == 4 and dfw else g, not r["early_career"], r["title_decision"] != "accept"))
Q.sort(key=lambda q: q["rank"]); left = len(Q) - min(len(Q), MAX); groups = defaultdict(list)
for q in Q[:MAX]:
    d = detect(q["url"]); cfg = RES.get(q["cid"]) or {}
    q["cfg"] = d[0] if d and d[0]["adapter"] in ("greenhouse", "lever", "ashby", "smartrecruiters", "workday", "oracle") else cfg if q["lane"] != "alt" and cfg.get("adapter") == q["system"].replace("+page", "") and q["system"] != "board" else {}
    groups[json.dumps(q["cfg"], sort_keys=True) if q["cfg"] else urlparse(q["url"]).netloc].append(q)
class Cached:
    def __init__(self): self.s = session(); self.c = {}
    def get(self, u, **k):
        if u not in self.c: self.c[u] = self.s.get(u, **k)
        return self.c[u]
def work(g):
    s, out, ref = Cached(), [], 0
    for q in g[:60]:
        if ref >= 2: break
        r = details.read(s, q["url"], q["cfg"]); ref += (r["note"] or "").startswith("unreadable"); X = facts.sentences(r["text"])
        pay = re.search(r"\$\s?\d[\d,.]*(?:k|K)?\s*(?:-|–|—|to)\s*\$?\s?\d[\d,.]*(?:k|K)?(?: ?(?:per|an|/) ?(?:hour|year|hr))?", r["text"])
        out.append(dict({k: q[k] for k in ("k", "lane", "cid", "company", "title", "url", "system")}, status=r["status"], note=r["note"], locations=r["locations"][:12], remote=r["remote"], req_id=r["req_id"], posted=str(r["posted"] or q["posted"] or "")[:25], chars=len(r["text"]), facts=facts.extract(r["text"]), work_type=facts.work_type(r["text"]),
                        sentences=[x[:420] for x in X if SENS.search(x)][:20], reqs=[x[:260] for x in X if REQ.search(x) and len(x) < 400][:26], pay=pay.group(0) if pay else None)); time.sleep(0.6)
    return out
with ThreadPoolExecutor(10) as ex: D = [o for g in ex.map(work, groups.values()) for o in g]
tick("descriptions")
for d in D: opened[d["k"]] = [TODAY, d["status"]]
op.write_text(json.dumps(opened)); from collections import Counter
json.dump(dict(stamp=STAMP, seconds=TIME, sources=S, records=keep, all_counts={l: dict(Counter(r["state"] for r in recs if r["lane"] == l)) for l in S}, opened=len(D), left_unopened=left + len(Q[:MAX]) - len(D)), gzip.open(OUT / f"lanes_{STAMP}.json.gz", "wt"))
json.dump(D, gzip.open(OUT / f"lanes_{STAMP}_details.json.gz", "wt"))
print("lanes", TIME, {k: (len(v), sum(x["error"] is None for x in v), sum(x["listings"] for x in v)) for k, v in S.items()}, "kept", len(keep), "opened", len(D), Counter(d["status"] for d in D), "left", left)
