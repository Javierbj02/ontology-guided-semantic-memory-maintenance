"""Run the W1-W6 task-execution failure benchmark."""

import csv
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from project_paths import resolve_project_path
from scenarios.case_w1 import cfg_w1
from scenarios.case_w2 import cfg_w2
from scenarios.case_w3 import cfg_w3
from scenarios.case_w4 import cfg_w4
from scenarios.case_w5 import cfg_w5
from scenarios.case_w6 import cfg_w6
from validator.runtime import run_experiment

CASES = [
    {
        "case_id": "W1",
        "scenario": "case_w1_supported_task_failure",
        "description": "Failed delivery with a prior event withdrawing the required resource",
        "conjunct": "complete valid support",
        "expected": "explained",
        "cfg": cfg_w1,
    },
    {
        "case_id": "W2",
        "scenario": "case_w2_supported_with_distractor",
        "description": "Same valid event plus a distractor sharing only the agents",
        "conjunct": "robustness to distractor evidence",
        "expected": "explained",
        "cfg": cfg_w2,
    },
    {
        "case_id": "W3",
        "scenario": "case_w3_unsupported_task_failure",
        "description": "Observed failure with no candidate event",
        "conjunct": "missing support",
        "expected": "unexplained",
        "cfg": cfg_w3,
    },
    {
        "case_id": "W4",
        "scenario": "case_w4_unrelated_resource",
        "description": "Prior event withdraws a resource the failed action did not use",
        "conjunct": "C_part (shared resource)",
        "expected": "unexplained",
        "cfg": cfg_w4,
    },
    {
        "case_id": "W5",
        "scenario": "case_w5_support_outside_window",
        "description": "Valid support three steps before the observation",
        "conjunct": "C_temp",
        "expected": "unexplained",
        "cfg": cfg_w5,
    },
    {
        "case_id": "W6",
        "scenario": "case_w6_missing_operational_typing",
        "description": "Event involves the resource but has no task anchoring",
        "conjunct": "C_mech",
        "expected": "unexplained",
        "cfg": cfg_w6,
    },
]


def extract_step_total(timing):
    vals = [dt for label, dt in timing if label.endswith(":step_total")]
    return round(sum(vals), 4) if vals else None


def main():
    rows = []

    for case in CASES:
        result = run_experiment(case["cfg"])
        actual = result["status"]
        selected = (result["explanations"][0].event_name
                    if result["explanations"] else "-")
        failure = " | ".join(result["errors"]) if result["errors"] else "-"

        rows.append({
            "Case": case["case_id"],
            "Scenario": case["scenario"],
            "Description": case["description"],
            "Conjunct tested": case["conjunct"],
            "Expected": case["expected"],
            "Actual": actual,
            "Pass": "yes" if actual == case["expected"] else "no",
            "Selected event": selected,
            "Failure reason": failure,
            "Runtime (s)": extract_step_total(result["timing"]),
        })

    out_dir = resolve_project_path("results")
    out_dir.mkdir(exist_ok=True)

    csv_path = out_dir / "task_failure_benchmark.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    md_path = out_dir / "task_failure_benchmark.md"
    with md_path.open("w", encoding="utf-8") as f:
        headers = list(rows[0].keys())
        f.write("| " + " | ".join(headers) + " |\n")
        f.write("|" + "|".join(["---"] * len(headers)) + "|\n")
        for row in rows:
            f.write("| " + " | ".join(str(row[h]) for h in headers) + " |\n")

    passed = sum(1 for r in rows if r["Pass"] == "yes")
    print(f"\ntask-failure benchmark: {passed}/{len(rows)}")
    for r in rows:
        print(f"  {r['Case']}  expected {r['Expected']:<11s} "
              f"actual {r['Actual']:<11s} {r['Pass']:>3s}   {r['Selected event']}")
    print(f"\nSaved: {csv_path}")
    print(f"Saved: {md_path}")


if __name__ == "__main__":
    main()
