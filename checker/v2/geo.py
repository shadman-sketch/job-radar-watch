"""Location recognition. parse(text, remote=False, title="", url="") returns
{"tier", "mode", "places", "reason", "restricted_to"}
tier   primary     DFW area
       secondary   Austin, Houston, San Antonio areas
       relocation  NY, NJ, PA, VA, DC, CA, FL, AZ
       remote_us   fully remote in the United States
       verify      could be in the United States or in range, but the text does not say: goes to the verification queue
       other_us    on site somewhere else in the United States
       non_us      outside the United States
A listing with several places gets the best tier; every place is kept.
This describes geography only. It says nothing about eligibility.
"""
import re

STATES = {"alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO", "connecticut": "CT", "delaware": "DE", "district of columbia": "DC",
          "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID", "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA", "maine": "ME",
          "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN", "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
          "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR",
          "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA",
          "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY"}
CODES = set(STATES.values())
RELOC = {"NY", "NJ", "PA", "VA", "DC", "CA", "FL", "AZ"}
# Names that mean the DFW area even without a state
DFW_STRONG = ("dallas", "fort worth", "ft worth", "ft. worth", "dfw", "d/fw", "irving", "las colinas", "plano", "grand prairie", "grapevine", "southlake", "colleyville", "north richland hills",
              "haltom city", "mckinney", "frisco", "flower mound", "farmers branch", "the colony", "little elm", "rowlett", "duncanville", "waxahachie", "trophy club", "coppell", "euless",
              "carrollton", "richardson", "mesquite", "lewisville", "metroplex", "dallas-fort worth", "dallas/fort worth", "dallas/ft. worth", "balch springs", "white settlement")
# Real DFW-area cities whose names also exist elsewhere: counted only with Texas in the same place
DFW_TX = DFW_STRONG + ("arlington", "mansfield", "bedford", "hurst", "westlake", "keller", "richland hills", "allen", "addison", "garland", "wylie", "denton", "prosper", "rockwall", "cedar hill",
                       "desoto", "de soto", "lancaster", "burleson", "weatherford", "roanoke", "midlothian", "sachse", "murphy", "celina", "anna", "forney", "alliance", "saginaw", "crowley", "benbrook",
                       "watauga", "haslet", "justin", "argyle", "corinth", "highland village", "hutchins", "wilmer", "seagoville", "ennis", "red oak", "ovilla", "glenn heights", "kennedale", "pantego",
                       "dalworthington gardens", "everman", "forest hill", "azle", "aledo", "willow park", "hudson oaks", "joshua", "cleburne", "alvarado", "venus", "keene", "terrell", "heath", "royse city", "fate",
                       "sunnyvale", "princeton", "melissa", "fairview", "lucas", "parker", "university park", "highland park", "cockrell hill", "lake dallas", "lake worth", "river oaks", "blue mound", "northlake", "ponder", "krum", "sanger", "aubrey")
SEC = {"austin": ("austin", "round rock", "cedar park", "georgetown", "pflugerville", "leander", "san marcos", "kyle", "buda", "lakeway", "hutto", "taylor", "bee cave", "del valle"),
       "houston": ("houston", "sugar land", "katy", "the woodlands", "pearland", "spring", "cypress", "conroe", "baytown", "pasadena", "league city", "stafford", "humble", "kingwood", "tomball", "friendswood", "missouri city", "webster", "deer park", "la porte", "bellaire", "channelview", "galena park", "clear lake", "richmond", "rosenberg", "galveston", "texas city"),
       "san antonio": ("san antonio", "new braunfels", "schertz", "boerne", "live oak", "universal city", "converse", "selma", "cibolo", "seguin", "helotes", "jbsa", "fort sam houston", "lackland")}
SEC_STRONG = ("austin", "houston", "san antonio", "round rock", "the woodlands", "sugar land", "new braunfels", "pflugerville")
TX_FAR = ("el paso", "lubbock", "corpus christi", "mcallen", "amarillo", "waco", "tyler", "beaumont", "midland", "odessa", "laredo", "brownsville", "killeen", "college station", "bryan", "wichita falls", "abilene",
          "san angelo", "longview", "texarkana", "victoria", "harlingen", "edinburg", "temple", "port arthur", "lufkin", "nacogdoches", "sherman", "denison", "corsicana", "paris", "greenville", "big spring", "del rio", "eagle pass", "pharr", "mission", "belton", "fort hood", "fort cavazos", "huntsville", "mount pleasant", "pecos", "borger", "pampa", "freeport", "bay city", "stephenville", "brownwood", "gainesville")
