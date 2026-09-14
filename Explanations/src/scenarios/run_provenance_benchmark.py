"""Run the two-round provenance benchmark using a stored proposal, without model calls."""

import csv
import json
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
from scenarios.provenance_lifecycle import (
    COMMITTED_SNAPSHOT,
    SNAPSHOT_DIR,
    apply_transition,
    build_round1_cfg,
    build_round2_cfg,
    proposal_event_id,
    read_status,
)
from validator.runtime import run_experiment

CONTROL_SNAPSHOT = SNAPSHOT_DIR + "/memory_without_proposal.owl"
CONFIRMED_SNAPSHOT = SNAPSHOT_DIR + "/memory_after_confirmation.owl"
RETRACTED_SNAPSHOT = SNAPSHOT_DIR + "/memory_after_retraction.owl"


def selected(result):
    exps = result.get("explanations") or []
    return exps[0].event_name if exps else "-"


def blocked_events(result):
    return sorted({
        entry.get("event")
        for entry in result.get("gate_trace") or []
        if entry.get("blocked_by_provenance")
    })


def main() -> int:
    event_id = proposal_event_id()
    print("=" * 72)
    print("Round 1: propose, validate, commit")
    print("=" * 72)
    round1 = run_experiment(build_round1_cfg())

    if round1["status"] != "explained":
        print("ABORTED: the proposal was not admissible in round 1; there is "
              "nothing to commit. status=%s" % round1["status"])
        return 1
    if selected(round1) != event_id:
        print("ABORTED: round 1 was explained by %s, not by the proposal"
              % selected(round1))
        return 1
    print("[Round 1] proposal %s admitted and committed" % event_id)
    print("[Round 1] generated assertions in memory: %s"
          % round1.get("committed_generated"))

    print()
    print("=" * 72)
    print("Control: the same memory committed without the proposal")
    print("=" * 72)
    control = run_experiment(build_round1_cfg(CONTROL_SNAPSHOT,
                                              with_proposal=False))
    if control["status"] != "unexplained":
        print("ABORTED: the control round was %s, so CG1 is not "
              "validation-negative and the comparison means nothing"
              % control["status"])
        return 1
    print("[Control] first round unexplained, as CG1 is designed to be")

    print()
    print("=" * 72)
    print("Lifecycle transitions applied between the rounds")
    print("=" * 72)
    apply_transition(COMMITTED_SNAPSHOT, CONFIRMED_SNAPSHOT, event_id, "observe")
    apply_transition(COMMITTED_SNAPSHOT, RETRACTED_SNAPSHOT, event_id, "retract")

    conditions = [
        {
            "case_id": "P0",
            "description": "control: nothing was committed",
            "memory": CONTROL_SNAPSHOT,
            "enforce": False,
            "expected": "unexplained",
        },
        {
            "case_id": "P1",
            "description": "provenance recorded, not enforced",
            "memory": COMMITTED_SNAPSHOT,
            "enforce": False,
            "expected": "explained",
        },
        {
            "case_id": "P2",
            "description": "provenance enforced, proposal provisional",
            "memory": COMMITTED_SNAPSHOT,
            "enforce": True,
            "expected": "unexplained",
        },
        {
            "case_id": "P3",
            "description": "proposal independently observed between rounds",
            "memory": CONFIRMED_SNAPSHOT,
            "enforce": True,
            "expected": "explained",
        },
        {
            "case_id": "P4",
            "description": "proposal retracted between rounds",
            "memory": RETRACTED_SNAPSHOT,
            "enforce": True,
            "expected": "unexplained",
        },
        {
            "case_id": "P5",
            "description": "not enforced, discrepancy beyond the window",
            "memory": COMMITTED_SNAPSHOT,
            "enforce": False,
            "delay": 3,
            "expected": "unexplained",
        },
        {
            "case_id": "P6",
            "description": "not enforced, beyond the window, no window bound",
            "memory": COMMITTED_SNAPSHOT,
            "enforce": False,
            "delay": 3,
            "window": -1,
            "expected": "explained",
        },
    ]

    rows = []
    for cond in conditions:
        print()
        print("=" * 72)
        print("Round 2 / %s: %s" % (cond["case_id"], cond["description"]))
        print("=" * 72)
        provenance, status = read_status(cond["memory"], event_id)
        cfg = build_round2_cfg(
            scenario_id="%s_second_round" % cond["case_id"],
            memory_path=cond["memory"],
            enforce_provenance=cond["enforce"],
            delay=cond.get("delay", 0),
            candidate_window=cond.get("window"),
        )
        result = run_experiment(cfg)
        actual = result["status"]
        rows.append({
            "Case": cond["case_id"],
            "Description": cond["description"],
            "Provenance": provenance or "-",
            "Status": status or "-",
            "Enforced": "yes" if cond["enforce"] else "no",
            "Delay": cond.get("delay", 0),
            "Window": cond.get("window", cfg.policy.candidate_window),
            "Expected": cond["expected"],
            "Actual": actual,
            "Pass": "yes" if actual == cond["expected"] else "no",
            "Support used": selected(result),
            "Blocked by provenance": ", ".join(blocked_events(result)) or "-",
        })

    out_dir = resolve_project_path("results")
    out_dir.mkdir(exist_ok=True)

    csv_path = out_dir / "provenance_benchmark.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    md_path = out_dir / "provenance_benchmark.md"
    with md_path.open("w", encoding="utf-8") as f:
        headers = list(rows[0].keys())
        f.write("| " + " | ".join(headers) + " |\n")
        f.write("|" + "|".join(["---"] * len(headers)) + "|\n")
        for row in rows:
            f.write("| " + " | ".join(str(row[h]) for h in headers) + " |\n")

    json_path = out_dir / "provenance_benchmark.json"
    json_path.write_text(json.dumps({
        "proposal_event": event_id,
        "proposal_source": "outputs/generation_suite/CG1_base_loss_clean/PC1/run_10",
        "rows": rows,
    }, indent=2), encoding="utf-8")

    print()
    print("=" * 72)
    passed = sum(1 for r in rows if r["Pass"] == "yes")
    print("provenance benchmark: %d/%d as expected" % (passed, len(rows)))
    for r in rows:
        print("  %-3s %-46s %-11s %s"
              % (r["Case"], r["Description"], r["Actual"], r["Support used"]))
    print("Saved: %s" % csv_path)
    print("Saved: %s" % md_path)
    print("Saved: %s" % json_path)
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
