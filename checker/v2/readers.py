"""Corrected readers for two job systems. Used only when data/settings.json has "reader_fixes": true.
phenom  the saved address "/us" redirects to the "/us/en" home page and drops the search; also the old pattern could not read the embedded job data
oracle  keeps every location of a job, not only the first
Both page through results within a fixed request budget and stop at the first refusal (403 or 429)."""
import json
import re
import time
from urllib.parse import quote

TIMEOUT = 25
TERMS = ["help desk", "service desk", "desktop support", "IT support", "technical support", "information technology", "systems analyst", "business analyst", "data analyst", "application support",
         "cybersecurity", "identity access", "network", "implementation", "IT intern", "graduate 2027"]


class Refused(Exception): pass


def _get(s, url):
    r = s.get(url, timeout=TIMEOUT)
    if r.status_code in (403, 429): raise Refused(f"{r.status_code} for {url.split('?')[0]}")
    return r


def phenom(s, c, terms=TERMS, pages=2, pause=0.4):
    base = c["base"].rstrip("/"); roots = ([base + "/en"] if re.search(r"/[a-z]{2}$", base) else []) + [base]
    root, out, answered = None, {}, 0
    for term in terms:
        for page in range(pages):
            found = None
            for b in ([root] if root else roots):
                r = _get(s, f"{b}/search-results?keywords={quote(term)}" + (f"&from={page * 10}&s=1" if page else ""))
                i = r.text.find('"eagerLoadRefineSearch"') if r.status_code == 200 else -1
                if i >= 0:
                    found, _ = json.JSONDecoder().raw_decode(r.text, r.text.index("{", i)); root = b; answered += 1; break
            if found is None: break
            jobs = (found.get("data") or {}).get("jobs") or []
            for j in jobs:
                jid = j.get("jobSeqNo") or j.get("jobId") or j.get("reqId")
                if not jid: continue
                locs = j.get("multi_location") or []
                locs = [l if isinstance(l, str) else l.get("location", "") for l in locs] if isinstance(locs, list) else []
                out[jid] = {"id": j.get("reqId") or j.get("jobId") or jid, "title": j.get("title"), "location": " / ".join([l for l in locs if l]) or j.get("cityStateCountry") or j.get("location") or "",
                            "remote": "remote" in str(j.get("isRemote") or j.get("workplaceType") or j.get("remote") or "").lower() or j.get("isRemote") is True, "url": f"{root}/job/{j.get('jobSeqNo') or j.get('jobId') or jid}", "posted": j.get("postedDate") or j.get("dateCreated")}
            if (page + 1) * 10 >= (found.get("totalHits") or 0) or not jobs: break
            time.sleep(pause)
        if root is None: break
        time.sleep(pause)
    if not answered: raise RuntimeError("search page has no readable job data")   # a failed read, never an empty employer
    return list(out.values())


def oracle(s, c, terms=TERMS, pause=0.3):
    base, site, out, answered = c["base"], c["site"], {}, 0
    for term in terms:
        r = _get(s, f"{base}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber={site},keyword=%22{quote(term)}%22,limit=25,sortBy=POSTING_DATES_DESC")
        r.raise_for_status(); answered += 1
        for item in r.json().get("items", []):
            for j in item.get("requisitionList", []) or []:
                more = j.get("secondaryLocations"); more = more.get("items", []) if isinstance(more, dict) else more or []
                locs = [j.get("PrimaryLocation") or ""] + [x.get("Name") or "" for x in more]
                out[j.get("Id")] = {"id": j.get("Id"), "title": j.get("Title"), "location": " / ".join(l for l in locs if l), "remote": "remote" in (j.get("WorkplaceType") or "").lower(),
                                    "url": f"{base}/hcmUI/CandidateExperience/en/sites/{site}/job/{j.get('Id')}", "posted": j.get("PostedDate")}
        time.sleep(pause)
    return list(out.values())


FIXED = {"phenom": phenom, "oracle": oracle}
