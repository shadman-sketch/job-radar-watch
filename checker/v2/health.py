"""Makes a v2 problem impossible to miss without ever stopping the normal results.
guarded_write()  runs v2 into a temporary folder, checks it, and only then puts the files in place. Always writes results/v2/status.json.
python checker/v2/health.py   the last step of the daily workflow, after the normal results are saved. While v2 is off it does nothing. While
v2 is on it fails the run (red run, GitHub's own failure email) when v2 failed, did not run, or its result looks wrong."""
import json
import os
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

MODES = ("v1", "shadow", "v2")
FILES = ("active.json", "verification_queue.json", "summary.json", "sources.json", "memory.json", "ledger.jsonl.gz")
SWAP = ("open_now.json", "latest.json")  # replaced when mode is v2; the old ones stay as *_v1.json


def _read(p):
    try: return json.loads(Path(p).read_text())
    except (OSError, ValueError): return {}


def sanity(summary, sources, read, before):
    """Reasons not to trust a v2 result that finished without an error."""
    why, n = [], summary["listings"]; b = before.get("last_good") or {}
    if n != read: why.append(f"{read} listings were read but {n} were accounted for")
    if not n: why.append("no listings at all")
    if sum(summary["by_state"].values()) != n: why.append("states do not add up to the listings")
    ok = summary["source_states"].get("read", 0)
    if b.get("sources_read") and ok < 0.6 * b["sources_read"]: why.append(f"only {ok} sources were read, against {b['sources_read']} in the last good run")
    if b.get("in_scope", 0) >= 50 and summary["all_open_in_scope"] < 0.4 * b["in_scope"]: why.append(f"only {summary['all_open_in_scope']} jobs in scope, against {b['in_scope']} in the last good run")
    return why


def announce(ok, text):
    print(("Discovery v2: " if ok else "DISCOVERY V2 FAILED: ") + text)
    if os.environ.get("GITHUB_ACTIONS") and not ok: print("::error title=Discovery v2 failed::" + text.replace("\n", " ")[:800])
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f: f.write(("- Discovery v2: " if ok else "## Discovery v2 FAILED\n\nThe normal results were kept.\n\n- ") + text + "\n")


def guarded_write(res_dir, results, companies, today, stamp, parse_date, mode, problems=()):
    out = Path(res_dir) / "v2"; out.mkdir(parents=True, exist_ok=True); before = _read(out / "status.json")
    st = {"run_at": stamp, "date": today, "mode": mode, "ok": False, "stage": "start", "error": None, "problems": list(problems), "last_good": before.get("last_good"), "failures_in_a_row": before.get("failures_in_a_row", 0) + 1,
          "note": "When ok is false, the other files in this folder are from last_good, not from this run."}
    tmp = Path(tempfile.mkdtemp())
    try:
        if mode not in MODES: raise ValueError(f"discovery_mode is {mode!r}; allowed: {', '.join(MODES)}")
        from .guard import check_file, private_terms
        from .output import write
        st["stage"] = "build"
        (tmp / "v2").mkdir()
        if (out / "memory.json").exists(): shutil.copy(out / "memory.json", tmp / "v2/memory.json")
        for f in SWAP:
            if (Path(res_dir) / f).exists(): shutil.copy(Path(res_dir) / f, tmp / f)
        active, verify, n = write(tmp, results, companies, today, stamp, parse_date, mode)
        st["stage"] = "check"
        S, src = _read(tmp / "v2/summary.json"), _read(tmp / "v2/sources.json")
        st["problems"] += sanity(S, src, sum(len(j or []) for _, j, _ in results.values()), before)
        st["stage"] = "privacy check"; import gzip
        terms = private_terms(); bad = []
        for f in FILES[:-1]: bad += check_file(f, json.loads((tmp / "v2" / f).read_text()), terms)
        bad += check_file("ledger", [json.loads(l) for l in gzip.open(tmp / "v2/ledger.jsonl.gz", "rt")], terms)
        if mode == "v2":
            for f in SWAP: bad += check_file(f, json.loads((tmp / f).read_text()), terms)
        if bad: raise ValueError("private or unexpected content, nothing was published: " + "; ".join(f"{a} ({b})" for a, b in bad[:6]))
        if st["problems"]: raise ValueError("; ".join(st["problems"]))
        st["stage"] = "publish"
        for f in FILES: shutil.move(str(tmp / "v2" / f), str(out / f))
        if mode == "v2":  # last, so that a problem above always leaves the normal list in place
            for f in SWAP:
                for g in (f.replace(".json", "_v1.json"), f): shutil.move(str(tmp / g), str(Path(res_dir) / g))
        st.update(ok=True, stage="done", failures_in_a_row=0, last_good={"run_at": stamp, "listings": n, "active": active, "to_verify": verify, "sources_read": S["source_states"].get("read", 0), "in_scope": S["all_open_in_scope"]})
        announce(True, f"{mode}: {active} active, {verify} to verify, {n} listings accounted for")
    except Exception as e:  # noqa: BLE001
        st["error"] = f"{type(e).__name__}: {e}"[:600]; st["where"] = [f"{Path(x.filename).name}:{x.lineno}" for x in traceback.extract_tb(e.__traceback__)][-3:]
        announce(False, f"{mode}, stage '{st['stage']}': {st['error']}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    (out / "status.json").write_text(json.dumps(st, indent=1))
    return st["ok"]


def gate(root):
    """0 = fine or switched off. 1 = v2 is on and needs attention."""
    s = _read(Path(root) / "data/settings.json"); mode = s.get("discovery_mode", "v1"); res = Path(root) / "results"
    if mode == "v1" and not s.get("reader_fixes"): print("Discovery v2 is off."); return 0
    problem = _read(res / "reader_problem.json").get("error")
    if mode == "v1": why = problem
    else:
        st, run = _read(res / "v2/status.json"), _read(res / "status.json")
        newest = max((f.stem for f in (res / "history").glob("*.json")), default="")
        why = "no status file: v2 did not run" if not st else st["error"] or "failed" if not st["ok"] else "the status file is from an earlier run: v2 did not run this time" if newest and st["run_at"][:19].replace(":", "") != newest.replace(":", "") else None if run else "the normal results are missing"
        why = why or problem
    if not why: print(f"Discovery v2 ({mode}) is healthy."); return 0
    announce(False, f"{mode}: {why}"); return 1


if __name__ == "__main__":
    sys.exit(gate(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]))
