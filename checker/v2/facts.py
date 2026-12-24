"""Read a job description and return what the employer wrote. Facts only, with the exact sentence as evidence.
No judgement about any person is made here. Unknown stays None."""
import html
import re

_BREAK = re.compile(r";\s*|(?<=[a-z)0-9][.!?])(?=[A-Z][a-z])|(?<=[.!?])\s+(?=[A-Z•\-*\"(])|\n+|\s[•▪●]\s|\s{3,}|(?<=[a-z)])(?=[A-Z][a-z]+ ?[A-Z]?[a-z]* ?(?:Required|Requirements|Qualifications|Summary|Benefits)\b)")
_ABB = [("U.S.A.", "USA"), ("U.S.", "US"), ("e.g.", "eg"), ("i.e.", "ie"), ("Inc.", "Inc"), ("B.S.", "BS"), ("Sr.", "Sr"), ("u.s.", "us")]


def clean(t):
    t = html.unescape(html.unescape(t or ""))
    t = re.sub(r"<(br|/p|/li|/div|/h\d|li|p|div|tr)[^>]*>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t).replace("\u00a0", " ").replace("’", "'")
    for a, b in _ABB: t = t.replace(a, b)
    return re.sub(r"[ \t]+", " ", t)


def sentences(t):
    return [s.strip(" -•*\t") for s in _BREAK.split(clean(t)) if s and len(s.strip()) > 3]


def _r(p): return re.compile(p, re.I)


EEO = _r(r"without regard|regardless of|equal (employment )?opportunity|discriminat|protected (class|status|veteran)|all qualified applicants")
S = r"(visa |employment |immigration |employer |work |h-?1b )*sponsor(ship|ed|ing|s)?"
FUTURE = _r(r"(now|current(ly)?|present(ly)?)[^.]{0,25}\b(or|and|nor|/)\b[^.]{0,25}(in (the )?)?future|future[^.]{0,20}sponsor|at any time|\b(in (the )?future|or later|now or later|ongoing)\b")
QUESTION = _r(r"\?\s*$|\b(will|do|would) you\b|application (question|form)|are you\b")
NOT_REQ = _r(r"\b(not|isn't|is not|no) (required|necessary|needed)\b|\bpreferred\b|\bnice to have\b|\ba plus\b|\bpreference\b|\bsome roles\b|\bmay (be )?requir")

RULES = {
    # The employer states it will not sponsor, and says this covers the future (or that no sponsorship need may exist at all)
    "no_sponsorship_now_or_future": [
        _r(r"(not|no|unable|cannot|can't|won't|without|ineligible)[^.]{0,80}" + S + r"[^.]{0,60}"), _r(r"without (the need|needing|requiring|need)[^.]{0,60}sponsor"), _r(r"sponsor\w*[^.]{0,80}\b(not|cannot|won't|ineligible|unable)\b"), _r(r"\b(no|not)\b[^.]{0,40}immigration (support|assistance)")],
    "no_sponsorship": [
        _r(r"\b(not|unable to|cannot|can't|won't|doesn't|don't|does not|do not|will not|no longer)\b[^.]{0,60}\b" + S), _r(r"\bno\b (\w+[ -]){0,3}sponsor"), _r(r"\bsponsorship\b[^.]{0,160}\b(not|unavailable|isn't|n/a|none)\b"),
        _r(r"\bwithout\b (\w+[ -]){0,5}sponsor"), _r(r"\b(requir\w+|need\w*)\b[^.]{0,30}sponsor\w*[^.]{0,60}\b(not|cannot)\b"), _r(r"\b(no|not)\b[^.]{0,40}immigration (support|assistance)"), _r(r"\bineligible for (\w+ ){0,3}sponsor")],
    "sponsorship_offered": [_r(r"\b(visa|immigration|h-?1b) sponsorship (is |may be |will be )?(available|offered|provided|considered|possible)"), _r(r"\bsponsorship ?(is|may be|will be|can be|:) ?(available|offered|provided|considered|possible)\b"), _r(r"\b(we|will|can|do|may|willing to|able to|happy to|open to) (\w+ )?(sponsor|provide (visa |immigration )?sponsorship|offer (visa |immigration )?sponsorship)\b(?! (events|programs?))")],
    "excludes_student_authorization": [_r(r"\b(not|unable|cannot|no)\b[^.]{0,60}\b(sponsor|support)\w*.{0,220}\b(stem opt|opt|cpt)\b"), _r(r"\b(not|no|unable|cannot|does not|do not|exclud\w+|ineligible)\b[^.]{0,90}\b(stem opt|opt\b|cpt\b|f-?1\b)"), _r(r"\b(stem opt|opt|cpt|f-?1)\b[^.]{0,60}\b(not|ineligible|cannot|won't|no longer)\b"), _r(r"\b(sponsorship|sponsor)[^.]{0,40}\bincluding\b[^.]{0,20}\b(opt|cpt)\b")],
    "accepts_student_authorization": [_r(r"\b(opt|cpt|f-?1)\b[^.]{0,50}\b(accepted|welcome|eligible|ok(ay)?|considered|encouraged)\b"), _r(r"\b(accept|welcome|consider)\w*[^.]{0,40}\b(opt|cpt|f-?1)\b")],
    "citizen_required": [_r(r"\b(must|required|require[sd]?|need to|only|mandatory)\b[^.]{0,50}\b(us|united states|u\.s\.) citizen(s|ship)?\b"), _r(r"\b(us|united states) citizen(s|ship)?\b[^.]{0,60}\b(required|only|mandatory|must|is a requirement)\b"),
                         _r(r"^\s*(mandatory:? ?|clearance required:? ?|eligibility:? ?)?(must be )?(an? )?us citizen(ship)?(\.|,|$)"), _r(r"\bcitizenship is required\b|\bcitizenship required\b"), _r(r"\bcitizens? (or|and|/) (permanent residents?|green ?card)[^.]{0,30}(only|required)|\bmust be (a )?(us )?(citizen|permanent resident)|\bonly (us )?citizens")],
    "us_person_required": [_r(r"\bonly us persons?\b|\bus persons? only\b"), _r(r"\bus persons?\b[^.]{0,50}\b(status|required|only|must|as defined)\b|\b(must|required)[^.]{0,40}\bus persons?\b"), _r(r"\b(itar|export[- ]control\w*|ear|export regulations)\b[^.]{0,200}\b(us person|us citizen|citizen of the us|permanent resident|citizenship)\b|\b(us person|us citizen\w*|permanent resident)\b[^.]{0,100}\b(itar|export[- ]control\w*)\b"),
                           _r(r"\bpermanent (us )?work authorization\b|\bauthorized to work permanently\b|\bpermanently authorized\b")],
    "clearance_required": [_r(r"\b(capable of|able to|ability to|eligib\w+ (to|for)|qualify for)\b(?!.*(public trust|twic|transportation worker|background))[^.]{0,40}\b(secret|security clearance|clearance)\b"), _r(r"\b(active |current |obtain |hold |maintain |possess )[^.]{0,50}\b(security clearance|secret|top secret|ts/sci|dod clearance)\b"), _r(r"\b(secret|top secret|ts/sci|security) clearance\b[^.]{0,30}\b(required|is required|mandatory)\b"), _r(r"\bclearance required\b")],
    "export_control_mentioned": [_r(r"\b(subject to|under|with)\b[^.]{0,40}\b(us )?export (control|administration)|\bexport control (compliance|notice)|\bitar\b")],
    "public_trust": [_r(r"\bpublic trust\b")],
    "work_authorization_stated": [_r(r"\b(legally )?(authorized|authorization|eligible|eligibility) to work\b"), _r(r"\bwork authorization\b")],
    "sponsorship_question": [_r(r"\bsponsor\w*[^.]{0,60}\?|\bwill you (now|require)[^?]{0,80}sponsor")],
}
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}
MON = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|spring|summer|fall|autumn|winter)"
SEASON = {"spring": (2, 5), "summer": (5, 8), "fall": (8, 12), "autumn": (8, 12), "winter": (12, 12)}


