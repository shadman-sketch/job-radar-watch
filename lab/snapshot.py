"""Isolated test only: read every source ONCE with the unmodified production readers and save the raw listings,
so the current and proposed filters can be compared on identical input. Writes nothing under results/."""
import csv, gzip, json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checker"))
from run import fetch, pagewatch, session  # noqa: E402
from boards import fetch_board  # noqa: E402

out = ROOT / "lab_out"; out.mkdir(exist_ok=True)
companies = {c["id"]: c for c in csv.DictReader(open(ROOT / "data/companies.csv", encoding="utf-8"))}
resolved = json.loads((ROOT / "data/resolved.json").read_text())
feeds, pages, res = [], [], {}
for cid, c in companies.items():
    cfg = resolved.get(cid) or {"adapter": "pagewatch", "url": c["url"]}
    a = cfg["adapter"]
    if a == "pagewatch": pages.append((cid, cfg.get("url") or c["url"], None))
    elif a == "icims": res[cid] = ("icims", None, "not requested: known human check")
    else: feeds.append((c, cfg))
t0 = time.time()
with ThreadPoolExecutor(20) as ex:
    for c, cfg, jobs, err in ex.map(lambda a: fetch(*a), feeds):
        res[c["id"]] = (cfg["adapter"], jobs, err)
        if err: pages.append((c["id"], c["url"], None))
print("feeds", round(time.time() - t0))


def save(tag):
    sources = {k: {"adapter": a, "n": len(j or []), "error": e} for k, (a, j, e) in res.items()}
    jobs = [dict(j, cid=k, system=a) for k, (a, js, e) in res.items() for j in js or []]
    with gzip.open(out / "raw.json.gz", "wt", encoding="utf-8") as f:
        json.dump({"captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stage": tag, "sources": sources, "jobs": jobs}, f)
    print(tag, len(jobs), "listings")


save("feeds")
for cid, (jobs, err) in pagewatch(pages).items():
    p = res.get(cid)
    if p and p[2] and err is None: res[cid] = (p[0] + "+page", jobs, None)
    elif not p: res[cid] = ("pagewatch", jobs, err)
for bd in json.loads((ROOT / "data/boards.json").read_text()):
    jobs, err = fetch_board(bd); res["board:" + bd["key"]] = ("board", jobs, err)
save("complete")
