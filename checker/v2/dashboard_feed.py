"""Decides what the dashboard's morning update may take from this repository. It prints JSON and changes nothing.
    python3 checker/v2/dashboard_feed.py --saved saved.json [--applied applied.json] [--results results] [--today YYYY-MM-DD] [--limit 40]
saved.json and applied.json stay on the reader's machine: [{"id","company","url","reqId","closed","lastVerified"}] and
[{"company","title"}] (title may be missing). Never commit them.

1. HEALTH      the v2 list is used only when its own status file says that same run was good. Otherwise the normal list is used.
2. PLACES      dfw, remote, tx_metro and relocation are accepted. texas and unknown need the place confirmed first.
3. ORDER       graduate and early-career jobs first, then employer priority, then place.
4. NO CLOSING  a job that is missing from a run is never closed here, whatever the cause. It goes on a list of pages to open."""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from v2.pipeline import canonical  # noqa: E402
from v2.titles import classify  # noqa: E402

PLACE = {"dfw": 0, "remote": 1, "tx_metro": 2, "relocation": 3, "texas": 4, "unknown": 5}
norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())


def load(p):
    try: return json.loads(Path(p).read_text())
    except (OSError, ValueError): return None


def fresh(d, today, days=2):
    try: return 0 <= (date.fromisoformat(today) - date.fromisoformat(d)).days <= days
    except (TypeError, ValueError): return False


def usable(x): return isinstance(x, dict) and isinstance(x.get("jobs"), list) and x.get("count") == len(x["jobs"])


def choose(res, today):
    """(list to import, open list, which, reason). A v2 list needs proof of health; a shadow list is never imported."""
    res = Path(res); L, O, st = load(res / "latest.json"), load(res / "open_now.json"), load(res / "v2/status.json") or {}
    which, why = "normal", None
    if (L or {}).get("mode") == "v2":
        bad = "no v2 status file" if not st else "v2 reported a failure: " + str(st.get("error"))[:160] if not st.get("ok") else "the v2 status is from another run" if st.get("run_at") != L.get("run_at") else "the v2 list is damaged" if not usable(L) else None
        if bad: L, O, which, why = load(res / "latest_v1.json"), load(res / "open_now_v1.json") or O, "normal, v2 rejected", bad
        else: which = "v2"
    elif st.get("mode") == "v2" and not st.get("ok"): which, why = "normal, v2 failed", str(st.get("error"))[:160]
    if not usable(L): return None, O if usable(O) else None, "none", (why + "; " if why else "") + "no usable list"
    if not fresh(L.get("date"), today): return None, O if usable(O) and fresh(O.get("date"), today) else None, "none", f"the list is from {L.get('date')}"
    return L, O if usable(O) and fresh(O.get("date"), today) else None, which, why


def ident(company, req, url): return {f"{norm(company)}|{norm(str(req))}"} if req else set(), canonical(url)


def candidates(L, saved, limit, applied=()):
    ids, urls = set(), set()
    for s in saved:
        a, u = ident(s.get("company"), s.get("reqId"), s.get("url")); ids |= a; urls.add(u)
    done = {(norm(x.get("company")), norm(x.get("title"))) for x in applied if x.get("title")}; vague = {norm(x.get("company")) for x in applied if not x.get("title")}
    out, skipped = [], {"already saved": 0, "already applied": 0, "unknown place type": 0}
    for j in L["jobs"]:
        a, u = ident(j["company"], j.get("req_id"), j["url"])
        if u in urls or a & ids: skipped["already saved"] += 1; continue
        if (norm(j["company"]), norm(j["title"])) in done: skipped["already applied"] += 1; continue
        if j["location_kind"] not in PLACE: skipped["unknown place type"] += 1; continue
        urls.add(u); ids |= a
        early = j["early_career"] if "early_career" in j else bool(classify(j["title"])["early_career"])
        out.append(dict(j, early_career=early, check_earlier_application=norm(j["company"]) in vague, confirm_place=j["location_kind"] in ("texas", "unknown"), after_graduation_only=j["location_kind"] in ("relocation", "tx_metro")))
    out.sort(key=lambda j: (j["confirm_place"], not j["early_career"], str(j["priority"]) not in ("1", "2"), PLACE[j["location_kind"]], j.get("posted") is None, "".join(chr(255 - ord(c)) for c in j.get("posted") or "")))
    return out[:limit], len(out), skipped


def presence(O, S, saved):
    """Which saved jobs were seen, and which pages to open. Missing never means closed."""
    if not O: return [], [], "no fresh open list, so nothing was compared"
    seen = {canonical(j["url"]) for j in O["jobs"]}; by = {}
    for v in (S or {}).values(): by[norm(v.get("company"))] = v
    here, look = [], []
    for s in saved:
        if s.get("closed"): continue
        if canonical(s.get("url")) in seen:
            if (s.get("lastVerified") or "") < O["date"]: here.append({"id": s["id"], "lastVerified": O["date"]})
            continue
        c = by.get(norm(s.get("company")))
        if c is None or (s.get("lastVerified") or "") >= O["date"]: continue
        read = c.get("state") == "ok" and c.get("extracted") and not c.get("feed_error")
        look.append({"id": s["id"], "url": s.get("url"), "reason": "not in this run's list; open the page to see" if read else "its source was not read; nothing learned", "open_page": bool(read), "last": s.get("lastVerified") or ""})
    look.sort(key=lambda x: (not x["open_page"], x["last"]))
    return here, look, None


def closure(checks):
    """checks: [{"date","result"}] from opening the employer's own page. result: open | closed_wording | gone | unreadable.
    Closed needs the employer's words, or a missing page on two different days with no open reading since."""
    c = sorted(checks, key=lambda x: x["date"])
    last_open = max((x["date"] for x in c if x["result"] == "open"), default="")
    after = [x for x in c if x["date"] > last_open or (x["date"] == last_open and x["result"] == "closed_wording")]
    if any(x["result"] == "closed_wording" for x in after): return "closed"
    return "closed" if len({x["date"] for x in after if x["result"] == "gone"}) >= 2 else "open" if c and c[-1]["result"] == "open" else "unconfirmed"


def plan(res, saved, today, limit=40, pages=20, applied=()):
    L, O, which, why = choose(res, today); S = load(Path(res) / "status.json")
    cand, waiting, skipped = candidates(L, saved, limit, applied) if L else ([], 0, {})
    here, look, note = presence(O, S, saved)
    return {"list_used": which, "reason": why, "list_date": (L or {}).get("date"), "candidates": cand, "waiting": waiting - len(cand), "skipped": skipped, "seen": here,
            "open_these_pages": [x for x in look if x["open_page"]][:pages], "not_checked": len([x for x in look if not x["open_page"]]), "close": [], "note": note}


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--saved", required=True); a.add_argument("--applied"); a.add_argument("--results", default=str(Path(__file__).resolve().parents[2] / "results")); a.add_argument("--today", default=date.today().isoformat()); a.add_argument("--limit", type=int, default=40)
    x = a.parse_args(); print(json.dumps(plan(x.results, json.loads(Path(x.saved).read_text()), x.today, x.limit, applied=json.loads(Path(x.applied).read_text()) if x.applied else ()), indent=1))
