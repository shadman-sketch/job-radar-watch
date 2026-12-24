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
                        tech_words=len(re.findall(r"\b(help ?desk|troubleshoot\w*|ticket\w*|active directory|sql|python|tableau|power bi|servicenow|windows|linux|network\w*|api|cloud|software|hardware|saas|jira|incident\w*|technical)\b", r["text"], re.I)), work_type=facts.work_type(r["text"]), about=(re.search(r"(responsibilit|what you.ll do|you will|the role|about the role|job summary|key duties|position summary).{0,420}", r["text"], re.I | re.S) or [""])[0][:420]))
        time.sleep(0.6)
    return out


res = []
with ThreadPoolExecutor(8) as ex:
    for o in ex.map(work, groups.values()): res += o
json.dump(res, gzip.open(OUT / "details3.json.gz", "wt"))
print("details", len(res))

