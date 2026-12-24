"""Rules the dashboard's morning update follows when it reads this repository. Made-up employers only."""
import copy, json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checker"))
from v2.dashboard_feed import closure, plan  # noqa: E402
F, N = [], [0]
def ok(n, c): N[0] += 1; print("PASS" if c else "FAIL", n); F.append(n) if not c else None
D = "2026-12-24"; RUN = "2026-12-24T09:00:00+00:00"
def job(n, kind="dfw", pr="3", early=False, posted="2026-12-20", co="Acme Example", **k): return dict(company=co, title=f"IT Support {n}", url=f"https://jobs.example.com/acme/{10000 + n}", req_id=str(10000 + n), location_kind=kind, priority=pr, posted=posted, early_career=early, **k)
def lst(jobs, **k): return dict(run_at=RUN, date=D, count=len(jobs), jobs=jobs, **k)
OLD, NEW = [job(1), job(2)], [job(1), job(2), job(3, "relocation", early=True), job(4, "relocation"), job(5, "tx_metro", "1"), job(6, "remote", "1"), job(7, "unknown", early=True), job(8, "moon")]
def folder(latest=None, v1=None, opened=None, opened_v1=None, st=None, comp=None):
    d = Path(tempfile.mkdtemp()); (d / "v2").mkdir()
    for n, x in (("latest.json", latest), ("latest_v1.json", v1), ("open_now.json", opened), ("open_now_v1.json", opened_v1), ("v2/status.json", st), ("status.json", comp if comp is not None else {"1": dict(company="Acme Example", state="ok", extracted=True)})):
        if x is not None: (d / n).write_text(x if isinstance(x, str) else json.dumps(x))
    return d
good = dict(run_at=RUN, mode="v2", ok=True, error=None); V = dict(latest=lst(NEW, mode="v2"), v1=lst(OLD), opened=lst(NEW), opened_v1=lst(OLD), st=good)
p = lambda saved=(), today=D, limit=40, applied=(), **k: plan(folder(**{**V, **k}), list(saved), today, limit, applied=applied)
# 1 health
ok("healthy v2 list is used", p()["list_used"] == "v2")
for n, k in {"v2 reported a failure": dict(st=dict(good, ok=False, error="boom")), "status file missing": dict(st=None), "status from another run": dict(st=dict(good, run_at="2026-12-23T09:00:00+00:00")), "count does not match (partial file)": dict(latest=dict(lst(NEW, mode="v2"), count=99))}.items():
    r = p(**k); ok(f"falls back to the normal list: {n}", r["list_used"].startswith("normal") and r["reason"] and len(r["candidates"]) == 2)
