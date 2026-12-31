"""Open one posting through its own job system and return the full text, all locations and whether it is still listed.
status: open | gone (the system itself says the posting does not exist) | unreadable (error, block or human check: proves nothing)
No sign-in, no CAPTCHA handling. A refusal ends the attempt for that employer."""
import html
import json
import re
from urllib.parse import urlparse

TIMEOUT = 25


def _text(t): return re.sub(r"\s+\n", "\n", re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(br|/p|/li|/div|/h\d)[^>]*>", "\n", html.unescape(t or ""), flags=re.I)))).strip()


def _res(status, text="", locations=None, remote=None, req_id=None, posted=None, note=None):
    return {"status": status, "text": _text(text)[:20000], "locations": [l for l in locations or [] if l], "remote": remote, "req_id": req_id, "posted": posted, "note": note}


def _get(s, url):
    r = s.get(url, timeout=TIMEOUT)
    if r.status_code in (404, 410): return None, "gone"
    if r.status_code in (401, 403, 429, 503): return None, f"unreadable: {r.status_code}"
    r.raise_for_status()
    return r, "ok"


def read(s, url, cfg):
    a = cfg.get("adapter"); t = cfg.get("token")
    try:
        if a == "greenhouse":
            jid = (re.search(r"gh_jid=(\d+)", url) or re.search(r"/jobs/(\d+)", url) or re.search(r"(\d{6,})", url)).group(1)
            r, st = _get(s, f"https://boards-api.greenhouse.io/v1/boards/{t}/jobs/{jid}")
            if r is None: return _res(st.split(":")[0], note=st)
            j = r.json(); return _res("open", j.get("content"), [(j.get("location") or {}).get("name")] + [o.get("name") for o in j.get("offices") or []][:0], None, j.get("requisition_id"), j.get("first_published"))
        if a == "lever":
            jid = re.search(r"([0-9a-f-]{36})", url).group(1)
            r, st = _get(s, f"https://api.lever.co/v0/postings/{t}/{jid}")
            if r is None: return _res(st.split(":")[0], note=st)
            j = r.json(); c = j.get("categories") or {}
            return _res("open", (j.get("descriptionPlain") or "") + "\n" + "\n".join(x.get("text", "") + "\n" + x.get("content", "") for x in j.get("lists") or []) + "\n" + (j.get("additionalPlain") or ""), c.get("allLocations") or [c.get("location")], j.get("workplaceType") == "remote", None, j.get("createdAt"))
        if a == "ashby":
            jid = re.search(r"([0-9a-f-]{36})", url).group(1)
            r, st = _get(s, f"https://api.ashbyhq.com/posting-api/job-board/{t}")
            if r is None: return _res("unreadable", note=st)
            for j in r.json().get("jobs", []):
                if j.get("id") == jid: return _res("open", j.get("descriptionPlain") or j.get("descriptionHtml"), [j.get("location")] + [x.get("location") for x in j.get("secondaryLocations") or []], j.get("isRemote"), None, j.get("publishedAt"))
            return _res("gone", note="not on the employer's board")
        if a == "smartrecruiters":
            jid = re.search(r"/(\d{6,})", url).group(1)
            r, st = _get(s, f"https://api.smartrecruiters.com/v1/companies/{t}/postings/{jid}")
            if r is None: return _res(st.split(":")[0], note=st)
            j = r.json(); sec = ((j.get("jobAd") or {}).get("sections") or {}); l = j.get("location") or {}
            return _res("open" if j.get("active", True) else "gone", "\n".join(_text((v or {}).get("text")) for v in sec.values() if isinstance(v, dict)), [", ".join(x for x in (l.get("city"), l.get("region"), l.get("country")) if x)], l.get("remote"), j.get("refNumber"), j.get("releasedDate"))
        if a == "workday":
            host, tenant, site = cfg["host"], cfg["tenant"], cfg["site"]
            path = urlparse(url).path.split("/" + site, 1)[1]
            r, st = _get(s, f"https://{host}/wday/cxs/{tenant}/{site}{path}")
            if r is None: return _res(st.split(":")[0], note=st)
            j = r.json().get("jobPostingInfo") or {}
            if not j: return _res("unreadable", note="no posting in the answer")
            return _res("open" if j.get("canApply", True) else "gone", j.get("jobDescription"), [j.get("location")] + (j.get("additionalLocations") or []), "remote" in (j.get("remoteType") or "").lower(), j.get("jobReqId"), j.get("startDate"))
        if a == "oracle":
            jid = re.search(r"/job/(\d+)", url).group(1)
            r, st = _get(s, f"{cfg['base']}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id=%22{jid}%22,siteNumber={cfg['site']}")
            if r is None: return _res(st.split(":")[0], note=st)
            it = (r.json().get("items") or [None])[0]
            if not it: return _res("gone", note="requisition not returned by the employer's system")
            return _res("open", "\n".join(it.get(k) or "" for k in ("ExternalDescriptionStr", "ExternalResponsibilitiesStr", "ExternalQualificationsStr", "CorporateDescriptionStr")), [it.get("PrimaryLocation")] + [x.get("Name") for x in it.get("secondaryLocations") or []], "remote" in (it.get("WorkplaceType") or "").lower(), str(it.get("RequisitionId") or jid), it.get("ExternalPostedStartDate"))
        # anything else: the posting page itself, using the job data employers publish for search engines
        r, st = _get(s, url)
        if r is None: return _res(st.split(":")[0], note=st)
        if re.search(r"confirm you are human|captcha-delivery|cf-challenge|px-captcha", r.text[:6000], re.I): return _res("unreadable", note="human check; not attempted")
        for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', r.text, re.S | re.I):
            try: d = json.loads(m.group(1).strip())
            except ValueError: continue
            for j in (d if isinstance(d, list) else d.get("@graph", [d]) if isinstance(d, dict) else []):
                if isinstance(j, dict) and j.get("@type") == "JobPosting":
                    L = j.get("jobLocation") or []; L = L if isinstance(L, list) else [L]
                    locs = [", ".join(str(x) for x in ((l.get("address") or {}).get("addressLocality"), (l.get("address") or {}).get("addressRegion"), ) if x and isinstance(x, str)) for l in L if isinstance(l, dict) and isinstance(l.get("address"), dict)]
                    return _res("open", j.get("description"), locs, j.get("jobLocationType") == "TELECOMMUTE" or None, None, j.get("datePosted"))
        body = _text(re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", r.text, flags=re.S | re.I))
        return _res("open" if len(body) > 600 else "unreadable", body, note="page text, no structured job data")
    except Exception as e:  # noqa: BLE001
        return _res("unreadable", note=f"{type(e).__name__}: {str(e)[:120]}")
