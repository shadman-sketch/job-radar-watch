"""Production integration, kept apart from the shadow runs. It takes the real steps out of .github/workflows/daily.yml and runs them, in order,
in a clone of this repository with a throwaway local 'GitHub' to push to. Only the network is replaced (tests/replay.py). For each case it
checks what production would have saved, whether the run would be red or green, and what the old feeds look like afterwards.
Usage: test_integration.py <base checkout>"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

HEAD = Path(__file__).resolve().parents[1]; BASE = Path(sys.argv[1]).resolve(); T = Path(tempfile.mkdtemp()); F = []
FEEDS = ("results/latest.json", "results/open_now.json", "results/seen.json", "results/status.json", "results/summary.md", "data/resolved.json")
# fields the dashboard's morning update reads from every job in latest.json
NEEDED = ("company_id", "company", "priority", "sector", "title", "location", "location_kind", "remote", "url", "posted", "baseline", "system", "role_band", "req_id", "canonical_url", "first_seen", "last_verified")


def ok(n, c): print("PASS" if c else "FAIL", n, flush=True); F.append(n) if not c else None
def sh(cmd, cwd, env=None, check=True):
    r = subprocess.run(cmd, cwd=cwd, env=env, shell=isinstance(cmd, str), executable="/bin/bash" if isinstance(cmd, str) else None, capture_output=True, text=True)
    if check and r.returncode: raise SystemExit(f"{cmd}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    return r


BIN = T / "bin"; BIN.mkdir()   # 'python checker/run.py' becomes the offline replay of the same file; everything else is the real thing
(BIN / "python").write_text(f"""#!/bin/bash
case "$1" in
  checker/run.py) exec {sys.executable} {HEAD}/tests/replay.py "$PWD" keep ;;
  checker/discover.py) echo "discover: skipped offline"; exit 0 ;;
  *) exec {sys.executable} "$@" ;;
esac
"""); (BIN / "python").chmod(0o755)


def site(src, name, settings=None, edit=None):
    """A clone of src, with its own remote."""
    seed, remote, work = T / f"{name}-seed", T / f"{name}.git", T / name
    shutil.copytree(src, seed, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    if settings is not None:
        p = seed / "data/settings.json"; s = json.loads(p.read_text()); s.update(settings); p.write_text(json.dumps(s))
    if edit: edit(seed)
    ident = ["-c", "user.name=t", "-c", "user.email=t@users.noreply.github.com"]
    sh(["git", "init", "-q", "-b", "main"], seed); sh(["git", "add", "-A"], seed); sh(["git", *ident, "commit", "-qm", "start"], seed)
    sh(["git", "clone", "-q", "--bare", str(seed), str(remote)], T); sh(["git", "clone", "-q", str(remote), str(work)], T)
    return work, remote


def run(work, during=None):
    """Runs the job's shell steps the way Actions does: stop at the first failure. Returns (green, output, saved)."""
    job = yaml.safe_load((work / ".github/workflows/daily.yml").read_text())["jobs"]["check"]; env = dict(os.environ, PATH=f"{BIN}:{os.environ['PATH']}", GITHUB_ACTIONS="true", GITHUB_STEP_SUMMARY=str(T / "summary.txt"))
    log, saved = "", False
    for st in job["steps"]:
        if "run" not in st or st.get("name") == "Install": continue
        if st["name"] == "Save results" and during: during()
        r = sh(re.sub(r"\$\{\{.*?\}\}", "", st["run"]), work, env, check=False); log += r.stdout + r.stderr
        if r.returncode: return False, log, saved
        saved = saved or st["name"] == "Save results"
    return True, log, saved


def pushed(remote): d = Path(tempfile.mkdtemp(dir=T)); sh(["git", "clone", "-q", str(remote), str(d / "x")], T); return d / "x"
def same(a, b): return [f for f in FEEDS if (a / f).read_bytes() != (b / f).read_bytes()]
def status(d): return json.loads((d / "results/v2/status.json").read_text())


w, r = site(BASE, "today"); green, _, saved = run(w); today = pushed(r); ok("reference: today's production version runs, saves and is green", green and saved)
w, r = site(HEAD, "off"); green, log, saved = run(w); off = pushed(r)
ok("off: green, saved, and every production feed is identical to today's version", green and saved and not same(today, off)); ok("off: nothing from v2 is saved", not (off / "results/v2").exists())
w, r = site(HEAD, "shadow", {"discovery_mode": "shadow"}); green, log, saved = run(w); d = pushed(r)
ok("shadow: green, production feeds identical", green and saved and not same(today, d)); ok("shadow: v2 files are saved with ok = true", status(d)["ok"] and (d / "results/v2/active.json").exists())
ok("shadow: the full listing file stays out of the repository", not (d / "results/v2/ledger.jsonl.gz").exists())
w2, r2 = site(HEAD, "race", {"discovery_mode": "shadow"})
def other():
    o = pushed(r2); (o / "note.txt").write_text("x"); sh("git add -A && git -c user.name=t -c user.email=t@users.noreply.github.com commit -qm other && git push -q", o)
green, _, saved = run(w2, other); d2 = pushed(r2); ok("shadow: another commit landing meanwhile is kept and the results still save", green and (d2 / "note.txt").exists() and not same(today, d2))