def _mon(s):
    s = s.lower()
    if s in SEASON: return SEASON[s]
    n = next(v for k, v in MONTHS.items() if k.startswith(s[:3]))
    return (n, n)


def windows(sent):
    """All month/season + year mentions as (first 'YYYY-MM', last 'YYYY-MM')."""
    got = []
    for m in re.finditer(r"\b" + MON + r"\.?(?: \d{1,2}(?:st|nd|rd|th)?,?)?(?:\s*(?:-|–|to|and|through|or|/)\s*" + MON + r"\.?(?: \d{1,2}(?:st|nd|rd|th)?,?)?)?,?\s*(?:of )?(20\d\d)\b", sent, re.I):
        a, b, y = m.group(1), m.group(2), m.group(3)
        got.append((f"{y}-{_mon(a)[0]:02d}", f"{y}-{_mon(b or a)[1]:02d}"))
    return got


START = _r(r"\b(start(s|ing)?( date)?|begin(s|ning)?|commenc\w+|onboard\w*|available (to start|from|for work)|join us)\b")
IMMEDIATE = _r(r"\b(immediate(ly)?( start| availab\w+| hire| opening| need)|start (immediately|asap|right away)|asap)\b")
NEGOTIABLE = _r(r"\b(flexible|negotiable) start|start date[^.]{0,30}\b(flexible|negotiable)")
GRAD = _r(r"\b(graduat(e by|e between|e in|ed|ing|ion)|(must|will|expect\w* to|plan\w* to|to) graduate|degree (conferral|completion|by)|complet\w+ (a |your |their )?(bachelor|degree)|class of)\b")
ENROLLED = _r(r"\b(currently|actively|must be|be) (enrolled|pursuing)\b|\breturn(ing)? to (school|campus|university|college)\b|\bcurrent (college |university |undergraduate )?student\b")
RETURN = _r(r"\breturn(ing)? to (school|campus|university|college|your)\b|\bat least one (more )?(semester|term|quarter)[^.]{0,30}remaining\b")
YEARS = _r(r"\b(?:(?:at least|minimum(?: of)?|min\.?)\s*)?(\d{1,2})\s*(?:\+|plus)?\s*(?:-|–|to)?\s*(\d{1,2})?\s*\+?\s*(?:years?|yrs?)\b[^.;]{0,60}?\b(experience|exp|in |of |working|supporting)")
PREF = _r(r"\b(preferred|nice to have|a plus|bonus|desired|ideal(ly)?|preferably|helpful|advantage)\b")
CERT = _r(r"\b(comptia|a\+|network\+|security\+|itil|ccna|mcsa|mcp|cissp|aws certified|az-\d{3}|sc-\d{3}|ms-\d{3}|hdi|cysa\+)(?![\w])")
CLOSED = _r(r"^(?!.*\b(until|when|once|if|after|before|as)\b[^.]{0,40}\b(filled|closed|removed|expired)\b).*\b(no longer (accepting|available|open|active)|(this|the|our)( \w+)? (position|job|role|posting|requisition|opening) (has (now )?been|is|was) (now )?(filled|closed|expired|removed|cancell?ed)|applications? (are|is) (now )?closed|this job (has )?expired|job not found|posting (has )?(expired|closed))\b")
RESID = _r(r"\b(must|required to|need to) (currently )?(live|reside|be located|be based)\b[^.]{0,80}|\b(only|not) (hiring|hire|open to|available)[^.]{0,20}\b(in|residents)\b[^.]{0,80}|\bresidents? of\b[^.]{0,60}\b(only|not eligible)")


