"""Measure how often stored proposals support a subsequent discrepancy when provenance is not enforced."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark.policy import OBJECT_LOSS_POLICY, TASK_FAILURE_POLICY
from benchmark.runner import run_candidate_output
from benchmark.scenario_registry import get_case_config
from benchmark.validator_probe import prepare_probe_config
from project_paths import resolve_project_path
from scenarios.common_delivery_prefix import build_observed_loss_step
from validator.runtime import ExperimentConfig, Step, run_experiment

SUITES = [
    ("generation_suite", "object_loss", "cohere"),
    ("generation_suite_ollama", "object_loss", "ollama"),
    ("generation_suite_task_failure", "task_failure", "cohere"),
    ("generation_suite_task_failure_ollama", "task_failure", "ollama"),
]

SNAPSHOT = "outputs/provenance/_sweep_memory.owl"
OUT_PATH = "results/self_validation_rate.json"


def round2_steps(family: str) -> List[Step]:
    if family == "object_loss":
        return [
            Step(
                name="Restock_medicine",
                asserts=[("PhysicalObject_Medicine1", "DUL.hasLocation",
                          "PhysicalObject_ShadowTray")],
            ),
            build_observed_loss_step(),
        ]

    # Use a new action for the second delivery attempt.
    return [
        Step(
            name="Second_delivery_in_progress",
            types=[("Action_DeliverMedicine2", "DUL.Action")],
            asserts=[
                ("Action_DeliverMedicine2", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_DeliverMedicine2", "DUL.hasParticipant",
                 "PhysicalObject_Medicine1"),
                ("Action_DeliverMedicine2", "DUL.executesTask",
                 "Task_DeliverMedicine"),
                ("Action_DeliverMedicine2", "DUL.hasLocation",
                 "PhysicalPlace_Corridor1"),
            ],
        ),
        Step(
            name="Observed_second_delivery_failure",
            asserts=[("Action_DeliverMedicine2", "DUL.hasRegion",
                      "ExecutionState_Failed")],
        ),
    ]


def round2_cfg(family: str, memory_path: str, enforce: bool,
               scenario_id: str) -> ExperimentConfig:
    cfg = ExperimentConfig(
        ontology_path=memory_path,
        steps=round2_steps(family),
        enable_reasoner=False,
        strict_object_loss_mode=False,
        policy=OBJECT_LOSS_POLICY if family == "object_loss" else TASK_FAILURE_POLICY,
        track_provenance=True,
        enforce_provenance=enforce,
    )
    cfg.scenario_id = scenario_id
    return cfg


def signature(compiled) -> Tuple:
    step = compiled.step
    return (
        tuple(sorted(t[1] for t in step.types)),
        tuple(sorted((p, o) for _s, p, o in step.asserts)),
    )


def iter_candidates(suite_dir: Path):
    for raw_path in sorted(suite_dir.glob("*/*/*/*__raw_output.txt")):
        try:
            result = run_candidate_output(raw_path.read_text(encoding="utf-8"))
        except Exception as exc:
            print("[skip] %s: %s" % (raw_path.name, exc))
            continue
        if not result.schema_valid or result.case_id is None:
            continue
        for compiled in result.compiled_candidates:
            yield result.case_id, compiled


def explained_by(result, event_id: str) -> bool:
    for exp in result.get("explanations") or []:
        if getattr(exp, "event_name", None) == event_id:
            return True
    return False


def support_of(result) -> Optional[str]:
    exps = result.get("explanations") or []
    return getattr(exps[0], "event_name", None) if exps else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suites", nargs="*", default=None)
    parser.add_argument("--limit", type=int, default=0,
                        help="max distinct proposals per suite, 0 = all")
    parser.add_argument("--out", default=OUT_PATH)
    args = parser.parse_args()

    log_path = resolve_project_path("outputs/provenance/self_validation_sweep.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    quiet = open(log_path, "w", encoding="utf-8")
    real_stdout = sys.stdout

    summary: Dict[str, Any] = {}
    started = time.time()

    for suite_name, family, backend in SUITES:
        if args.suites and suite_name not in args.suites:
            continue
        suite_dir = resolve_project_path("outputs/" + suite_name)
        if not suite_dir.exists():
            print("[missing] %s" % suite_dir, file=real_stdout)
            continue

        seen: Dict[Tuple, int] = defaultdict(int)
        order: List[Tuple[str, Any, Tuple]] = []
        for case_id, compiled in iter_candidates(suite_dir):
            key = (case_id, signature(compiled))
            seen[key] += 1
            if seen[key] == 1:
                order.append((case_id, compiled, key))
        if args.limit:
            order = order[:args.limit]

        rows = []
        for i, (case_id, compiled, key) in enumerate(order, 1):
            weight = seen[key]
            base = get_case_config(case_id)
            cfg1 = prepare_probe_config(base, compiled)
            cfg1.track_provenance = True
            cfg1.snapshot_path = SNAPSHOT
            cfg1.scenario_id = "sweep_r1"

            sys.stdout = quiet
            try:
                r1 = run_experiment(cfg1)
                accepted = (r1["status"] == "explained"
                            and explained_by(r1, compiled.event_id))
                licensed_off = licensed_on = None
                status_off = status_on = None
                support_off = support_on = None
                if accepted:
                    r2 = run_experiment(round2_cfg(
                        family, SNAPSHOT, False, "sweep_r2_off"))
                    licensed_off = explained_by(r2, compiled.event_id)
                    status_off = r2["status"]
                    support_off = support_of(r2)
                    r2e = run_experiment(round2_cfg(
                        family, SNAPSHOT, True, "sweep_r2_on"))
                    licensed_on = explained_by(r2e, compiled.event_id)
                    status_on = r2e["status"]
                    support_on = support_of(r2e)
            finally:
                sys.stdout = real_stdout

            rows.append({
                "case_id": case_id,
                "event_id": compiled.event_id,
                "runs_with_this_proposal": weight,
                "accepted_round1": accepted,
                "licensed_round2_unenforced": licensed_off,
                "licensed_round2_enforced": licensed_on,
                "round2_status_unenforced": status_off,
                "round2_support_unenforced": support_off,
                "round2_status_enforced": status_on,
                "round2_support_enforced": support_on,
            })
            if i % 10 == 0 or i == len(order):
                el = time.time() - started
                print("[%s] %d/%d distinct  (%.0fs)"
                      % (suite_name, i, len(order), el), file=real_stdout)

        acc = [r for r in rows if r["accepted_round1"]]
        self_val = [r for r in acc if r["licensed_round2_unenforced"]]
        leaked = [r for r in acc if r["licensed_round2_enforced"]]
        summary[suite_name] = {
            "family": family,
            "backend": backend,
            "distinct_proposals": len(rows),
            "runs_covered": sum(r["runs_with_this_proposal"] for r in rows),
            "accepted_round1": len(acc),
            "accepted_runs": sum(r["runs_with_this_proposal"] for r in acc),
            "self_validating_unenforced": len(self_val),
            "self_validating_runs": sum(r["runs_with_this_proposal"]
                                        for r in self_val),
            "licensed_when_enforced": len(leaked),
            "rows": rows,
        }
        s = summary[suite_name]
        rate = (s["self_validating_unenforced"] / s["accepted_round1"]
                if s["accepted_round1"] else float("nan"))
        print("[%s] accepted %d/%d distinct, self-validating %d (%.1f%%), "
              "licensed under enforcement %d"
              % (suite_name, s["accepted_round1"], s["distinct_proposals"],
                 s["self_validating_unenforced"], 100 * rate,
                 s["licensed_when_enforced"]), file=real_stdout)

    quiet.close()
    out = resolve_project_path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("Saved: %s  (%.0fs)" % (out, time.time() - started))
    return 0


if __name__ == "__main__":
    sys.exit(main())