# Well-known relocation cities written without a state
RELOC_CITY = {"new york city": "NY", "nyc": "NY", "manhattan": "NY", "brooklyn": "NY", "queens": "NY", "bronx": "NY", "staten island": "NY", "soho": "NY", "long island": "NY", "white plains": "NY", "albany": "NY", "buffalo": "NY",
              "jersey city": "NJ", "newark": "NJ", "hoboken": "NJ", "philadelphia": "PA", "philly": "PA", "pittsburgh": "PA", "harrisburg": "PA", "allentown": "PA", "king of prussia": "PA",
              "reston": "VA", "herndon": "VA", "mclean": "VA", "tysons": "VA", "chantilly": "VA", "ashburn": "VA", "fairfax": "VA", "virginia beach": "VA", "norfolk": "VA", "alexandria": "VA", "richmond": "VA", "roanoke": "VA",
              "washington dc": "DC", "washington d.c.": "DC", "washington, d.c.": "DC", "san francisco": "CA", "sf office": "CA", "sf bay area": "CA", "sf": "CA", "bay area": "CA", "south san francisco": "CA", "san diego": "CA", "los angeles": "CA", "san jose": "CA", "palo alto": "CA", "mountain view": "CA",
              "menlo park": "CA", "redwood city": "CA", "santa clara": "CA", "cupertino": "CA", "oakland": "CA", "berkeley": "CA", "irvine": "CA", "sacramento": "CA", "santa monica": "CA", "el segundo": "CA", "san mateo": "CA", "foster city": "CA", "culver city": "CA", "fremont": "CA", "burlingame": "CA", "sunnyvale": "CA", "hawthorne": "CA", "long beach": "CA", "pleasanton": "CA", "san bruno": "CA", "costa mesa": "CA", "carlsbad": "CA",
              "miami": "FL", "orlando": "FL", "tampa": "FL", "jacksonville": "FL", "fort lauderdale": "FL", "boca raton": "FL", "west palm beach": "FL", "st. petersburg": "FL", "tallahassee": "FL", "cape canaveral": "FL",
              "phoenix": "AZ", "scottsdale": "AZ", "tempe": "AZ", "chandler": "AZ", "tucson": "AZ", "gilbert": "AZ", "glendale, az": "AZ"}
OTHER_CITY = ("seattle", "chicago", "boston", "atlanta", "denver", "charlotte", "raleigh", "durham", "nashville", "memphis", "minneapolis", "st. paul", "detroit", "cleveland", "columbus", "cincinnati", "indianapolis", "milwaukee", "st. louis", "st louis",
              "kansas city", "omaha", "salt lake city", "las vegas", "reno", "portland", "boise", "albuquerque", "oklahoma city", "tulsa", "new orleans", "baton rouge", "birmingham", "louisville", "baltimore", "honolulu", "anchorage", "bellevue", "redmond", "kirkland",
              "boulder", "colorado springs", "madison", "des moines", "little rock", "bentonville", "cambridge, ma", "chattanooga", "knoxville", "charleston", "savannah", "hartford", "stamford", "providence", "lehi", "provo", "draper", "ann arbor", "grand rapids", "bozeman")
