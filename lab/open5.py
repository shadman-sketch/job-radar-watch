"""Isolated test: open postings once (one employer at a time, a pause between requests, stop at refusals) and keep facts and short
requirement sentences. These links come from public 2027 job lists."""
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
items = json.load(gzip.open(ROOT / "lab/items5.json.gz")); groups = defaultdict(list)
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
json.dump(res, gzip.open(OUT / "details5.json.gz", "wt")); print("details", len(res), sum(r["status"] == "open" for r in res))

