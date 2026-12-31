"""Discovery pipeline v2: every listing that is read gets exactly one disposition and a reason.

States (shared with the private eligibility step, which may only narrow them further):
  Verified active | Verification required | Eligibility review required | Suitable but not currently actionable |
  Confirmed incompatible | Confirmed closed | Duplicate | Out of scope
Out of scope covers another occupation, a senior title or a place outside the list. It is not an eligibility finding.
"Confirmed incompatible" is reserved for the private step: a mandatory employer requirement, quoted, that conflicts with the candidate.
This public step never uses Eligibility review required or Suitable but not currently actionable: those depend on the
candidate, whose details are not kept in this repository. A read failure is a source status, never a closed job.
"""
import hashlib
import re
from collections import Counter
from datetime import date

from .geo import parse as geo_parse
from .titles import classify, normalize

ACTIVE, VERIFY, INCOMPAT, CLOSED, DUP = "Verified active", "Verification required", "Out of scope", "Confirmed closed", "Duplicate"
FULL_FEED = {"greenhouse", "lever", "ashby", "smartrecruiters", "workable", "recruitee", "breezy", "rippling", "bamboohr", "jobvite", "paylocity", "adp", "personio", "teamtailor", "pinpoint", "jazzhr", "dayforce"}
IN_AREA = ("primary", "secondary", "relocation", "remote_us")
NAV = re.compile(r"^(jobs?|careers?|search( jobs)?|view (all )?(jobs|openings)|apply( now)?|join (us|our team)|open positions|all jobs|benefits|culture|students?|internships?|early careers?|university( students)?|graduates?|life at .*|our (teams?|people|story)|locations?|learn more.*|read more.*|see (all|open).*|.*\bproducts?\b.*\bpricing\b.*|campus recruiting|new grads?|information technology|technology|it|data (&|and) analytics|customer support|technical support|support|contact( us)?|it support|help desk|cybersecurity|"
                 r"(internship|student|graduate|rotational|leadership|early career|development|university|campus|apprenticeship)s?( (&|and) \w+)? (programs?|opportunities|jobs|careers|recruiting|roles|hiring))$", re.I)

_REQ = [(r"[?&]gh_jid=(\d+)", "greenhouse"), (r"greenhouse\.io/[^/]+/jobs/(\d+)", "greenhouse"), (r"lever\.co/[^/]+/([0-9a-f-]{36})", "lever"), (r"ashbyhq\.com/[^/]+/([0-9a-f-]{36})", "ashby"),
        (r"smartrecruiters\.com/[^/]+/(\d{6,})", "smartrecruiters"), (r"workable\.com/(?:[^/]+/)?j/([A-Z0-9]{8,12})", "workable"), (r"opportunityId=([0-9a-f-]{36})", "ultipro"),
        (r"/job/[^?]*_((?:R|JR|REQ|P|HR|HRC)?[-_]?\d{3,}(?:-\d{1,2})?)(?:[/?]|$)", "workday"), (r"/job/[^?]*_([A-Z]{1,6}-?\d{3,}(?:-\d{1,2})?)(?:[/?]|$)", "workday"), (r"/sites/[^/]+/job/(\d+)", "oracle"), (r"/jobs/(\d{3,})/", "icims"),
        (r"/(R-?\d{4,})\b", "url"), (r"[?&](?:jobId|jobid|job_id|jid|reqid|req_id|id|pid|jobReqId|requisitionId)=([\w-]{3,})", "url"), (r"/jobs?/(?:[^/?]*[-/])?(\d{4,})(?:[/?-]|$)", "url"), (r"/(JR\d+)", "url"), (r"/([0-9a-f]{8}-[0-9a-f-]{27})", "url"), (r"/(\d{6,})(?:[/?]|$)", "url")]


def requisition(url, native_id=None):
    """(id, where it came from). Never invented: (None, 'missing') when nothing identifies the posting."""
    for pat, name in _REQ:
        m = re.search(pat, url or "", re.I)
        if m: return m.group(1).upper(), name
    n = str(native_id or "")
    if n and not n.startswith(("http", "/")) and re.search(r"\d", n): return n.upper(), "source record"
    return None, "missing"


