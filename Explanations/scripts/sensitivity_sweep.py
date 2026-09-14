"""Sweep candidate windows and ablate validation conjuncts for both discrepancy families."""

from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import sys
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark.policy import OBJECT_LOSS_POLICY, TASK_FAILURE_POLICY  # noqa: E402
from project_paths import resolve_project_path  # noqa: E402
from scenarios.run_causal_validation_benchmark import CASES as OBJECT_LOSS_CASES  # noqa: E402
from scenarios.run_task_failure_benchmark import CASES as TASK_FAILURE_CASES  # noqa: E402
from validator.runtime import ExperimentConfig, run_experiment  # noqa: E402

FAMILIES = {
    "object_loss": {"cases": OBJECT_LOSS_CASES, "policy": OBJECT_LOSS_POLICY,
                    "label": "V1-V6"},
    "task_failure": {"cases": TASK_FAILURE_CASES, "policy": TASK_FAILURE_POLICY,
                     "label": "W1-W6"},
}


def _clone(cfg, policy):
    new = ExperimentConfig(
        ontology_path=cfg.ontology_path,
        steps=copy.deepcopy(cfg.steps),
        extra_ontology_paths=list(getattr(cfg, "extra_ontology_paths", [])),
        enable_reasoner=getattr(cfg, "enable_reasoner", True),
        strict_object_loss_mode=getattr(cfg, "strict_object_loss_mode", False),
        policy=policy,
    )
    new.scenario_id = getattr(cfg, "scenario_id", None)
    return new


def run_benchmark(family: str, policy) -> dict:
    spec = FAMILIES[family]
    passes, selected = [], []
    for case in spec["cases"]:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            result = run_experiment(_clone(case["cfg"], policy))
        actual = result["status"]
        passes.append("yes" if actual == case["expected"] else "no")
        selected.append(result["explanations"][0].event_name
                        if result["explanations"] else "-")
    score = sum(1 for p in passes if p == "yes")
    return {"score": f"{score}/{len(passes)}", "passes": passes,
            "selected": selected}


def variants(family: str):
    base = FAMILIES[family]["policy"]
    out = [("deployed", base)]

    for w in (1, 2, 3, 5, -1):
        label = "window = no bound" if w < 0 else f"window = {w}"
        if w == base.candidate_window:
            label += " (deployed)"
        out.append((label, replace(base, candidate_window=w)))

    out += [
        ("C_loc off", replace(base, support_requires_spatial=False)),
        ("C_mech off", replace(base, support_requires_event_type=False)),
        ("C_link off", replace(base, support_requires_link=False)),
        ("C_part anchor swapped", replace(
            base,
            support_anchor=("shared_participant"
                            if base.support_anchor == "affected_entity"
                            else "affected_entity"))),
        ("C_part resource filter off", replace(base, shared_resource_class="")),
    ]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    report = {}
    labels = [label for label, _ in variants("object_loss")]

    for family in FAMILIES:
        report[family] = {}
        for label, policy in variants(family):
            report[family][label] = run_benchmark(family, policy)

    v_label = FAMILIES["object_loss"]["label"]
    w_label = FAMILIES["task_failure"]["label"]
    print(f"{'variant':<30} {v_label:<8} {w_label:<8} same?")
    print("-" * 60)
    for label in labels:
        a = report["object_loss"][label]
        b = report["task_failure"][label]
        same = "yes" if a["passes"] == b["passes"] else "NO"
        print(f"{label:<30} {a['score']:<8} {b['score']:<8} {same}")

    print("\npass patterns where the two families differ:")
    any_diff = False
    for label in labels:
        a = report["object_loss"][label]
        b = report["task_failure"][label]
        if a["passes"] != b["passes"]:
            any_diff = True
            print(f"  {label}")
            print(f"    {v_label}: {' '.join(a['passes'])}")
            print(f"    {w_label}: {' '.join(b['passes'])}")
    if not any_diff:
        print("  none")

    if args.out:
        p = resolve_project_path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nwritten: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
