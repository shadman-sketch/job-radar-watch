"""Write the v2 results. Called by run.py only when data/settings.json has discovery_mode "shadow" or "v2".
shadow  writes results/v2/ and leaves every existing file alone
v2      also makes results/latest.json the v2 list, in the same shape the dashboard already reads (old list kept as results/latest_v1.json)"""
import gzip
import json
from collections import Counter
from datetime import date, timedelta

from . import pipeline as P

KIND = {"primary": "dfw", "secondary": "tx_metro", "relocation": "relocation", "remote_us": "remote", "verify": "unknown"}
WINDOW_DAYS = 14   # how long a newly FOUND job stays in the new list; the posting date never hides a job


def as_latest(r):
    return {"company_id": r["company_id"], "company": r["company"], "board": r.get("board"), "priority": r.get("priority"), "sector": r.get("sector"), "title": r["title"], "location": r["location"], "location_kind": KIND[r["geo_tier"]],
            "remote": r["work_mode"] == "remote", "url": r["url"], "posted": r["posted"], "baseline": False, "system": r["system"], "role_band": {"primary": "core", "early_career": "core"}.get(r["group"], "adjacent"),
            "req_id": r["req_id"], "canonical_url": r["canonical_url"], "first_seen": r["first_seen"], "last_verified": r["last_verified"],
            # new fields
            "state": r["state"], "reason_code": r["reason_code"], "reason": r["reason"], "family": r["family"], "early_career": r["early_career"], "work_mode": r["work_mode"], "places": r["places"],
            "remote_restricted_to": r["remote_restricted_to"], "freshness": r["freshness"], "possible_duplicate_of": r.get("possible_duplicate_of")}


OPEN = ("company", "board", "priority", "title", "role_band", "location", "location_kind", "url", "canonical_url", "req_id", "posted", "first_seen", "last_verified", "system")


def as_open(r):
    r = as_latest({"first_seen": None, "last_verified": None, **r}); return {k: r[k] for k in OPEN}  # duplicates have no dates of their own


def merge_open(old, records):
    """The dashboard closes a saved job that is missing from open_now.json. Once v2 supplies new jobs, that list must hold everything v2 saw
    in scope too, duplicates and unverified ones included. Nothing the current rules list is removed."""
    seen = {j["url"] for j in old["jobs"]}; jobs = list(old["jobs"])
    for r in records:
        if r["state"] in (P.ACTIVE, P.VERIFY, P.DUP) and r["url"] and r["url"] not in seen: seen.add(r["url"]); jobs.append(as_open(r))
    return dict(old, count=len(jobs), jobs=jobs)


def write(res_dir, results, companies, today, stamp, parse_date, mode):
    out = res_dir / "v2"; out.mkdir(parents=True, exist_ok=True)
    mem_path = out / "memory.json"
    memory = json.loads(mem_path.read_text()) if mem_path.exists() else {}
    records, sources = P.process(results, companies, today, parse_date)
    for r in records: r["sector"] = companies.get(r["company_id"], {}).get("sector")
    fresh, gone = P.update_memory(memory, records, sources, today)
    keep = sorted((r for r in records if r["state"] in (P.ACTIVE, P.VERIFY)), key=P.sort_key)
    since = (date.fromisoformat(today) - timedelta(days=WINDOW_DAYS)).isoformat()
    recent = [r for r in keep if r["first_seen"] >= since]
    active = [as_latest(r) for r in recent if r["state"] == P.ACTIVE]
    verify = [as_latest(r) for r in recent if r["state"] == P.VERIFY]
    head = {"run_at": stamp, "date": today, "mode": mode}

    def dump(name, obj): (out / name).write_text(json.dumps(obj, separators=(",", ":")))
    dump("active.json", dict(head, count=len(active), jobs=active))
    dump("verification_queue.json", dict(head, count=len(verify), by_reason=dict(Counter(r["reason_code"] for r in verify)), jobs=verify, no_longer_listed=gone))
    dump("summary.json", dict(head, **P.ledger_counts(records), new_this_run=len(fresh), all_open_in_scope=len(keep), source_states=dict(Counter(s["state"] for s in sources.values()))))
    dump("sources.json", dict(head, sources=sources))
    mem_path.write_text(json.dumps(memory))
    # one line for every listing read, with its disposition: kept as a run attachment, not in the repository
    with gzip.open(out / "ledger.jsonl.gz", "wt", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps({k: r.get(k) for k in ("company_id", "title", "location", "url", "req_id", "state", "reason_code", "reason", "duplicate_of", "system", "posted")}) + "\n")
    if mode == "v2":
        latest = res_dir / "latest.json"
        if latest.exists(): (res_dir / "latest_v1.json").write_text(latest.read_text())
        latest.write_text(json.dumps(dict(head, count=len(active), verification_queue=len(verify), jobs=active), indent=1))
        opened = res_dir / "open_now.json"
        if opened.exists():
            old = json.loads(opened.read_text()); (res_dir / "open_now_v1.json").write_text(opened.read_text()); opened.write_text(json.dumps(merge_open(old, records), indent=1))
    return len(active), len(verify), len(records)