def canonical(url):
    u = (url or "").split("#")[0]
    keep = sorted(m.lower() for m in re.findall(r"[?&]((?:gh_jid|jobid|job_id|jid|reqid|req_id|id|pid|opportunityid|jobreqid|requisitionid)=[^&]+)", u, re.I))
    u = re.sub(r"^https?://(www\.)?", "", u.split("?")[0].rstrip("/").lower())
    u = re.sub(r"/(apply|application|login|job)$", "", u)
    u = re.sub(r"^(boards|job-boards)\.greenhouse\.io", "greenhouse.io", u)
    return u + ("?" + "&".join(keep) if keep else "")


def company_key(name):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"\b(inc|llc|ltd|corp|corporation|company|co|group|holdings|the|usa|us)\b\.?", "", (name or "").lower()))


def freshness(posted, today):
    """Age is a label. It never removes a job that its own source still lists."""
    if not posted: return "unknown", None
    d = (date.fromisoformat(today) - date.fromisoformat(posted)).days
    return ("new" if d <= 14 else "recent" if d <= 45 else "older, still listed" if d <= 180 else "very old, still listed"), d


def decide(j, src, company, today, parse_date):
    """One listing -> record with a disposition. src: {'adapter','complete','page_only'}"""
    title = re.sub(r"\s+", " ", (j.get("title") or "")).strip()
    url = j.get("url") or ""
    page_only = src["page_only"]
    req, req_src = requisition(url, j.get("id"))
    c = classify(title)
    g = geo_parse(j.get("location"), j.get("remote"), title, url, page_only=page_only)
    posted = None if page_only else parse_date(j.get("posted"))
    fresh, age = freshness(posted, today)
    r = {"company": company, "title": title, "url": url, "canonical_url": canonical(url), "req_id": req, "req_id_source": req_src, "location": "" if page_only and j.get("location") == j.get("title") else (j.get("location") or ""),
         "geo_tier": g["tier"], "work_mode": g["mode"], "places": [p["text"] for p in g["places"]], "geo_reason": g["reason"], "remote_restricted_to": g["restricted_to"],
         "title_decision": c["decision"], "family": c["family"], "group": c["group"], "early_career": c["early_career"], "level": c["level"], "title_reason": c["reason"],
         "posted": posted, "freshness": fresh, "age_days": age, "system": src["adapter"], "source_kind": "career page link" if page_only else "job board" if src["adapter"] == "board" else "employer job system"}
    why = []
    if page_only and NAV.match(normalize(title)): return dict(r, state=INCOMPAT, reason_code="not_a_job_listing", reason="menu or category link, not a job")
    if c["decision"] == "reject": return dict(r, state=INCOMPAT, reason_code="senior_title" if c["reason"].startswith(("senior", "lead")) else "other_occupation" if c["reason"].startswith("different") else "no_target_family", reason=c["reason"])
    if g["tier"] == "non_us": return dict(r, state=INCOMPAT, reason_code="outside_us", reason=g["reason"])
    if g["tier"] == "other_us": return dict(r, state=INCOMPAT, reason_code="outside_preferred_locations", reason="location preference, not eligibility: " + g["reason"])
    if c["decision"] == "review": why.append(("title_low_priority" if c["family"] == "Possible, low priority" else "title_needs_description", "title alone is unclear: " + (c["family"] or "")))
    if g["tier"] == "verify": why.append(("location_unconfirmed", g["reason"]))
    if page_only: why.append(("career_page_link_unconfirmed", "found as a link on a career page; the posting itself was not read"))
    if req_src == "missing": why.append(("no_requisition_id", "the source gives no requisition id"))
    if age is not None and age > 180: why.append(("very_old_posting", f"posted {age} days ago and still listed"))
    hard = [w for w in why if w[0] != "no_requisition_id"]
    if hard: return dict(r, state=VERIFY, reason_code=hard[0][0], reason="; ".join(w[1] for w in why), checks=[w[0] for w in why])
    return dict(r, state=ACTIVE, reason_code="in_scope", reason="listed by its own source on this run, title and location in scope", checks=[w[0] for w in why])


RANK = {"primary": 0, "remote_us": 1, "secondary": 2, "relocation": 3, "verify": 4}