w, r = site(HEAD, "v2on", {"discovery_mode": "v2"}); green, _, saved = run(w); d = pushed(r); L = json.loads((d / "results/latest.json").read_text())
ok("v2 on: green and saved", green and saved and status(d)["ok"]); ok("v2 on: the old list is kept as latest_v1.json", (d / "results/latest_v1.json").read_bytes() == (today / "results/latest.json").read_bytes())
ok("v2 on: the other production feeds are unchanged", set(same(today, d)) == {"results/latest.json", "results/open_now.json"})
O, O1 = json.loads((d / "results/open_now.json").read_text()), json.loads((today / "results/open_now.json").read_text()); ou = {j["url"] for j in O["jobs"]}
ok("v2 on: the old open list is kept as open_now_v1.json", (d / "results/open_now_v1.json").read_bytes() == (today / "results/open_now.json").read_bytes())
ok("v2 on: nothing disappears from the open list", O["jobs"][:len(O1["jobs"])] == O1["jobs"] and O["count"] == len(O["jobs"]))
ok("v2 on: the dashboard would not close a job v2 just listed", all(j["url"] in ou for j in L["jobs"] + json.loads((d / "results/v2/verification_queue.json").read_text())["jobs"])); ok("v2 on: every job has all fields the dashboard reads", L["jobs"] and all(k in j for j in L["jobs"] for k in NEEDED))
ok("v2 on: count matches, and every place type is one the dashboard knows or 'relocation'", L["count"] == len(L["jobs"]) and {j["location_kind"] for j in L["jobs"]} <= {"dfw", "remote", "tx_metro", "texas", "unknown", "relocation"})
sh("git pull -q", w); s = json.loads((w / "data/settings.json").read_text()); s.pop("discovery_mode"); (w / "data/settings.json").write_text(json.dumps(s, indent=1)); sh("git add -A && git -c user.name=t -c user.email=t@users.noreply.github.com commit -qm off && git push -q", w)
green, _, _ = run(w); back = pushed(r); twice, tr = site(BASE, "twice"); run(twice); sh("git pull -q", twice); run(twice); two = pushed(tr)
ok("switching back off: the next run gives exactly the feeds production would have had", green and not [f for f in same(two, back)])

def boom(path, code):
    def e(seed): p = seed / path; p.write_text(p.read_text() + "\n" + code + "\n")
    return e
CASES = [
    ("v2 crashes while building", {"discovery_mode": "shadow"}, boom("checker/v2/pipeline.py", "def process(*a, **k): raise KeyError('test fault')"), "test fault"),
    ("v2 cannot be loaded", {"discovery_mode": "shadow"}, boom("checker/v2/geo.py", "raise ImportError('test fault')"), "test fault"),
    ("the failure reporter itself cannot be loaded", {"discovery_mode": "shadow"}, boom("checker/v2/health.py", "raise ImportError('test fault')"), "test fault"),
    ("v2 crashes after it is switched on for real", {"discovery_mode": "v2"}, boom("checker/v2/pipeline.py", "def process(*a, **k): raise KeyError('test fault')"), "test fault"),
    ("v2 loses listings", {"discovery_mode": "shadow"}, boom("checker/v2/pipeline.py", "_p = process\ndef process(*a, **k):\n    r, s = _p(*a, **k); return r[:-5], s"), "accounted for"),
    ("a private field gets into the output", {"discovery_mode": "v2"}, boom("checker/v2/output.py", "_a = as_latest\ndef as_latest(r): return dict(_a(r), resume_fit='x')"), "resume_fit"),
    ("the mode is misspelled", {"discovery_mode": "Shadow"}, None, "allowed"),
    ("the corrected readers cannot be loaded", {"reader_fixes": True}, boom("checker/v2/readers.py", "raise ImportError('test fault')"), "readers"),
]
for i, (name, sett, edit, word) in enumerate(CASES):
    w, r = site(HEAD, f"fault{i}", sett, edit); green, log, saved = run(w); d = pushed(r)
    ok(f"fault, {name}: the run is red and names the problem", not green and "FAILED" in log + "" and word in log or not green and word in log); ok(f"fault, {name}: the normal results were saved first and are identical", saved and not same(today, d))
    if i == 5: ok("fault, private field: nothing from v2 was published", not (d / "results/v2/active.json").exists())
# a failure after a good run: the good files stay, but are marked as old, and the next good run clears it
w, r = site(HEAD, "recover", {"discovery_mode": "shadow"}); run(w); good = (w / "results/v2/active.json").read_bytes(); p = w / "checker/v2/pipeline.py"; src = p.read_text()
p.write_text(src + "\ndef process(*a, **k): raise KeyError('test fault')\n"); sh("git add -A && git -c user.name=t -c user.email=t@users.noreply.github.com commit -qm fault && git push -q", w); green, _, _ = run(w); st = status(w)
ok("failure after a good run: red, the last good files are kept and the status says they are old", not green and (w / "results/v2/active.json").read_bytes() == good and not st["ok"] and st["last_good"] and st["failures_in_a_row"] == 1)
p.write_text(src); sh("git add -A && git -c user.name=t -c user.email=t@users.noreply.github.com commit -qm fixed && git push -q", w); green, _, _ = run(w); ok("the next good run is green again and clears the count", green and status(w)["ok"] and status(w)["failures_in_a_row"] == 0)
shutil.rmtree(T, ignore_errors=True); print("ALL PASSED" if not F else f"{len(F)} FAILED"); sys.exit(bool(F))