def extract(text):
    out = {"has_text": len(clean(text).strip()) >= 200, "flags": {}, "start": None, "start_immediate": False, "start_negotiable": False,
           "graduation": [], "must_be_enrolled": None, "must_return_to_school": None, "years_required": None, "years_preferred": None, "certs_required": [], "certs_preferred": [], "residency": None, "closed_wording": None}
    section_pref = False
    for s in sentences(text):
        s = re.sub(r"\b[Oo]pt([- ](?:out|in|for|to)\b|\b)", r"choose\1", s)  # "opt out of cookies" is not OPT
        s = re.sub(r"\bmedical clearance", "medical check", s, flags=re.I)
        if re.match(r"^(preferred|nice to have|bonus|desired|additional|ideal)\b[^.]{0,40}$", s, re.I): section_pref = True
        elif re.match(r"^(required|minimum|basic|requirements|what you|you have|responsibilities|qualifications|must)\b[^.]{0,40}$", s, re.I): section_pref = False
        q = s[:400]
        if CLOSED.search(s) and not out["closed_wording"]: out["closed_wording"] = q
        eeo = EEO.search(s)
        ques = QUESTION.search(s)
        soft = NOT_REQ.search(s)
        for name, pats in RULES.items():
            if name in out["flags"] or (eeo and name not in ("work_authorization_stated",) and not re.search("sponsor", s, re.I)): continue
            if name == "sponsorship_question":
                if any(p.search(s) for p in pats): out["flags"][name] = q
                continue
            if name == "us_person_required" and re.search(r"us person|\bitar\b|export|us citizen|permanent resident", s, re.I) and re.search(r"\bmay (need|be required|require)\b|\bcertain positions\b|or be eligible to obtain|otherwise (authori[sz]ed|eligible)", s, re.I): out["flags"].setdefault("export_control_mentioned", q); continue
            if ques and name not in ("work_authorization_stated",):
                if name == "citizen_required" and re.search(r"citizen", s, re.I): out["flags"].setdefault("citizenship_question", q)
                continue
            if soft and name in ("citizen_required", "us_person_required", "clearance_required", "public_trust") and not re.search(r"\b(must|is required|citizenship required)\b", s, re.I):
                if not re.search(r"\bnot (required|necessary|needed)\b", s, re.I) and re.search(r"citizen|clearance|green card|us person|public trust", s, re.I): out["flags"].setdefault("citizenship_or_clearance_mentioned", q)
                continue
            if name == "citizen_required" and re.search(r"\bor\b[^.]{0,30}\bauthorized to work", s, re.I): continue
            if re.search(r"(citizen\w*|clearance)[^.]{0,20}\bnot (required|necessary|needed)\b", s, re.I) and name in ("citizen_required", "clearance_required"): continue
            if not any(p.search(s) for p in (pats + RULES["no_sponsorship"] if name == "no_sponsorship_now_or_future" else pats)): continue
            if name == "no_sponsorship_now_or_future" and not (FUTURE.search(s)): continue
            if name == "sponsorship_offered" and re.search(r"\b(not|no|unable|cannot|can't|won't)\b", s, re.I): continue
            if name == "accepts_student_authorization" and re.search(r"\b(not|no|unable|cannot)\b", s, re.I): continue
            if name in ("no_sponsorship", "no_sponsorship_now_or_future") and (re.search(r"\b(event|college|company|bank|employer)[- ]sponsored\b", s, re.I) or re.search(r"\bsponsor (local |community |our |the )?(events?|teams?|charit\w+|programs?|conferences?)", s, re.I)): continue
            out["flags"][name] = q
        w = windows(s)
        if w and GRAD.search(s): out["graduation"].append({"from": w[0][0], "to": w[-1][1], "text": q})
        elif w and START.search(s) and not out["start"]: out["start"] = {"from": w[0][0], "to": w[-1][1], "text": q}
        if IMMEDIATE.search(s): out["start_immediate"] = out["start_immediate"] or q
        if NEGOTIABLE.search(s): out["start_negotiable"] = q
        if ENROLLED.search(s) and not out["must_be_enrolled"] and not PREF.search(s): out["must_be_enrolled"] = q
        if RETURN.search(s): out["must_return_to_school"] = q
        m = YEARS.search(s)
        if m and int(m.group(1)) <= 20 and not re.search(r"\b(18|21) years|years (of age|old)|our|we have|over \d+ years|for (more than|over)", s, re.I):
            y = int(m.group(1)); key = "years_preferred" if PREF.search(s) or section_pref else "years_required"
            alt = re.search(r"\bor\b[^.]{0,60}\b(degree|equivalent|education|certif)", s, re.I)
            cur = out[key]
            if not cur or y < cur["min"]: out[key] = {"min": y, "or_equivalent": bool(alt), "text": q}
        cs = CERT.findall(s)
        if cs: out["certs_preferred" if PREF.search(s) or section_pref or not re.search(r"\b(required|must|mandatory)\b", s, re.I) else "certs_required"].append(q)
        if RESID.search(s) and not out["residency"]: out["residency"] = q
    if "no_sponsorship_now_or_future" in out["flags"]: out["flags"].pop("no_sponsorship", None)
    return out


