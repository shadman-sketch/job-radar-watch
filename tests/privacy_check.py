"""This repository is public. Fails if a tracked file (job results excluded) looks like it holds a credential or personal details.
It reports the file, line and kind only, never the matched text."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = {
    "credential": re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|sk-[A-Za-z0-9-]{20,}|AKIA[0-9A-Z]{16}|xox[abp]-[\w-]{10,}|AIza[\w-]{30,})|-----BEGIN [A-Z ]*PRIVATE KEY|\b(password|passwd|api[_-]?key|secret|access[_-]?token)\b\s*[:=]\s*[\"'][^\"'{}\s]{8,}[\"']", re.I),
    "email address": re.compile(r"[\w.+-]+@(?!users\.noreply\.github\.com)[\w-]+\.(com|edu|org|net|io)\b", re.I),
    "phone number": re.compile(r"(?<![\d/_-])\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\d-])"),
    "candidate detail": re.compile(r"needs_future_sponsorship|expected_graduation|candidate_rules|sponsorship_answer|cpt_or_opt_granted|\bmy (resume|visa|gpa|student id)\b|\bstudent id\b", re.I),
}
SKIP = ("results/", "tests/privacy_check.py")
files = [f for f in subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines() if not f.startswith(SKIP)]
bad = []
for f in files:
    try: text = (ROOT / f).read_text(encoding="utf-8")
    except (UnicodeDecodeError, FileNotFoundError): bad.append((f, 0, "binary file: review by hand")); continue
    for n, line in enumerate(text.splitlines(), 1):
        for kind, rx in RULES.items():
            if rx.search(line): bad.append((f, n, kind))
if any(f.startswith("results/v2/") for f in subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()): bad.append(("results/v2/", 0, "v2 output is committed although v2 is off"))
for b in bad: print("FOUND %s:%s %s" % b)
print(f"{len(files)} files checked, {len(bad)} findings")
sys.exit(bool(bad))
