"""This repository is public. Looks for credentials and personal details in three places and fails if it finds any.
  python tests/privacy_check.py             tracked files, including generated results
  python tests/privacy_check.py --history [--since <ref>]   also every version of every file, every commit message and author on every branch
                                            (with --since, only commits that are not already in <ref>)
Put your own private terms (name, email address, phone number, student number), one per line, in the PRIVACY_TERMS environment variable or a
file named with --terms <file>. They are never printed. It reports where and what kind only, never the matched text."""
import gzip
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "checker"))
from v2.guard import SHAPE, TEXT, check_file, private_terms  # noqa: E402

CODE_ONLY = {  # too noisy for job listings, which are full of numbers and employer contact details
    "phone number": re.compile(r"(?<![\d/_.-])\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\d.-])"),
    "email address": re.compile(r"[\w.+-]+@(?!users\.noreply\.github\.com|example\.)(?:[\w-]+\.)+(?:com|edu|org|net|io|gov)\b", re.I),
    "first-person detail": re.compile(r"\b(?:my|his|her) (?:resume|visa|gpa|student id|sponsorship)\b", re.I),
    "password or key in code": re.compile(r"\b(password|passwd|api[_-]?key|secret|access[_-]?token)\b[\"']?\s*[:=]\s*[\"'][^\"'{}$\s]{8,}[\"']", re.I)}
RULES_FILES = ("checker/v2/guard.py", "tests/privacy_check.py", "tests/test_guard.py", "tests/test_integration.py")   # they contain the patterns themselves
OK_AUTHOR = re.compile(r"^(\d+\+)?[\w\[\]-]+@users\.noreply\.github\.com$|^noreply@(github|anthropic)\.com$|^actions@github\.com$", re.I)
terms = private_terms(Path(sys.argv[sys.argv.index("--terms") + 1]).read_text() if "--terms" in sys.argv else None)
found = defaultdict(list)


def git(*a, **k): return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, check=True, **k).stdout


def text_of(data, path):
    if path.endswith(".gz"):
        try: data = gzip.decompress(data)
        except (OSError, EOFError): return None
    try: return data.decode("utf-8")
    except UnicodeDecodeError: return None


def scan(path, data, where):
    t = text_of(data, path)
    if t is None: found[(path, "file that cannot be read as text")].append(where); return
    kinds = [] if path in RULES_FILES else [k for k, rx in TEXT.items() if rx.search(t)]
    if terms and terms.search(t): kinds.append("private term")
    if not path.startswith("results/") and path not in RULES_FILES and not re.search(r"(shadow_|lanes_|details|raw|resolved|companies|seen|opened|items|hop|alt|probe|readers)[\w.]*\.(json|csv)", path): kinds += [k for k, rx in CODE_ONLY.items() if rx.search(t)]
    for k in kinds: found[(path, k)].append(where)


tracked = [f for f in git("ls-files").decode().splitlines()]
for f in tracked:
    if (ROOT / f).exists(): scan(f, (ROOT / f).read_bytes(), "now")
for name in SHAPE:
    p = ROOT / "results/v2" / name
    if name != "ledger" and str(p.relative_to(ROOT)).replace("\\", "/") in tracked:
        for where, kind in check_file(name, json.loads(p.read_text()), terms): found[(f"results/v2/{name}: {where}", kind)].append("now")
n_blobs = n_commits = 0
if "--history" in sys.argv:
    refs = [r for r in git("for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes", "refs/tags").decode().split() if not r.endswith("/HEAD")]
    if "--since" in sys.argv: refs = ["HEAD", "^" + sys.argv[sys.argv.index("--since") + 1]]
    names = {}
    for line in git("rev-list", "--objects", *refs).decode("utf-8", "replace").splitlines():
        h, _, p = line.partition(" ")
        if p: names.setdefault(h, p)
    proc = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for h, p in names.items():
        proc.stdin.write(h.encode() + b"\n"); proc.stdin.flush()
        _, kind, size = proc.stdout.readline().split(); data = proc.stdout.read(int(size)); proc.stdout.read(1)
        if kind == b"blob": n_blobs += 1; scan(p, data, h[:10])
    proc.stdin.close(); proc.wait()
    for rec in git("log", "--format=%h%x1f%ae%x1f%ce%x1f%an%x1f%B%x1e", *refs).decode("utf-8", "replace").split("\x1e"):
        c = rec.strip("\n").split("\x1f")
        if len(c) < 5: continue
        n_commits += 1
        for who in {c[1], c[2]}:
            if not OK_AUTHOR.match(who): found[("commit author", "email address")].append(c[0])
        msg = re.sub(r"(?im)^co-authored-by:.*$", "", c[4])
        for k in [k for k, rx in TEXT.items() if rx.search(msg)] + (["private term"] if terms and (terms.search(msg) or terms.search(c[3])) else []): found[("commit message or author name", k)].append(c[0])
for (path, kind), where in sorted(found.items()):
    w = list(dict.fromkeys(where)); print(f"FOUND {path}: {kind} ({len(w)} version{'s' * (len(w) != 1)}: {', '.join(w[:3])}{'…' if len(w) > 3 else ''})")
print(f"{len(tracked)} files" + (f", {n_blobs} earlier file versions and {n_commits} commits on all branches" if n_commits else "") + f" checked, {len(found)} findings" + ("" if terms else " (no private terms given)"))
sys.exit(bool(found))