# What kind of work the description is about. A reading-order hint for unclear titles, never a decision: on 68 hand-labelled
# postings it agreed with a human too rarely (precision 0.45, recall 0.56).
SIGNALS = {
    "support": r"help ?desk|service desk|troubleshoot\w*|ticket\w*|end[- ]users?|active directory|entra|okta|windows|macos|laptops?|desktops?|hardware|printers?|zendesk|intercom|jira service|sla\b|slas\b|escalat\w*|technical support|password|remote support|knowledge base|root cause",
    "data": r"\bsql\b|tableau|power ?bi|looker|dashboards?|data analysis|data quality|\betl\b|snowflake|excel\b|python\b|analytics",
    "systems": r"servicenow|\bsaas\b|\bapis?\b|integrations?|\buat\b|user acceptance|business requirements|requirements gathering|salesforce|\berp\b|\bcrm\b|netsuite|workday|sap\b|sdlc|configur\w+|implementation",
    "security": r"\bsiem\b|splunk|vulnerabilit\w*|\bnist\b|iso 27001|soc ?2|access reviews?|\biam\b|incident response|phishing|it controls|\bsox\b|cybersecurity|firewalls?",
}
ENGINEERING = re.compile(r"kubernetes|typescript|golang|c\+\+|\brust\b|react\b|microservices|distributed systems|terraform|machine learning|deep learning|pytorch|computer science fundamentals|production code|design and build", re.I)
OTHER_WORK = re.compile(r"\bquota\b|cold call\w*|closing deals|sales pipeline|forklift|lift up to (7|8|9|10)\d|hand tools|welding|hydraulic|pneumatic|electrical schematics|patients?\b|gaap|month[- ]end|journal entries|food safety|children|multimeter|hvac|vehicle", re.I)


def work_type(text):
    """technical | engineering | other, with the words that led there."""
    t = clean(text); hits = {k: sorted({m.lower() for m in re.findall(p, t, re.I)}) for k, p in SIGNALS.items()}
    n = {k: len(v) for k, v in hits.items()}; eng = {m.lower() for m in ENGINEERING.findall(t)}; oth = {m.group(0).lower() for m in OTHER_WORK.finditer(t)}
    total = sum(n.values())
    kind = "engineering" if len(eng) >= 3 and n["support"] < 5 else "other" if len(oth) >= 3 and total < 10 else "technical" if total >= 5 and (n["support"] >= 3 or n["data"] >= 3 or n["systems"] >= 4 or n["security"] >= 3) else "other"
    return {"kind": kind, "words": {k: v[:8] for k, v in hits.items() if v}, "engineering": sorted(eng), "other": sorted(oth)}