NON_US = re.compile(r"\b(canada|ontario|quebec|british columbia|alberta|manitoba|toronto|vancouver|montr[eé]al|ottawa|calgary|mississauga|waterloo|uk|u\.k\.|gb|gbr|united kingdom|england|scotland|wales|london|manchester, (uk|england|gb)|belfast|edinburgh|ireland|dublin|germany|deutschland|berlin|munich|m[uü]nchen|hamburg|frankfurt|"
                    r"france|paris(?!,? (tx|texas))|india|bangalore|bengaluru|hyderabad|pune|mumbai|delhi|gurgaon|gurugram|noida|chennai|kolkata|ahmedabad|philippines|manila|cebu|makati|taguig|mexico(?! ?,? ?(nm|mo))(?<!new mexico)|ciudad de|guadalajara|monterrey|tijuana|brazil|brasil|s[aã]o paulo|argentina|buenos aires|colombia|bogot[aá]|medell[ií]n|chile|santiago|peru|lima, peru|"
                    r"poland|warsaw|krak[oó]w|wroc[lł]aw|romania|bucharest|spain|madrid|barcelona|portugal|lisbon|porto|netherlands|amsterdam|belgium|brussels|israel|tel aviv|singapore|japan|tokyo|osaka|australia|sydney|melbourne|brisbane|new zealand|auckland|emea|apac|latam|europe|south america|ksa|middle east|asia|africa(?!n)|costa rica|san jos[eé], costa|"
                    r"south africa|remote, au\b|johannesburg|cape town|egypt|cairo|ukraine|kyiv|serbia|belgrade|czech\w*|prague|sweden|stockholm|denmark|copenhagen|finland|helsinki|norway|oslo|switzerland|zurich|geneva|austria|vienna, austria|italy|milan|rome, italy|greece|athens, greece|bulgaria|sofia|hungary|budapest|croatia|lithuania|vilnius|latvia|estonia|slovakia|slovenia|china|shanghai|beijing|shenzhen|hong kong|"
                    r"korea|seoul|taiwan|taipei|vietnam|hanoi|ho chi minh|malaysia|kuala lumpur|penang|indonesia|jakarta|thailand|bangkok|pakistan|karachi|lahore|bangladesh|dhaka|sri lanka|colombo|nepal|nigeria|lagos|kenya|nairobi|ghana|uae|united arab emirates|dubai|abu dhabi|saudi|riyadh|qatar|doha|kuwait|bahrain|turkey|t[uü]rkiye|istanbul|morocco|puerto rico|dominican republic|guatemala|honduras|el salvador|panama|jamaica|luxembourg|malta|cyprus|armenia|georgia, country|kazakhstan|uzbekistan)\b", re.I)
NON_US_CODE = re.compile(r"(?:^|[,\-_/| ])(IND|CAN|GBR|DEU|MEX|PHL|POL|AUS|SGP|IRL|BRA|CHN|JPN|FRA|ESP|ITA|NLD|MYS|CRI|COL|ROU|HUN|CZE|ISR|KOR|TWN|THA|ARE)(?:$|[,\-_/| ])")
US = re.compile(r"\b(united states( of america)?|u\.?s\.?a?\.?|usa|us|nationwide|anywhere in the (us|u\.s\.|united states)|continental us|conus|north america)\b", re.I)
REMOTE = re.compile(r"\b(remote|work from home|wfh|work-from-home|telecommut\w*|home[- ]based|virtual(?! (reality|assistant))|distributed|anywhere)\b", re.I)
NOT_REMOTE = re.compile(r"\b(not remote|no remote|non[- ]remote|remote (site|sites|office|location|hands|work not))\b", re.I)
HYBRID = re.compile(r"\bhybrid\b", re.I)
VAGUE = re.compile(r"^\s*(\d+ locations?|multiple( us)? (locations?|cities)?|various( locations?)?|several locations?|many locations|flexible( location)?|hybrid|on-?site|in[- ]office|office|field|tbd|n/?a|see (job )?description|locations?|headquarters|hq|corporate( office)?|main campus)?\s*$", re.I)
CODE_RX = re.compile(r"(?:^|[\s,(/|;:\-_])(" + "|".join(sorted(CODES)) + r")(?=$|[\s,)/|;:\-_.]|\d)")
EXCLUDE = re.compile(r"\b(excluding|except|exclud\w+|not (available|open|hiring) (in|to)|other than|outside( of)?)\b[^/|;)]*", re.I)
SPLIT = re.compile(r"\s*(?:;|\||\s/\s|•|·|\n| or | and (?=[A-Z])|\s&\s(?=[A-Z][a-z]+,))\s*")


def _has(names, low):
    return next((n for n in names if re.search(r"(?<![a-z])" + re.escape(n) + r"(?![a-z])", low)), None)


