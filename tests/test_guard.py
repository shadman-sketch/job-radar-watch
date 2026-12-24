"""The guard must stop private or unexpected content and must not stop ordinary listings."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checker"))
from v2.guard import check_file, private_terms, scan_text  # noqa: E402

GOOD = {"company": "Wipro", "title": "Help Desk Specialist", "url": "https://a.example/jobs/1?contact=helpdesk.recruitment@wipro.com", "location": "Dallas, TX", "state": "Verified active"}
F = []
def ok(n, c): print("PASS" if c else "FAIL", n); F.append(n) if not c else None
wrap = lambda j, **k: dict({"run_at": "x", "date": "x", "mode": "shadow", "count": 1, "jobs": [j]}, **k)
ok("an ordinary listing passes, an employer's own address included", check_file("active.json", wrap(GOOD)) == [])
for field in ("eligibility", "resume_fit", "score", "sponsorship", "my_note"): ok(f"unknown field '{field}' is stopped", ("" + field, "unexpected field") in check_file("active.json", wrap(dict(GOOD, **{field: "x"}))))
ok("unknown field at the top of the file is stopped", check_file("active.json", wrap(GOOD, candidate="x")))
ok("a personal email address is stopped", "personal email address" in scan_text("mail some.person" + "@" + "gmail.com"))
ok("a GitHub token is stopped", "credential" in scan_text("gh" + "p_" + "a1" * 18))
T = private_terms("Jane Q. Example\n123456789")
ok("a private term is stopped, whatever its case", "private term" in scan_text("notes for JANE Q. EXAMPLE", T))
ok("findings never contain the matched text", all("jane" not in str(x).lower() for x in check_file("active.json", wrap(dict(GOOD, title="Jane Q. Example")), T)))
from v2.health import sanity  # noqa: E402
good = {"last_good": {"sources_read": 1000, "in_scope": 1800}}
S = lambda n=100, read=950, scope=1700: {"listings": n, "by_state": {"x": n}, "source_states": {"read": read}, "all_open_in_scope": scope}
ok("a normal run raises no alarm", not sanity(S(), {}, 100, good)); ok("a first run, with nothing to compare, raises no alarm", not sanity(S(), {}, 100, {}))
ok("far fewer sources read raises an alarm", sanity(S(read=400), {}, 100, good)); ok("far fewer jobs in scope raises an alarm", sanity(S(scope=300), {}, 100, good))
ok("missing listings raise an alarm", sanity(S(n=95), {}, 100, good)); ok("no listings at all raises an alarm", sanity(S(n=0), {}, 0, good))
sys.exit(bool(F))
