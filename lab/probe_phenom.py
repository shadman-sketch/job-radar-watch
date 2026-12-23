"""Isolated test only: a small sample of sites, to see why the Phenom reader returns zero jobs."""
import json, re, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checker"))
from run import session  # noqa: E402
from adapters import phenom  # noqa: E402
res = json.loads((ROOT / "data/resolved.json").read_text()); rows = []
sites = [(k, v) for k, v in res.items() if v["adapter"] == "phenom"]
for cid, cfg in sites[:16]:
    s = session(); base = cfg["base"].rstrip("/"); row = {"cid": cid, "base": base}
    try:
        r = s.get(base + "/search-results?keywords=support", timeout=25); t = r.text
        row.update(status=r.status_code, final=r.url, size=len(t), has_ddo="phApp.ddo" in t, has_eager='"eagerLoadRefineSearch"' in t, title=(re.search(r"<title>(.*?)</title>", t, re.S) or [0, ""])[1][:80].strip())
        i = t.find('"eagerLoadRefineSearch"')
        if i > 0:
            k = t.index("{", i)
            d, _ = json.JSONDecoder().raw_decode(t[k:])
            row.update(total=d.get("totalHits"), parsed=len((d.get("data") or {}).get("jobs") or []), keys=list(d)[:8])
        row["scripts"] = re.findall(r'"(?:widgetApiEndpoint|refNum|siteType|locale)"\s*:\s*"([^"]+)"', t)[:5]
    except Exception as e: row["error"] = f"{type(e).__name__}: {str(e)[:120]}"
    try: row["current_reader"] = len(phenom(session(), cfg))
    except Exception as e: row["current_reader"] = f"{type(e).__name__}"
    rows.append(row); time.sleep(1)
(ROOT / "lab_out").mkdir(exist_ok=True); (ROOT / "lab_out/phenom_probe.json").write_text(json.dumps(rows, indent=1))
