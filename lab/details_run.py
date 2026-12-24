"""Isolated test: open the shortlisted postings once, politely (one employer at a time, a pause between requests, stop at the
first refusal), and keep facts plus short evidence sentences, not full descriptions."""
import gzip, json, re, sys, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checker"))
from adapters import detect  # noqa: E402
from run import session  # noqa: E402
from v2 import details, facts  # noqa: E402
OUT = ROOT / "lab_out"; OUT.mkdir(exist_ok=True)
resolved = json.loads((ROOT / "data/resolved.json").read_text())
items = json.load(gzip.open(ROOT / "lab/details_in.json.gz"))
SENS = re.compile(r"sponsor|visa|citizen|clearance|\bopt\b|\bcpt\b|green card|permanent resident|u\.?s\.? person|itar|export control|immigration|work authoriz|authorized to work|graduat|start date|returning to|currently enrolled", re.I)
groups = defaultdict(list)
for it in items:
    d = detect(it["url"]); cfg = resolved.get(it["cid"]) or {}
    it["cfg"] = d[0] if d and d[0]["adapter"] in ("greenhouse", "lever", "ashby", "smartrecruiters", "workday", "oracle") else cfg if cfg.get("adapter") == it["system"].replace("+page", "") and it["system"] != "board" else {}
    groups[json.dumps(it["cfg"], sort_keys=True) if it["cfg"] else re.sub(r"https?://([^/]+).*", r"\1", it["url"] or "")].append(it)


class Cached:
    def __init__(self): self.s = session(); self.c = {}
    def get(self, url, **k):
        if url not in self.c: self.c[url] = self.s.get(url, **k)
        return self.c[url]


def work(g):
    s, out, refused = Cached(), [], 0
    for n, it in enumerate(g):
        if refused >= 2: out.append(dict(i=it["i"], status="unreadable", note="skipped: employer refused earlier requests")); continue
        r = details.read(s, it["url"], it["cfg"])
        if (r["note"] or "").startswith("unreadable"): refused += 1
        f = facts.extract(r["text"])
        ev = [x[:300] for x in facts.sentences(r["text"]) if SENS.search(x)][:14]
        out.append(dict(i=it["i"], adapter=it["cfg"].get("adapter") or "page", status=r["status"], note=r["note"], locations=r["locations"][:12], remote=r["remote"], req_id=r["req_id"], posted=str(r["posted"] or "")[:25], chars=len(r["text"]), facts=f, sentences=ev,
                        tech_words=len(re.findall(r"\b(help ?desk|troubleshoot\w*|ticket\w*|active directory|sql|python|tableau|power bi|servicenow|windows|linux|network\w*|api|cloud|software|hardware|saas|jira|incident\w*|technical)\b", r["text"], re.I)), about=r["text"][:0]))
        time.sleep(0.6)
    return out


res = []
with ThreadPoolExecutor(8) as ex:
    for o in ex.map(work, groups.values()): res += o
json.dump(res, gzip.open(OUT / "details.json.gz", "wt"))
print("details", len(res))

# Phenom: the saved address ends in /us, which redirects to the /us/en home page and loses the search
ph = []
for cid, cfg in resolved.items():
    if cfg.get("adapter") != "phenom": continue
    base = cfg["base"].rstrip("/"); s = session(); row = {"cid": cid, "base": base}
    for b in ([base + "/en"] if re.search(r"/[a-z]{2}$", base) else []) + [base]:
        try:
            r = s.get(f"{b}/search-results?keywords={quote('support')}", timeout=25); i = r.text.find('"eagerLoadRefineSearch"'); row[b] = r.status_code
            if i > 0:
                o, _ = json.JSONDecoder().raw_decode(r.text, r.text.index("{", i)); jobs = (o.get("data") or {}).get("jobs") or []
                row.update(works=b, total=o.get("totalHits"), first_page=len(jobs), titles=[j.get("title") for j in jobs][:10]); break
        except Exception as e: row[b] = type(e).__name__
        time.sleep(0.5)
    ph.append(row)
json.dump(ph, open(OUT / "phenom_fix.json", "w"), indent=1); print("phenom", sum("works" in r for r in ph), len(ph))

# Workday: one search per employer, one at a time, with a pause (production sends 18 searches from 20 workers at once)
wd = []; api_hdr = {"Accept": "application/json"}
for cid, c in [(k, v) for k, v in resolved.items() if v.get("adapter") == "workday"][:120]:
    s = session()
    try:
        r = s.post(f"https://{c['host']}/wday/cxs/{c['tenant']}/{c['site']}/jobs", json={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": "IT support"}, headers=api_hdr, timeout=25)
        wd.append({"cid": cid, "status": r.status_code, "total": r.json().get("total") if r.ok else None})
    except Exception as e: wd.append({"cid": cid, "status": type(e).__name__})
    time.sleep(1.0)
json.dump(wd, open(OUT / "workday_slow.json", "w"), indent=1); print("workday", sum(r["status"] == 200 for r in wd), len(wd))