def _one(seg):
    """Classify one place. Returns (tier, state, label) or None when it names no place."""
    s = seg.strip(" ,-–()")
    if not s:
        return None
    low = " " + s.lower().replace("_", " ") + " "
    codes = [c for c in CODE_RX.findall(" " + s + " ")]
    names = [STATES[n] for n in sorted(STATES, key=len, reverse=True) if re.search(r"\b" + n + r"\b", low)]
    if "west virginia" in low: names = [x for x in names if x != "VA"]
    if re.search(r"washington,? ?d\.?\s?c\b", low) or "district of columbia" in low: names = ["DC"]; codes = [c for c in codes if c == "DC"] or ["DC"]
    if re.search(r"\bnew york\b", low) and "NY" not in names: names.append("NY")
    # "City, Washington" style beats a city called Washington; "Virginia Beach" etc. still name the state
    states = codes or names
    tx = "TX" in codes or "TX" in names
    if re.search(r"\bSan Jose, CR\b", s): return ("non_us", None, s)
    cc = re.search(r",\s*([a-z]{2})$", s)  # "City, Region, fi": SmartRecruiters country code, always lower case
    if cc and cc.group(1) != "us": return ("non_us", None, s)
    if re.match(r"[A-Z]{2}\s*-", s) and NON_US.search(s[2:]) and not s.startswith("US"): return ("non_us", None, s)  # "IN - Bangalore" is India, not Indiana
    foreign = NON_US.search(s) or NON_US_CODE.search(" " + s + " ")
    if foreign and not (states and not re.search(r"\b(canada|india|uk|united kingdom|mexico|germany)\b", low.replace("new mexico", ""))) and not US.search(s):
        return ("non_us", None, s)
    if foreign and re.search(r"\b(ontario|canada|india|united kingdom|germany|philippines|ireland|australia)\b", low):
        return ("non_us", None, s)
    if tx or (not states and _has(DFW_STRONG, low)):
        if _has(DFW_TX, low) and not (_has(TX_FAR, low) and not _has(DFW_STRONG, low)):
            return ("primary", "TX", s)
        for metro, cities in SEC.items():
            if _has(cities, low): return ("secondary", "TX", s)
        if _has(TX_FAR, low): return ("other_us", "TX", s)
        return ("verify", "TX", s)  # a Texas place this list does not know, or just "Texas"
    if not states and _has(SEC_STRONG, low):
        return ("secondary", "TX", s)
    st = [x for x in states if x in RELOC]
    if st: return ("relocation", st[0], s)
    if states: return ("other_us", states[0], s)
    c = _has(RELOC_CITY, low)
    if c: return ("relocation", RELOC_CITY[c], s)
    if _has(OTHER_CITY, low): return ("other_us", None, s)
    return None


_URL_CITY = re.compile(r"/job/([A-Za-z0-9\-_%,.]+)/", re.I)
ORDER = ["primary", "remote_us", "secondary", "relocation", "verify", "other_us", "non_us"]


