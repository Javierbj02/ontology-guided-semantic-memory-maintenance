"""Probe the admissibility gate with synthetic proposals without calling a model."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark.case_context import get_case_context, list_active_case_ids  # noqa: E402
from benchmark.experiment_runner import run_generation_experiment  # noqa: E402
from project_paths import resolve_project_path  # noqa: E402

# (label, event_class, event_type, participants, location)
PROBES = [
    ("names the affected resource", "DUL.Event", "EventType_ResourceSlippedOff",
     ["PhysicalObject_Medicine1"], None),
    ("resource and robot", "DUL.Event", "EventType_TransportDisturbance",
     ["PhysicalObject_Medicine1", "Agent_Shadow"], "PhysicalPlace_Corridor1"),
    ("container only", "DUL.Event", "EventType_TrayMalfunction",
     ["PhysicalObject_ShadowTray"], None),
    ("agents only", "DUL.Action", "EventType_RobotStopped",
     ["Agent_Shadow", "Agent_Nurse"], None),
    ("invented entity", "DUL.Event", "EventType_ObstacleCollision",
     ["PhysicalObject_Obstacle1"], None),
    ("reproduces the licensed pattern", "DUL.Action", "Task_TakeMedicine",
     ["Agent_Nurse", "PhysicalObject_Medicine1"], "PhysicalPlace_Corridor1"),
]


def _payload(case_id: str, condition: str, probe) -> str:
    label, cls, etype, parts, loc = probe
    candidate = {
        "rank": 1,
        "event_type_label": label,
        "event_type_source": "inferred",
        "participants": parts,
        "location": loc,
        "short_rationale": label,
        "operational_projection": {
            "event_class": cls,
            "event_type": etype,
            "participants": parts,
            "location": loc,
        },
    }
    return json.dumps({"case_id": case_id, "condition": condition,
                       "candidates": [candidate]})


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--family", default="task_failure")
    ap.add_argument("--condition", default="PC1")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    case_ids = list_active_case_ids(args.family)
    if not case_ids:
        print(f"No active cases for family '{args.family}'")
        return 1

    report = {}
    totals = {"adequate": 0, "licensed": 0, "candidates": 0}

    for case_id in case_ids:
        rows = []
        for probe_spec in PROBES:
            label = probe_spec[0]
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                result = run_generation_experiment(
                    _payload(case_id, args.condition, probe_spec))
            if not result.schema_valid:
                print(f"{case_id} / {label}: SCHEMA INVALID -- {result.parse_error}")
                return 2
            probe = result.candidate_results[0].probe_result
            rows.append({"probe": label, "adequate": probe.adequate,
                         "licensed_pattern": probe.licensed_pattern,
                         "status": probe.status})
            totals["candidates"] += 1
            totals["adequate"] += int(probe.adequate)
            totals["licensed"] += int(probe.licensed_pattern)
        report[case_id] = rows

        print(f"\n{case_id}   ({get_case_context(case_id).family})")
        for r in rows:
            flag = "ADEQUATE" if r["adequate"] else "rejected"
            lic = "  [licensed pattern]" if r["licensed_pattern"] else ""
            print(f"    {r['probe']:<34s} {flag}{lic}")

    n = totals["candidates"]
    a = totals["adequate"]
    print("\n" + "=" * 66)
    print(f"adequate: {a}/{n} ({100.0 * a / n:.1f}%)   "
          f"licensed pattern: {totals['licensed']}/{n}")
    if a == 0:
        print("VACUOUS: the gate accepts nothing. Do not spend API calls on this.")
    elif a == n:
        print("VACUOUS: the gate accepts everything. It would not discriminate.")
    else:
        print("The gate discriminates: it accepts some probes and rejects others.")
    print("=" * 66)

    if args.out:
        p = resolve_project_path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"family": args.family, "condition": args.condition,
                                 "totals": totals, "cases": report}, indent=2),
                     encoding="utf-8")
        print(f"written: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
