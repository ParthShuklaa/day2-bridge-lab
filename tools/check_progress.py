"""Check your lab progress and write PROGRESS.md.

Run from the repo root:  python tools/check_progress.py
The same script runs on GitHub on every push (see .github/workflows/progress.yml).
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd, cwd):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300, shell=isinstance(cmd, str))
        return r.returncode == 0, (r.stdout + r.stderr)[-400:]
    except Exception as e:
        return False, str(e)


def check_agent_tests():
    ok, out = run([sys.executable, "-m", "pytest", "-q"], ROOT / "agent")
    m = re.search(r"(\d+) passed", out)
    return ok, f"{m.group(1) if m else 0} passed" if ok else "Python tests failing: cd agent && pytest -q"


def check_api_tests():
    if not shutil.which("npm"):
        return None, "Node not found here (runs on GitHub)"
    if not (ROOT / "api" / "node_modules").exists():
        return None, "run: cd api && npm install"
    ok, out = run("npm test", ROOT / "api")
    m = re.search(r"# pass (\d+)", out)
    return ok, f"{m.group(1) if m else 0} passed" if ok else "Node tests failing: cd api && npm test"


def check_no_env_committed():
    ok, out = run(["git", "ls-files", ".env"], ROOT)
    if not ok:
        return None, "not a git repo yet"
    return out.strip() == "", ".env is not committed" if out.strip() == "" else "remove .env: git rm --cached .env"


def check_no_keys_in_code():
    pattern = re.compile(r"(sk-[A-Za-z0-9]{20,}|api[_-]?key\s*=\s*['\"][A-Za-z0-9]{16,})", re.I)
    hits = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*")
            if p.is_file() and p.suffix in {".py", ".js", ".json", ".md", ".html", ".yml"}
            and "node_modules" not in p.parts and pattern.search(p.read_text(errors="ignore"))]
    return not hits, "no keys found" if not hits else f"possible key in: {', '.join(hits)}"


def exercises():
    text = (ROOT / "EXERCISES.md").read_text(encoding="utf-8")
    answers = re.findall(r"^(?:Answer|Name|Learner ID|The threshold I would ship.*?|Why, in one line):\s*(.*)$", text, re.M)
    done = sum(1 for a in answers if a.strip() and a.strip().upper() != "TODO")
    m = re.search(r"The threshold I would ship.*?:\s*([0-9.]+)", text)
    threshold_ok = bool(m) and 0 < float(m.group(1)) < 1
    return done, len(answers), threshold_ok


def main():
    rows = []
    score = 0
    for name, fn, pts in [("Python agent tests pass", check_agent_tests, 2),
                          ("Express API tests pass", check_api_tests, 2),
                          (".env not committed", check_no_env_committed, 1),
                          ("No keys in code", check_no_keys_in_code, 1)]:
        ok, note = fn()
        got = pts if ok else 0
        score += got if ok is not None else 0
        rows.append((name, "pass" if ok else ("skip" if ok is None else "fail"), f"{got if ok else 0}/{pts}", note))
    done, total, threshold_ok = exercises()
    ex_pts = round(3 * done / total) if total else 0
    rows.append(("EXERCISES.md answered", "pass" if done == total else "todo", f"{ex_pts}/3", f"{done}/{total} answers filled"))
    score += ex_pts
    rows.append(("Threshold chosen (0-1)", "pass" if threshold_ok else "todo", f"{1 if threshold_ok else 0}/1",
                 "number found" if threshold_ok else "write a number like 0.75"))
    score += 1 if threshold_ok else 0

    lines = [f"# Day 2 bridge lab progress: {score}/10", "",
             "| Check | Status | Points | Note |", "| --- | --- | --- | --- |"]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows]
    lines += ["", "Run `python tools/check_progress.py` again after each change, then commit and push."]
    report = "\n".join(lines) + "\n"
    (ROOT / "PROGRESS.md").write_text(report, encoding="utf-8")
    print(report)
    return score


if __name__ == "__main__":
    s = main()
    sys.exit(0 if "--strict" not in sys.argv or s >= 8 else 1)