r = p(latest="{\"mode\": \"v2\", \"jobs\": [", v1=None); ok("unreadable file: imports nothing and says so", r["list_used"] == "none" and r["reason"] and not r["candidates"])
r = p(latest=lst(OLD), st=dict(good, mode="shadow")); ok("a shadow run is never imported", r["list_used"] == "normal" and len(r["candidates"]) == 2)
r = p(latest=lst(OLD), st=dict(good, ok=False, error="boom")); ok("v2 failed, normal list in place: used, with the reason", len(r["candidates"]) == 2 and "boom" in r["reason"])
ok("an old list is not imported", p(today="2026-12-28")["list_used"] == "none")
ok("a list dated in the future is not imported", p(today="2026-12-20")["list_used"] == "none")
# 2 places, 3 order
c = p()["candidates"]; T = [int(j["title"].split()[-1]) for j in c]
ok("relocation jobs are accepted and marked for after graduation", {3, 4} <= set(T) and all(j["after_graduation_only"] for j in c if j["location_kind"] in ("relocation", "tx_metro")))
ok("an unknown place type is counted, not guessed", 8 not in T and p()["skipped"]["unknown place type"] == 1)
ok("early-career first, then employer priority, then place", T == [3, 6, 5, 1, 2, 4, 7]); ok("an unconfirmed place comes last", T[-1] == 7 and c[-1]["confirm_place"])
many = [job(100 + i, "dfw", "1") for i in range(60)] + [job(900, "relocation", "4", True)]
r = p(latest=lst(many, mode="v2")); ok("a graduate job is not crowded out by 60 others", r["candidates"][0]["req_id"] == "10900" and len(r["candidates"]) == 40 and r["waiting"] == 21)
old = [{k: v for k, v in job(1).items() if k != "early_career"}, dict({k: v for k, v in job(2).items() if k != "early_career"}, title="2027 New Graduate IT Program")]
ok("the normal list gets the same order", p(latest=lst(old), st=None)["candidates"][0]["req_id"] == "10002")
# 4 duplicates and closing
S = [dict(id="a", company="Acme Example", url="https://jobs.example.com/acme/10003?utm=x", reqId="10003", lastVerified="2026-12-22"), dict(id="b", company="ACME example", url="https://elsewhere.example.com/x", reqId="10004", lastVerified="2026-12-22"), dict(id="gone", company="Acme Example", url="https://jobs.example.com/acme/77777", reqId="77777", lastVerified="2026-12-22")]
frozen = copy.deepcopy(S); r = p(S); got = {j["req_id"] for j in r["candidates"]}
ok("saved jobs are not imported again, by address or requisition", not {"10003", "10004"} & got); ok("saved records are not changed", S == frozen)
q = p(applied=[dict(company="ACME Example", title="IT support 3"), dict(company="Other Example")]); ok("a role already applied to is not offered again", "10003" not in {j["req_id"] for j in q["candidates"]} and q["skipped"]["already applied"] == 1)
ok("other roles at that employer still are, and an application without a title asks for a check", "10004" in {j["req_id"] for j in q["candidates"]} and all(j["check_earlier_application"] for j in p(applied=[dict(company="Acme Example")])["candidates"]))
ok("a job seen in the run gets a new check date", r["seen"] == [{"id": "a", "lastVerified": D}])
ok("missing after a complete read: open the page, do not close", {"b", "gone"} == {x["id"] for x in r["open_these_pages"]} and r["close"] == [])
for n, comp in {"source failed": dict(state="failed", extracted=False), "source blocked": dict(state="no_listings_found", extracted=False), "only a partial read": dict(state="ok", extracted=True, feed_error="timeout")}.items():
    r = p(S, comp={"1": dict(comp, company="Acme Example")}); ok(f"missing because of a {n}: nothing is concluded", r["close"] == [] and not r["open_these_pages"] and r["not_checked"] == 2)
r = p(S, latest=lst(OLD), opened=lst(OLD), st=None); ok("rollback: jobs only v2 knew are not closed", r["close"] == [] and "a" in {x["id"] for x in r["open_these_pages"]})
r = p(S, opened=None, opened_v1=None); ok("no open list: nothing is concluded", r["close"] == [] and not r["open_these_pages"] and r["note"])
ok("closed records stay as they are", all("z" not in {x["id"] for x in q} for q in (p([dict(id="z", company="Acme Example", url="https://jobs.example.com/acme/1", closed=True)])[k] for k in ("seen", "open_these_pages"))))
k = lambda *x: closure([dict(date=f"2026-12-{d}", result=r) for d, r in x])
ok("closing needs the employer's words", k((24, "closed_wording")) == "closed"); ok("one missing page is not enough", k((24, "gone")) == "unconfirmed"); ok("a missing page twice on one day is not enough", k((24, "gone"), (24, "gone")) == "unconfirmed")
ok("a missing page on two days closes", k((24, "gone"), (25, "gone")) == "closed"); ok("an open reading in between resets it", k((23, "gone"), (24, "open"), (25, "gone")) == "unconfirmed"); ok("unreadable pages never close", k((23, "unreadable"), (24, "unreadable")) == "unconfirmed"); ok("never checked is unconfirmed", closure([]) == "unconfirmed")
print(f"{N[0]} checks. " + ("ALL PASSED" if not F else f"{len(F)} FAILED: {F}")); sys.exit(bool(F))
