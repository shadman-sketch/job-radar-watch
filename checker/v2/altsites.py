"""Employers whose Workday feed refuses the shared address, read instead from the public job sitemap or public search page of their
OWN career site (data/alt_sites.json). One site at a time per worker, a pause between requests, a fixed request budget, and the first
refusal (401, 403, 429) or human check ends the attempt. A sitemap gives a title from the link and no place, so such a listing is
unconfirmed until its own page is read."""
import re
import time
from urllib.parse import unquote, urlparse

from .readers import Refused, phenom

BLOCK = re.compile(r"confirm you are human|captcha-delivery|cf-challenge|px-captcha", re.I)
JOB = re.compile(r"/(job|jobs|job-detail|requisition|position)s?/", re.I)


def slug_title(u):
    parts = [p for p in unquote(urlparse(u).path).split("/") if p]
    c = [p.replace("-", " ") for p in parts if re.search(r"[a-z]", p, re.I) and "-" in p]
    t = max(c, key=len) if c else ""
    return t if t.isupper() else t.title()


def _get(s, u, timeout=30):
    r = s.get(u, timeout=timeout)
    if r.status_code in (401, 403, 429): raise Refused(f"{r.status_code} for {u.split('?')[0]}")
    if BLOCK.search(r.text[:6000]): raise Refused(f"human check at {u.split('?')[0]}")
    return r


def sitemap(s, base, maps, budget=8, pause=0.5):
    q, seen, out, n = list(maps or [base + "/sitemap.xml"])[:3], set(), set(), 0
    while q and n < budget:
        m = q.pop(0)
        if m in seen or m.endswith(".gz"): continue
        seen.add(m); n += 1; r = _get(s, m); time.sleep(pause)
        if not r.ok: continue
        locs = re.findall(r"<loc>\s*(?:<!\[CDATA\[)?\s*(.*?)\s*(?:\]\]>)?\s*</loc>", r.text)
        q += [l for l in locs if l.endswith(".xml") and re.search(r"job|req|posting|career", l, re.I)][:5]
        out |= {l for l in locs if JOB.search(l) and not l.endswith(".xml")}
    if not out: raise RuntimeError("no public job links found")   # a failed read, never an empty employer
    return [{"id": u, "title": slug_title(u), "location": "", "remote": False, "url": u, "posted": None} for u in sorted(out)]


def read(s, a):
    if a["kind"] == "phenom": return phenom(s, {"base": a["base"]})
    return sitemap(s, a["base"], a.get("maps"))
