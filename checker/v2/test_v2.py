"""Run: python checker/v2/test_v2.py   (no network)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from match import parse_date  # noqa: E402
from v2 import facts, pipeline as P  # noqa: E402
from v2.geo import parse  # noqa: E402
from v2.titles import classify  # noqa: E402
T = "2026-12-23"; CO = {"1": {"company": "Alpha Inc", "priority": "1"}, "2": {"company": "Alpha", "priority": "1"}}
J = lambda t="IT Support Specialist", l="Dallas, TX", u="https://a.wd1.myworkdayjobs.com/x/job/Dallas/T_R12345", p="2026-12-20", i="1", r=False: {"id": i, "title": t, "location": l, "url": u, "posted": p, "remote": r}
run = lambda res: P.process(res, CO, T, parse_date)
R = []


def ok(name, cond): R.append((name, bool(cond)))


def tests():
    R.clear()
    r, s = run({"1": ({"adapter": "workday+page"}, [J(u="https://a.com/jobs/12345", l="IT Support Specialist")], None)})
    ok("fallback: a match found on a fallback career page is kept in the verification queue", r[0]["state"] == P.VERIFY and r[0]["geo_tier"] == "verify")
    r, _ = run({"1": ({"adapter": "workday"}, [J(p="2026-06-01")], None)}); ok("age: a job posted 205 days ago and still listed is kept, not suppressed", r[0]["state"] == P.VERIFY and r[0]["reason_code"] == "very_old_posting")
    r, _ = run({"1": ({"adapter": "workday"}, [J(p="2026-11-20")], None)}); ok("age: 33 days old stays active and is labelled recent", r[0]["state"] == P.ACTIVE and r[0]["freshness"] == "recent")
    r, _ = run({"1": ({"adapter": "workday"}, [J(p=None)], None)}); ok("age: unknown posting date stays unknown", r[0]["posted"] is None and r[0]["freshness"] == "unknown" and r[0]["state"] == P.ACTIVE)
    r, _ = run({"1": ({"adapter": "workday"}, [J()], None), "2": ({"adapter": "workday"}, [J(l="Austin, TX")], None)})
    d = [x for x in r if x["state"] == P.DUP]; k = [x for x in r if x["state"] == P.ACTIVE]
    ok("duplicates: same posting from two sources is one job, the other is marked Duplicate", len(d) == 1 and len(k) == 1); ok("duplicates: the kept job carries both locations", len(k[0]["places"]) == 2)
    r, _ = run({"1": ({"adapter": "workday"}, [J(), J(u="https://a.wd1.myworkdayjobs.com/x/job/Dallas/T_R99999", i="2")], None)}); ok("duplicates: same title and city with different requisition ids are both kept and flagged", all(x["state"] == P.ACTIVE for x in r) and any(x.get("possible_duplicate_of") for x in r))
    r, _ = run({"1": ({"adapter": "pagewatch"}, [J(u="https://a.com/careers/it-support-specialist", i="https://a.com/careers/it-support-specialist", p=None)], None)}); ok("requisition id: missing is recorded as missing, never invented", r[0]["req_id"] is None and r[0]["req_id_source"] == "missing" and r[0]["state"] == P.VERIFY)
    ok("requisition id: read from Workday, Oracle, Ashby and Greenhouse links", [P.requisition(u)[0] for u in ("https://a.wd1.myworkdayjobs.com/x/job/D/T_JR-0012345", "https://a.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX/job/210345", "https://jobs.ashbyhq.com/a/0f0c5c5e-1111-2222-3333-444455556666", "https://a.com/x?gh_jid=5551234")] == ["JR-0012345", "210345", "0F0C5C5E-1111-2222-3333-444455556666", "5551234"])
    r, s = run({"1": ({"adapter": "workday"}, None, "HTTPError: 429")}); ok("read failure: recorded on the source, no job is called closed", s["1"]["state"] == "read_failed" and not r)
    m = {}; r, s = run({"1": ({"adapter": "greenhouse"}, [J()], None)}); a, g = P.update_memory(m, r, s, T); ok("memory: new job reported once", len(a) == 1)
    r, s = run({"1": ({"adapter": "greenhouse"}, [J()], None)}); a, g = P.update_memory(m, r, s, T); ok("memory: not reported as new twice", len(a) == 0)
    r, s = run({"1": ({"adapter": "greenhouse"}, None, "timeout")}); a, g = P.update_memory(m, r, s, T); P.update_memory(m, r, s, T); ok("memory: two failed reads do not mark the job missing", not g and list(m["jobs"].values())[0]["missing"] == 0)
    other = J(t="Accountant", u="https://a.com/jobs/77777", i="9"); r, s = run({"1": ({"adapter": "greenhouse"}, [other], None)}); P.update_memory(m, r, s, T); r, s = run({"1": ({"adapter": "greenhouse"}, [other], None)}); a, g = P.update_memory(m, r, s, T)
    ok("memory: absent from two complete reads -> queued to check, not closed", len(g) == 1 and g[0]["state"] == P.VERIFY)
    r, _ = run({"1": ({"adapter": "workday"}, [J(t="Registered Nurse"), J(l="Toronto, Canada", i="2", u="https://a.com/jobs/22222"), J(l="", i="3", u="https://a.com/jobs/33333")], None)}); ok("accounting: every listing has a state and a reason", len(r) == 3 and all(x["state"] and x["reason_code"] and x["reason"] for x in r)); ok("accounting: an empty location goes to verification", r[2]["state"] == P.VERIFY)
    ok("title: Verkada graduate Technical Support Engineer accepted, early career", classify("Technical Support Engineer - University Graduate 2027")["decision"] == "accept" and classify("Technical Support Engineer - University Graduate 2027")["early_career"])
    ok("location: best of several places wins", parse("New York, NY / Dallas, TX")["tier"] == "primary"); ok("location: hybrid is not remote", parse("Hybrid - New York City")["mode"] == "hybrid" and parse("Hybrid - New York City")["tier"] == "relocation")
    ok("location: 'IN - Bangalore' is India, not Indiana", parse("IN - Bangalore")["tier"] == "non_us"); ok("location: '3 Locations' is queued", parse("3 Locations")["tier"] == "verify"); ok("location: remote limited to a state outside the list is queued", parse("Remote (Idaho, US)", True)["tier"] == "verify")
    f = facts.extract("x" * 200 + ". You can opt out of cookies at any time."); ok("facts: 'opt out' is not OPT", "accepts_student_authorization" not in f["flags"] and "excludes_student_authorization" not in f["flags"])
    ok("facts: 'until the position is filled' is not closed", facts.extract("Applications accepted until the position is filled.")["closed_wording"] is None)
    return list(R)


if __name__ == "__main__":
    q = tests(); [print("PASS" if o else "FAIL", n) for n, o in q]; print(sum(o for _, o in q), "of", len(q)); sys.exit(any(not o for _, o in q))
