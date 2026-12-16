"""Trainer tool: score every learner's Day 2 zip in one go.

Usage (from the root of YOUR copy of day2-bridge-lab, with the agent venv active):
    python tools/review_submissions.py <folder with the zips> [--node]

What it does for each zip:
  1. Unzips it into review/<zip name>/ and finds the repo inside.
  2. Copies in the TRUSTED checker and tests from this repo, so a learner can't change how they're scored.
  3. Runs the 10 Day 2 checks (Python tests always; Node tests with --node, which runs npm install per learner).
  4. Flags risky contents (.env, API keys) and pulls out the threshold and router accuracy.
Writes review/summary.csv and review/summary.md, plus review/<name>/PROGRESS.md per learner.

Learners' code is run on your machine, so run this inside a virtual environment, not as admin.
"""
import csv
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRUSTED = ["tools/check_progress.py", "agent/tests/test_agent.py", "api/test/ask.test.js"]


def find_repo(folder: Path):
    for p in [folder, *sorted(folder.rglob("*"))]:
        if p.is_dir() and (p / "agent" / "app.py").exists() and (p / "api" / "server.js").exists():
            return p
    return None


def safe_extract(zpath: Path, dest: Path):
    with zipfile.ZipFile(zpath) as z:
        for m in z.infolist():
            target = (dest / m.filename).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise ValueError(f"unsafe path in zip: {m.filename}")
        z.extractall(dest)


def run_checks(repo: Path, node: bool):
    for rel in TRUSTED:                      # trusted copies overwrite the learner's
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, repo / rel)
    if node and shutil.which("npm") and not (repo / "api" / "node_modules").exists():
        subprocess.run("npm install --silent", cwd=repo / "api", shell=True, capture_output=True, timeout=600)
    out = subprocess.run([sys.executable, str(repo / "tools" / "check_progress.py")], cwd=repo,
                         capture_output=True, text=True, timeout=900)
    return (repo / "PROGRESS.md").read_text(encoding="utf-8") if (repo / "PROGRESS.md").exists() else out.stdout


def parse_progress(md: str):
    score = re.search(r"Day 2 progress: (\d+)/20", md)
    checks = {int(n): pts for n, pts in re.findall(r"^\| (\d+) \|.*?\| (\d|-)/2 \|", md, re.M)}
    return (int(score.group(1)) if score else 0), checks


def flags(repo: Path, zroot: Path):
    found = []
    if any(p.name == ".env" for p in zroot.rglob(".env")):
        found.append(".env included in zip (contains settings, maybe keys)")
    if re.search(r"sk-[A-Za-z0-9]{20,}", "".join(p.read_text(errors="ignore") for p in zroot.rglob("*")
                                                   if p.is_file() and p.suffix in {".py", ".js", ".env", ".md", ".json"}
                                                   and "node_modules" not in p.parts)):
        found.append("possible API key in files")
    if not (repo / "reports" / "day2_comparison.csv").exists():
        found.append("no comparison CSV")
    return "; ".join(found)


def facts(repo: Path):
    t = re.search(r"confidence_threshold:\s*([0-9.]+)", (repo / "agent" / "router.yaml").read_text()) \
        if (repo / "agent" / "router.yaml").exists() else None
    acc = ""
    s = repo / "reports" / "day2_summary.json"
    if s.exists():
        try:
            d = json.loads(s.read_text())
            acc = f"{d.get('router_accuracy', 0):.0%} router, {d.get('router_share_on_slm', 0):.0%} on SLM"
        except Exception:
            acc = "summary unreadable"
    note = (repo / "docs" / "decision_note.md")
    note_state = "missing"
    if note.exists():
        text = note.read_text(encoding="utf-8")
        note_state = "template not filled" if "STATUS: TEMPLATE" in text else f"{len(text.split())} words"
    return (t.group(1) if t else "?"), acc, note_state


def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    src = Path(sys.argv[1]).expanduser()
    node = "--node" in sys.argv
    out = ROOT / "review"
    out.mkdir(exist_ok=True)
    rows = []
    zips = sorted(src.rglob("*.zip"))
    # Learners may also have uploaded plain folders: any folder holding agent/app.py + api/server.js
    folders = sorted({p.parent.parent for p in src.rglob("app.py")
                      if p.parent.name == "agent" and (p.parent.parent / "api" / "server.js").exists()
                      and "node_modules" not in p.parts})
    print(f"Found {len(zips)} zip(s) and {len(folders)} unzipped project folder(s) in {src}\n")
    items = [(z, True) for z in zips] + [(f, False) for f in folders]
    for z, is_zip in items:
        if is_zip:
            # learner folders (e.g. SharePoint 'Anant Srivastava/day2.zip') give the name; else the zip name
            raw = z.stem if z.parent == src else f"{z.parent.name}_{z.stem}"
        else:
            rel = z.relative_to(src).parts
            raw = rel[0] if rel else z.name
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", raw)
        dest = out / name
        shutil.rmtree(dest, ignore_errors=True)
        dest.mkdir(parents=True)
        row = {"learner": name, "score /20": 0, "band": "", "threshold": "", "router": "", "decision note": "",
               **{f"check {i}": "" for i in range(1, 11)}, "flags": ""}
        try:
            if is_zip:
                safe_extract(z, dest)
            else:
                shutil.copytree(z, dest / z.name, dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns("node_modules", ".venv", "venv", ".git", "__pycache__"))
            repo = find_repo(dest)
            if not repo:
                row["flags"] = "repo not found in zip (agent/app.py + api/server.js missing)"
            else:
                row["flags"] = flags(repo, dest)
                md = run_checks(repo, node)
                (dest / "PROGRESS.md").write_text(md, encoding="utf-8")
                score, checks = parse_progress(md)
                row["score /20"] = score
                row.update({f"check {n}": v for n, v in checks.items()})
                row["threshold"], row["router"], row["decision note"] = facts(repo)
        except Exception as e:
            row["flags"] = f"error: {e}"
        s = row["score /20"]
        row["band"] = "on track" if s >= 17 else ("gaps" if s >= 12 else "at risk")
        rows.append(row)
        print(f"{name:35} {s:>2}/20  {row['band']:9} {row['flags']}")

    with open(out / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["learner"])
        w.writeheader(); w.writerows(rows)
    cols = ["learner", "score /20", "band", "threshold", "router", "decision note", "flags"]
    md = ["# Day 2 review", "", "| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
    md += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    if not node:
        md += ["", "Check 5 (Express tests) is skipped without --node; scores out of 20 then max out at 18."]
    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nWrote {out / 'summary.csv'} and {out / 'summary.md'}")


if __name__ == "__main__":
    main()
