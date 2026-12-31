"""Runs the real checker/run.py of one checkout on made-up listings with a fixed clock and no network, so two versions can be compared
file by file. Usage: replay.py <checkout> <keep|v1|shadow|v2>   ("keep" leaves data/settings.json as it is)"""
import datetime as dt
import json
import sys
from pathlib import Path

root, mode = Path(sys.argv[1]).resolve(), sys.argv[2]
sys.path.insert(0, str(root / "checker"))
if mode != "keep":
    p = root / "data/settings.json"; s = json.loads(p.read_text()) if p.exists() else {}
    s["discovery_mode"] = mode; p.write_text(json.dumps(s))
NOW = dt.datetime(2026, 12, 24, 9, 0, 0, tzinfo=dt.timezone.utc)


class FixedDT(dt.datetime):
    @classmethod
    def now(cls, tz=None): return NOW if tz else NOW.replace(tzinfo=None)


class FixedD(dt.date):
    @classmethod
    def today(cls): return cls(2026, 12, 24)


import boards  # noqa: E402
import match  # noqa: E402
import requests  # noqa: E402
import run  # noqa: E402

run.datetime, run.date = FixedDT, FixedD
if hasattr(match, "datetime"): match.datetime = FixedDT


def no_network(*a, **k): raise AssertionError("network used in a test")


requests.Session.request = no_network
TITLES = ["IT Support Specialist", "Help Desk Technician I", "Desktop Support Analyst", "Senior Software Engineer", "Registered Nurse", "Data Analyst", "Service Desk Analyst II", "Technical Support Engineer - University Graduate 2027",
          "Associate Business Analyst", "IT Intern - Summer 2027", "Security Systems Technician", "Director, IT", "Network Technician", "Application Support Analyst", "Warehouse Associate"]
PLACES = ["Dallas, TX", "Irving, TX", "Remote - US", "Austin, TX", "New York, NY", "Bangalore, India", "", "3 Locations", "Fort Worth, Texas, United States", "Remote (Canada)", "Hybrid - Plano, TX"]
POSTED = ["2026-12-23", "2026-12-15", "2026-11-20", "2026-05-01", None, "Posted 3 Days Ago"]


def listings(n):
    return [{"id": f"{n}-{i}", "title": TITLES[(n * 3 + i) % len(TITLES)], "location": PLACES[(n + i * 2) % len(PLACES)], "remote": "Remote" in PLACES[(n + i * 2) % len(PLACES)], "url": f"https://jobs.example.com/{n}/jobs/{100000 + n * 50 + i}", "posted": POSTED[(n + i) % len(POSTED)]} for i in range(9)]


def fetch(c, cfg):
    n = int("".join(ch for ch in c["id"] if ch.isdigit()) or 0)
    return (c, cfg, None, "HTTPError: 429") if n % 17 == 0 else (c, cfg, [] if n % 13 == 0 else listings(n), None)


run.fetch = fetch
run.pagewatch = lambda items: {cid: (None, "blocked by bot check") if i % 5 == 0 else (listings(i), None) for i, (cid, _, _) in enumerate(items)}
boards.fetch_board = lambda b: (listings(7), None)
run.main()
