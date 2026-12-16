"""Day 2: compare the SLM, the LLM and the router on your 20 labelled questions.

Run from the agent folder:  python compare.py
Writes ../reports/day2_comparison.csv (20 rows) and ../reports/day2_summary.json.
Change confidence_threshold in router.yaml and run it again to see the trade-off.
"""
import csv
import json
from pathlib import Path

import app as agent

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parent / "reports"


def main():
    questions = [json.loads(l) for l in (HERE / "questions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    limit = agent.threshold()
    rows = []
    for q in questions:
        s = agent.classify("slm", q["question"])
        l = agent.classify("llm", q["question"])
        r = agent.route(q["question"], limit)
        router_cost = s[6] + (l[6] if r["route"] == "llm_fallback" else 0)
        router_latency = s[5] + (l[5] if r["route"] == "llm_fallback" else 0)
        rows.append({
            "id": q["id"], "difficulty": q["difficulty"], "question": q["question"], "expected": q["label"],
            "slm_label": s[0], "slm_confidence": s[1], "slm_correct": int(s[0] == q["label"]),
            "slm_latency_ms": s[5], "slm_cost_usd": round(s[6], 8),
            "llm_label": l[0], "llm_correct": int(l[0] == q["label"]),
            "llm_latency_ms": l[5], "llm_cost_usd": round(l[6], 8),
            "router_model": r["route"], "router_label": r["result"][0],
            "router_correct": int(r["result"][0] == q["label"]),
            "router_latency_ms": router_latency, "router_cost_usd": round(router_cost, 8),
        })
    REPORTS.mkdir(exist_ok=True)
    with open(REPORTS / "day2_comparison.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    n = len(rows)
    avg = lambda k: round(sum(r[k] for r in rows) / n, 3)
    total = lambda k: round(sum(r[k] for r in rows), 8)
    summary = {
        "mode": agent.MODE, "threshold": limit, "questions": n,
        "slm_accuracy": avg("slm_correct"), "llm_accuracy": avg("llm_correct"), "router_accuracy": avg("router_correct"),
        "router_share_on_slm": round(sum(r["router_model"] == "slm" for r in rows) / n, 3),
        "slm_avg_latency_ms": avg("slm_latency_ms"), "llm_avg_latency_ms": avg("llm_latency_ms"),
        "router_avg_latency_ms": avg("router_latency_ms"),
        "slm_cost_usd_20q": total("slm_cost_usd"), "llm_cost_usd_20q": total("llm_cost_usd"),
        "router_cost_usd_20q": total("router_cost_usd"),
    }
    (REPORTS / "day2_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"Threshold {limit} | mode {agent.MODE} | latency and cost are simulated in mock mode\n")
    print(f"{'':8}{'accuracy':>10}{'avg latency ms':>16}{'cost 20q (USD)':>16}")
    for k in ["slm", "llm", "router"]:
        print(f"{k:8}{summary[k + '_accuracy']:>10.0%}{summary[k + '_avg_latency_ms']:>16.0f}{summary[k + '_cost_usd_20q']:>16.6f}")
    print(f"\nRouter kept {summary['router_share_on_slm']:.0%} of questions on the SLM.")
    wrong = [r["id"] for r in rows if not r["router_correct"]]
    print("Router mistakes:", ", ".join(wrong) if wrong else "none")
    print("\nWrote reports/day2_comparison.csv and reports/day2_summary.json")


if __name__ == "__main__":
    main()
