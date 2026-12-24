# Isolated side-by-side run: the real runner in shadow mode with live reads, inside this test checkout only. main is only read.
set -x
git fetch origin main claude/discovery-v2-data
git checkout origin/main -- results data/companies.csv data/resolved.json data/boards.json
python - <<'P'
import json; p="data/settings.json"; s=json.load(open(p)); s["discovery_mode"]="shadow"; json.dump(s, open(p,"w"))
P
mkdir -p results/v2 lab_out
git show origin/claude/discovery-v2-data:shadow_memory.json > results/v2/memory.json 2>/dev/null || rm -f results/v2/memory.json
git show origin/claude/discovery-v2-data:shadow_status.json > results/v2/status.json 2>/dev/null || rm -f results/v2/status.json
cp results/seen.json /tmp/seen_before.json; cp -r results /tmp/results_before
python checker/v2/test_v2.py | tail -1
D=$(date -u +%Y%m%dT%H%MZ); python checker/run.py 2>&1 | tee /tmp/run.log; RC=${PIPESTATUS[0]}
python - "$D" "$RC" <<'P'
import json, sys, shutil, pathlib
d, rc = sys.argv[1:]; R = pathlib.Path("results"); V = R / "v2"; L = json.load(open(R/"latest.json")); S = json.load(open(R/"status.json"))
from collections import Counter
json.dump({"run": d, "exit": int(rc), "current": {"latest": L["count"], "answered": sum(x["extracted"] for x in S.values()), "sources": len(S), "listings": sum(x["jobs"] for x in S.values()), "failed": sum(x["state"]=="failed" for x in S.values()), "errors": Counter(str(x["error"])[:60] for x in S.values() if x["error"]).most_common(12), "jobs": L["jobs"]},
           "proposed": json.load(open(V/"summary.json")) if (V/"summary.json").exists() else None, "log": open("/tmp/run.log").read()[-3000:]}, open(f"lab_out/shadow_{d}.json", "w"))
for n in ("active.json", "verification_queue.json", "sources.json"): shutil.copy(V/n, f"lab_out/shadow_{d}_{n}")
shutil.copy(V/"memory.json", "lab_out/shadow_memory.json"); shutil.copy(V/"ledger.jsonl.gz", f"lab_out/shadow_{d}_ledger.jsonl.gz")
P
python checker/v2/health.py; HEALTH=$?
cp results/v2/status.json lab_out/health_$D.json; cp results/v2/status.json lab_out/shadow_status.json
echo "shadow $D: runner exit $RC, v2 health exit $HEALTH"; [ "$RC" = 0 ] && [ "$HEALTH" = 0 ] || echo "shadow $D runner=$RC health=$HEALTH" >> /tmp/lab_failed
