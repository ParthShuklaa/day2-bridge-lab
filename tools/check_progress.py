"""Day 2 progress check: the same 10 checks as the Day 2 evaluation, scored 0 / 1 / 2 each (out of 20).

Run from the repo root:  python tools/check_progress.py
Writes PROGRESS.md. The same script runs on GitHub on every push (Actions tab).
"""
import csv
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd, cwd):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300, shell=isinstance(cmd, str))
        return r.returncode == 0, r.stdout + r.stderr
    except Exception as e:
        return False, str(e)


def pytest_one(name):
    ok, out = run([sys.executable, "-m", "pytest", "-q", "-k", name], ROOT / "agent")
    return (2, "pass") if ok else (0, f"failing: cd agent && pytest -q -k {name}")


def check_csv():
    p = ROOT / "reports" / "day2_comparison.csv"
    if not p.exists():
        return 0, "missing: cd agent && python compare.py"
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    return (2, "20 rows") if len(rows) == 20 else (1, f"{len(rows)} rows, expected 20")


def check_api():
    if not shutil.which("npm"):
        return None, "Node not found here (runs on GitHub)"
    if not (ROOT / "api" / "node_modules").exists():
        return None, "run: cd api && npm install"
    ok, _ = run("npm test", ROOT / "api")
    return (2, "pass") if ok else (0, "failing: cd api && npm test")


def note():
    p = ROOT / "docs" / "decision_note.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def check_note(words, label):
    text = note()
    if not text:
        return 0, "docs/decision_note.md missing"
    if "STATUS: TEMPLATE" in text:
        return 0, "fill in the note and delete the STATUS: TEMPLATE line"
    missing = [w for w in words if w not in text.lower()]
    has_numbers = len(re.findall(r"\d+(\.\d+)?\s*%|\b0\.\d+\b|\b\d{2,}\b", text)) >= 3
    if missing:
        return 1, f"mention: {', '.join(missing)}"
    if not has_numbers:
        return 1, f"{label}: add numbers from your CSV"
    return 2, label


def check_threshold_justified():
    score, msg = check_note(["threshold"], "threshold explained")
    if score < 2:
        return score, msg
    t = re.search(r"confidence_threshold:\s*([0-9.]+)", (ROOT / "agent" / "router.yaml").read_text())
    return (2, f"threshold {t.group(1)} explained") if t else (1, "router.yaml has no confidence_threshold")


def check_no_keys():
    ok, out = run(["git", "ls-files", ".env"], ROOT)
    if ok and out.strip():
        return 0, ".env is committed: git rm --cached .env"
    pattern = re.compile(r"(sk-[A-Za-z0-9]{20,}|api[_-]?key\s*[=:]\s*['\"][A-Za-z0-9]{16,})", re.I)
    hits = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*")
            if p.is_file() and p.suffix in {".py", ".js", ".json", ".md", ".html", ".yml", ".yaml"}
            and "node_modules" not in p.parts and pattern.search(p.read_text(errors="ignore"))]
    return (2, "no keys found") if not hits else (0, f"possible key in: {', '.join(hits)}")


def check_page_shows_model():
    html = (ROOT / "api" / "public" / "index.html").read_text(encoding="utf-8")
    return (2, "badge shows model") if "d.model" in html and "badge" in html else (0, "page must show which model answered")


CHECKS = [
    (1, "Models switch by base_url only", lambda: pytest_one("base_url")),
    (2, "reports/day2_comparison.csv has 20 rows", check_csv),
    (3, "Router labels at least 80% correctly", lambda: pytest_one("router_accuracy")),
    (4, "Hard and off-topic questions fall back to the LLM", lambda: pytest_one("fall_back")),
    (5, "Express /api/ask returns model, tokens, latency", check_api),
    (6, "Decision note cites accuracy, latency, cost", lambda: check_note(["accuracy", "latency", "cost"], "numbers cited")),
    (7, "Router threshold justified", check_threshold_justified),
    (8, "Temperature and token effects explained", lambda: check_note(["temperature", "token"], "explained")),
    (9, "No keys in code (.env only)", check_no_keys),
    (10, "Page shows which model answered", check_page_shows_model),
]


def main():
    lines, score = [], 0
    for n, name, fn in CHECKS:
        pts, msg = fn()
        status = "skip" if pts is None else ("pass" if pts == 2 else ("partial" if pts == 1 else "fail"))
        score += pts or 0
        lines.append(f"| {n} | {name} | {status} | {pts if pts is not None else '-'}/2 | {msg} |")
    report = "\n".join([f"# Day 2 progress: {score}/20", "",
                        "| # | Check | Status | Points | What to do |", "| --- | --- | --- | --- | --- |", *lines, "",
                        "Bands: 17-20 on track · 12-16 gaps · 0-11 at risk. Optional exercises: EXERCISES.md"]) + "\n"
    (ROOT / "PROGRESS.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