def dedupe(records):
    """Mark duplicates; never delete them. Same address, or same company and requisition id, is one job and keeps every
    location. Same company, title and place with different ids is only flagged as a possible duplicate."""
    order = sorted(range(len(records)), key=lambda i: (records[i]["state"] != ACTIVE, records[i]["source_kind"] != "employer job system", RANK.get(records[i]["geo_tier"], 9), i))
    by_url, by_req, by_sig = {}, {}, {}
    for i in order:
        r = records[i]
        if r["state"] == INCOMPAT: continue
        ck = company_key(r["company"]); keys = []
        if r["canonical_url"] and "/" in r["canonical_url"]: keys.append((by_url, r["canonical_url"]))
        if r["req_id"]: keys.append((by_req, (ck, r["req_id"])))
        first = next((d[k] for d, k in keys if k in d), None)
        if first is None and not r["req_id"]:
            first = by_sig.get((ck, normalize(r["title"]), r["location"].lower())) if not r["canonical_url"] else None
        if first is not None:
            o = records[first]
            o["places"] = o["places"] + [p for p in r["places"] if p not in o["places"]]
            r.update(state=DUP, reason_code="same_posting", reason="same posting as " + (o["req_id"] or o["canonical_url"]), duplicate_of=o["canonical_url"] or o["req_id"])
            continue
        for d, k in keys: d[k] = i
        sig = (ck, normalize(r["title"]), r["location"].lower())
        if sig in by_sig: r["possible_duplicate_of"] = records[by_sig[sig]]["canonical_url"]
        else: by_sig[sig] = i
    return records


def is_page_only(adapter):
    a = str(adapter or "")
    return a in ("pagewatch", "icims") or a.endswith("+page")


def process(results, companies, today, parse_date):
    """results: {cid: (cfg, jobs|None, error|None)}. Returns (records, source_status)."""
    records, sources = [], {}
    for cid, (cfg, jobs, err) in results.items():
        a = cfg.get("adapter"); po = is_page_only(a); n = len(jobs or [])
        sources[cid] = {"adapter": a, "listings": n, "state": "read_failed" if err else "no_listings_found" if not n else "fallback_page_links" if str(a).endswith("+page") else "read", "error": err,
                        "complete": bool(not err and n and a in FULL_FEED), "note": "a failed or empty read says nothing about whether its jobs are open" if err or not n else None}
        for j in jobs or []:
            r = decide(j, {"adapter": a, "page_only": po}, j.get("company") or companies.get(cid, {}).get("company") or cid, today, parse_date)
            r.update(company_id=cid, priority=companies.get(cid, {}).get("priority"), board=companies.get(cid, {}).get("board"))
            records.append(r)
    return dedupe(records), sources


def job_key(r):
    return f"{r['company_id']}:{r['req_id']}" if r["req_id"] else r["canonical_url"] or hashlib.sha1(f"{r['company']}|{r['title']}|{r['location']}".lower().encode()).hexdigest()


def update_memory(memory, records, sources, today):
    """Remember jobs between runs. New = not reported before. Nothing is hidden for age, and a job that disappears is
    queued for a check, never declared closed here."""
    jobs = memory.setdefault("jobs", {}); fresh, gone, now = [], [], set()
    for r in records:
        if r["state"] not in (ACTIVE, VERIFY): continue
        k = job_key(r); now.add(k); m = jobs.get(k)
        if m is None or not m.get("reported"): fresh.append(r)
        elif m.get("state") == "missing": r["returned"] = True; fresh.append(r)
        jobs[k] = {"first_seen": (m or {}).get("first_seen", today), "last_seen": today, "reported": True, "state": r["state"], "missing": 0, "cid": r["company_id"], "title": r["title"][:120], "url": r["url"]}
        r["first_seen"] = jobs[k]["first_seen"]; r["last_verified"] = today
    for k, m in jobs.items():
        if k in now: continue
        if (sources.get(m.get("cid")) or {}).get("complete"):  # only a complete, successful read says anything
            m["missing"] = m.get("missing", 0) + 1
            if m["missing"] == 2:
                m["state"] = "missing"
                gone.append({"key": k, "title": m["title"], "url": m["url"], "state": VERIFY, "reason_code": "no_longer_in_feed", "reason": "absent from two complete reads of its own source; open the posting to confirm"})
    return fresh, gone


def ledger_counts(records):
    return {"listings": len(records), "by_state": dict(Counter(r["state"] for r in records)), "by_reason": dict(Counter(r["state"] + " / " + r["reason_code"] for r in records).most_common())}


def sort_key(r):
    return (RANK.get(r["geo_tier"], 9), 0 if r["state"] == ACTIVE else 1, {"primary": 0, "early_career": 1, "additional": 2}.get(r["group"], 3), r["age_days"] if r["age_days"] is not None else 9999, r["company"])
