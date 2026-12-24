"""Proves that discovery v2 is off by default and changes nothing. Usage: test_default_off.py <base checkout> [<this checkout>]
Every file the runner writes must be byte-for-byte the same as with the base version: once with the settings as committed and once in
shadow mode (where only results/v2/ may be new)."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
base, head = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE
FAIL = []


def ok(name, cond):
    print("PASS" if cond else "FAIL", name)
    if not cond: FAIL.append(name)


def results(src, mode, tmp):
    d = Path(tmp) / f"{src.name}-{mode}-{len(list(Path(tmp).iterdir()))}"
    shutil.copytree(src, d, ignore=shutil.ignore_patterns(".git", "__pycache__", "node_modules"))
    r = subprocess.run([sys.executable, str(HERE / "tests/replay.py"), str(d), mode], capture_output=True, text=True)
    if r.returncode: print(r.stdout[-1500:], r.stderr[-3000:]); raise SystemExit("replay failed")
    return {str(p.relative_to(d / "results")): p.read_bytes() for p in (d / "results").rglob("*") if p.is_file()}


with tempfile.TemporaryDirectory() as t:
    s = json.loads((head / "data/settings.json").read_text())
    ok("settings: discovery_mode is absent or v1", s.get("discovery_mode", "v1") == "v1")
    ok("settings: reader_fixes is absent or false", not s.get("reader_fixes"))
    ok("settings file is the same as in the base version", (head / "data/settings.json").read_bytes() == (base / "data/settings.json").read_bytes())
    old, new, shadow = results(base, "keep", t), results(head, "keep", t), results(head, "shadow", t)
    ok(f"replay produced jobs ({len(json.loads(old['latest.json'])['jobs'])} in latest.json)", json.loads(old["latest.json"])["jobs"])
    ok("default settings: same set of result files", set(old) == set(new))
    ok("default settings: every result file is byte-for-byte identical", old == new)
    ok("shadow: every existing result file is byte-for-byte identical", all(shadow.get(k) == v for k, v in old.items()))
    ok("shadow: only results/v2/ is new", set(shadow) - set(old) and all(k.replace("\\", "/").startswith("v2/") for k in set(shadow) - set(old)))
print("ALL PASSED" if not FAIL else f"{len(FAIL)} FAILED")
sys.exit(bool(FAIL))