def parse(text, remote=False, title="", url="", page_only=False):
    raw = "" if page_only and (text or "") == (title or "") else re.sub(r"\s+", " ", (text or "").replace("\u00a0", " ")).strip()
    excl = EXCLUDE.search(raw)
    body = EXCLUDE.sub(" ", raw) if excl else raw
    if re.search(r"\b(APAC|EMEA|LATAM|MEA|ANZ|DACH)\b", title or "") and not US.search(body):
        return {"tier": "non_us", "mode": "remote" if remote else "unknown", "places": [], "restricted_to": None, "reason": "title names a region outside the United States"}
    is_remote = bool((remote or REMOTE.search(body)) and not NOT_REMOTE.search(body))
    if not is_remote and re.search(r"[(\-–,|]\s*(fully |100% |us |u\.s\. )?remote\b|\bremote\)?\s*$", title or "", re.I) and not re.search(r"remote (site|sensing|monitoring|hands)", title or "", re.I):
        is_remote = True
    hybrid = bool(HYBRID.search(body) or re.search(r"\bhybrid\b", title or "", re.I))
    mode = "hybrid" if hybrid else "remote" if is_remote else "onsite" if raw and not VAGUE.match(raw) else "unknown"
    places, nationwide = [], False
    for seg in SPLIT.split(body):
        r = _one(seg)
        if not r and REMOTE.search(seg) and US.search(seg): nationwide = True
        if r: places.append({"tier": r[0], "state": r[1], "text": r[2]})
    src = "listing"
    if not places or all(p["tier"] == "verify" for p in places):
        for alt, name in ((title or "", "title"), ((_URL_CITY.search(url or "") or [None, ""])[1].replace("-", " ").replace("%20", " "), "link")):
            # titles need a clear "City, ST" or a strong city name; links on Workday-style sites carry the main place
            cand = [m.group(0) for m in re.finditer(r"[A-Z][A-Za-z.]+(?: [A-Z][A-Za-z.]+){0,2},? (?:" + "|".join(CODES) + r")\b", alt)] if name == "title" else ([alt] if alt else [])
            if name == "title": cand += [c for c in ("Dallas", "Fort Worth", "Irving", "Plano", "Austin", "Houston", "San Antonio", "New York", "San Francisco", "San Diego") if re.search(r"\b" + c + r"\b", alt)]
            for c in cand:
                r = _one(c)
                if r and r[0] != "verify": places.append({"tier": r[0], "state": r[1], "text": r[2], "from": name}); src = name
            if src != "listing": break
    us = bool(US.search(body)) or any(p["tier"] != "non_us" for p in places)
    nonus = [p for p in places if p["tier"] == "non_us"] or NON_US.search(body)
    restricted = None
    if is_remote and not hybrid:
        named = [p for p in places if p["tier"] not in ("non_us",)]
        if nonus and not us:
            return {"tier": "non_us", "mode": "remote", "places": places, "restricted_to": None, "reason": "remote, outside the United States"}
        only = re.search(r"\b(must (live|reside|be located|be based)|residents? (of|only)|only in|located in|within)\b", raw, re.I)
        if named and not nationwide and all(p["tier"] == "other_us" for p in named):
            # "Remote - Ohio": may be limited to that state
            return {"tier": "verify", "mode": "remote", "places": places, "restricted_to": sorted({p["state"] or p["text"] for p in named}), "reason": "remote, but the listing names a state or city outside the target list; check whether residence there is required"}
        if named and only: restricted = sorted({p["state"] or p["text"] for p in named})
        return {"tier": "remote_us", "mode": "remote", "places": places, "restricted_to": restricted, "reason": "remote in the United States" if us else "remote; country not stated"} if (us or named or not nonus) else {"tier": "non_us", "mode": "remote", "places": places, "restricted_to": None, "reason": "remote, outside the United States"}
    if places:
        many = re.match(r"^\s*(\d+|multiple|various|several|many)\b.*(locations?|cities)", raw, re.I)
        best = min((p["tier"] for p in places), key=ORDER.index)
        if best == "non_us" and US.search(body): best = "verify"
        if many and best in ("other_us", "non_us"):
            return {"tier": "verify", "mode": mode, "places": places, "restricted_to": None, "reason": f"{raw}: only one of the places is visible ({places[0]['text']}); open the posting for the rest"}
        why = {"primary": "DFW area", "secondary": "Austin, Houston or San Antonio area", "relocation": "relocation state", "verify": "Texas place to confirm", "other_us": "elsewhere in the United States", "non_us": "outside the United States"}[best]
        return {"tier": best, "mode": mode, "places": places, "restricted_to": None, "reason": why + ("" if src == "listing" else f" (read from the {src})")}
    if nonus and not US.search(body):
        return {"tier": "non_us", "mode": mode, "places": [], "restricted_to": None, "reason": "outside the United States"}
    if NON_US.search(title or "") and not US.search(body):
        return {"tier": "non_us", "mode": mode, "places": [], "restricted_to": None, "reason": "title names a place outside the United States"}
    why = "no location given" if not raw else "United States, place not stated" if US.search(body) else "location text not recognised: " + raw[:60]
    return {"tier": "verify", "mode": mode, "places": [], "restricted_to": None, "reason": why}
