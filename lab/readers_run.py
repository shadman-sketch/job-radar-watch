"""Isolated test: corrected Phenom and Oracle readers, one pass, few workers."""
import gzip, json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "checker"))
from run import session  # noqa: E402
from v2.readers import FIXED  # noqa: E402
OUT = ROOT / "lab_out"; OUT.mkdir(exist_ok=True)
T = [(k, v) for k, v in json.loads((ROOT / "data/resolved.json").read_text()).items() if v.get("adapter") in FIXED]
def one(a):
    cid, c = a
    try: return cid, c["adapter"], FIXED[c["adapter"]](session(), c), None
    except Exception as e: return cid, c["adapter"], None, f"{type(e).__name__}: {str(e)[:120]}"
with ThreadPoolExecutor(6) as ex: res = list(ex.map(one, T))
json.dump([dict(cid=c, adapter=a, error=e, jobs=j or []) for c, a, j, e in res], gzip.open(OUT / "readers.json.gz", "wt"))
print(len(res), sum(e is None for _, _, _, e in res), sum(len(j or []) for _, _, j, _ in res))
