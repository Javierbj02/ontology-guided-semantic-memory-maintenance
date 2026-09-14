"""Compare validator decisions with the expected outcomes of boundary scenarios."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from scenarios.boundary.case_b1_compensated_support import cfg_b1
from scenarios.boundary.case_b2_container_anchor_only import cfg_b2
from scenarios.boundary.case_b3_two_equal_supports import cfg_b3
from scenarios.boundary.case_b4_window_distance_2 import cfg_b4_2
from scenarios.boundary.case_b4_window_distance_3 import cfg_b4_3
from validator.runtime import run_experiment

PROBES = [
    ("B1", cfg_b1, "unexplained",
     "Licensed support occurs and is then undone before the observation"),
    ("B2", cfg_b2, "unexplained",
     "Only stored event touches the container, not the affected object"),
    ("B3", cfg_b3, "explained",
     "Two stored events satisfy every check equally well"),
    ("B4a", cfg_b4_2, "explained",
     "Valid support two steps before the observation"),
    ("B4b", cfg_b4_3, "explained",
     "Same support three steps before the observation"),
]


def main() -> int:
    rows = []
    for probe_id, cfg, expected, description in PROBES:
        result = run_experiment(cfg)
        explanations = result.get("explanations") or []
        selected = getattr(explanations[0], "event_name", None) if explanations else None
        observed = result.get("status")
        rows.append({
            "probe": probe_id,
            "scenario": cfg.scenario_id,
            "description": description,
            "expected": expected,
            "observed": observed,
            "selected_event": selected or "-",
            "agrees": "yes" if observed == expected else "no",
        })

    out = PROJECT_ROOT / "results" / "boundary_probes.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print()
    print("=" * 96)
    print("%-5s %-12s %-12s %-26s %-7s" % ("probe", "expected", "observed", "selected event", "agrees"))
    print("-" * 96)
    for r in rows:
        print("%-5s %-12s %-12s %-26s %-7s"
              % (r["probe"], r["expected"], r["observed"], r["selected_event"], r["agrees"]))
    print("=" * 96)
    print(f"saved: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
