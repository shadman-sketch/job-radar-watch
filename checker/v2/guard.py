"""Keeps private details out of generated v2 files. This repository is public, and v2 output may hold only facts about job postings.
Two rules: every field must be on the list below, and no text may look like a credential, a personal contact detail or a judgement about
a candidate. Extra private terms (a name, an email address) can be given in the PRIVACY_TERMS environment variable, one per line; they are
never printed or stored."""
import json
import os
import re

JOB = {"company_id", "company", "board", "priority", "sector", "title", "location", "location_kind", "remote", "url", "posted", "baseline", "system", "role_band", "req_id", "canonical_url", "first_seen", "last_verified",
       "state", "reason_code", "reason", "family", "early_career", "work_mode", "places", "remote_restricted_to", "freshness", "possible_duplicate_of"}
HEAD = {"run_at", "date", "mode", "count", "verification_queue", "jobs", "by_reason", "no_longer_listed"}
SHAPE = {"active.json": (HEAD, JOB), "verification_queue.json": (HEAD, JOB | {"key"}), "latest.json": (HEAD, JOB), "open_now.json": (HEAD, JOB | {"posted_source"}),
         "summary.json": ({"run_at", "date", "mode", "listings", "by_state", "by_reason", "new_this_run", "all_open_in_scope", "source_states"}, None),
         "sources.json": ({"run_at", "date", "mode", "sources"}, {"adapter", "listings", "state", "error", "complete", "note"}),
         "memory.json": ({"jobs"}, {"first_seen", "last_seen", "reported", "state", "missing", "cid", "title", "url"}),
         "ledger": (None, {"company_id", "title", "location", "url", "req_id", "state", "reason_code", "reason", "duplicate_of", "system", "posted"})}
TEXT = {
    "credential": re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|sk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}|AKIA[0-9A-Z]{16}|xox[abp]-[\w-]{10,}|AIza[\w-]{30,})|-----BEGIN [A-Z ]*PRIVATE KEY"),
    # employers' own addresses appear in public listings; an address at a personal mail provider or a student account does not belong here
    "personal email address": re.compile(r"[\w.+-]+@(?:gmail|googlemail|yahoo|outlook|hotmail|live|icloud|me|aol|proton|protonmail)\.(?:com|me|net)\b|[\w.+-]+@(?:students?|mail|my|alumni|mavs)\.[\w.]+\.edu\b", re.I),
    "candidate detail": re.compile(r"needs_future_sponsorship|expected_graduation|candidate_rules|sponsorship_answer|cpt_or_opt_granted|\bthe candidate'?s? (?:resume|visa|gpa|name|graduat\w+)\b|\byour (?:gpa|visa status|recorded experience|resume (?:shows|lists|has))\b|\bresume_(?:fit|gaps|matches)\b|\bmy_note\b", re.I),
}


def private_terms(extra=None):
    raw = (os.environ.get("PRIVACY_TERMS") or "") + "\n" + (extra or "")
    terms = [t.strip() for t in raw.splitlines() if len(t.strip()) >= 5]
    return re.compile("|".join(re.escape(t) for t in terms), re.I) if terms else None


def scan_text(text, terms=None):
    """Kinds of private content found. Never returns the matched text."""
    found = [k for k, rx in TEXT.items() if rx.search(text)]
    if terms and terms.search(text): found.append("private term")
    return found


def check_file(name, obj, terms=None):
    """Findings for one generated file, as (where, kind)."""
    head, row = SHAPE.get(name, (set(), set())); bad = []
    if head is not None:
        bad += [(k, "unexpected field") for k in obj if k not in head]
    rows = obj if name == "ledger" else (obj.get("jobs") or obj.get("sources") or []) if row else []
    rows = list(rows.values()) if isinstance(rows, dict) else list(rows)
    if row:
        for r in rows + list(obj.get("no_longer_listed", []) if isinstance(obj, dict) else []):
            bad += [(k, "unexpected field") for k in r if k not in row]
    bad += [(name, k) for k in scan_text(json.dumps(obj, ensure_ascii=False), terms)]
    return sorted(set(bad))
