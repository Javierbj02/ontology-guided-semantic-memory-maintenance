"""Rescore stored task-failure proposals under resource-only and unrestricted participant policies."""

from __future__ import annotations

import argparse
import collections
import contextlib
import copy
import glob
import io
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from benchmark import experiment_runner, scenario_registry  # noqa: E402
from benchmark.experiment_runner import run_generation_experiment  # noqa: E402
from benchmark.policy import TASK_FAILURE_POLICY  # noqa: E402
from project_paths import resolve_project_path  # noqa: E402
from validator.runtime import ExperimentConfig  # noqa: E402

SUITES = {
    "command-a-03-2025": "outputs/generation_suite_task_failure",
    "gemma4:31b": "outputs/generation_suite_task_failure_ollama",
}
CONDITIONS = ("PC1", "PC2", "PC3")

VARIANTS = {
    "deployed (shared resource)": {},
    "permissive (any shared participant)": {
        "adequacy_anchor": "shared_participant",
        "adequacy_resource_class": "",
    },
}


def _install(policy_overrides):
    original = scenario_registry.get_case_config

    def patched(case_id):
        cfg = original(case_id)
        pol = getattr(cfg, "policy", None)
        if pol is not None and policy_overrides:
            pol = replace(pol, **policy_overrides)
        new = ExperimentConfig(
            ontology_path=cfg.ontology_path,
            steps=copy.deepcopy(cfg.steps),
            extra_ontology_paths=list(getattr(cfg, "extra_ontology_paths", [])),
            enable_reasoner=getattr(cfg, "enable_reasoner", True),
            strict_object_loss_mode=getattr(cfg, "strict_object_loss_mode", False),
            policy=pol,
        )
        new.scenario_id = getattr(cfg, "scenario_id", None)
        return new

    experiment_runner.get_case_config = patched
    return original


def _restore(original):
    experiment_runner.get_case_config = original


def _raw_files(suite_dir: str):
    pattern = os.path.join(str(resolve_project_path(suite_dir)),
                           "WG*", "PC*", "run_*", "*__raw_output.txt")
    for path in sorted(glob.glob(pattern)):
        parts = path.split(os.sep)
        yield parts[-4], parts[-3], path


def score(suite_dir: str, overrides) -> dict:
    original = _install(overrides)
    try:
        by_cond = collections.defaultdict(lambda: [0, 0, 0, 0])   # runs, valid runs, candidates, adequate candidates
        by_case = collections.defaultdict(lambda: [0, 0])
        licensed = 0
        for case, cond, path in _raw_files(suite_dir):
            raw = Path(path).read_text(encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                result = run_generation_experiment(raw)
            by_cond[cond][0] += 1
            if not result.schema_valid:
                continue
            probes = [c.probe_result for c in result.candidate_results]
            n = len(probes)
            a = sum(1 for p in probes if p.adequate)
            licensed += sum(1 for p in probes if p.licensed_pattern)
            by_cond[cond][1] += 1
            by_cond[cond][2] += n
            by_cond[cond][3] += a
            by_case[(case, cond)][0] += n
            by_case[(case, cond)][1] += a
    finally:
        _restore(original)

    out = {"licensed_pattern": licensed, "by_condition": {}, "by_case": {}}
    for cond in CONDITIONS:
        runs, valid, cands, adeq = by_cond[cond]
        out["by_condition"][cond] = {
            "runs": runs, "schema_valid": valid, "candidates": cands,
            "adequate": adeq,
            "rate": round(100.0 * adeq / cands, 1) if cands else 0.0,
        }
    for (case, cond), (cands, adeq) in sorted(by_case.items()):
        out["by_case"].setdefault(case, {})[cond] = {
            "candidates": cands, "adequate": adeq,
            "rate": round(100.0 * adeq / cands, 3) if cands else 0.0,
        }
    return out


def described(suite_dir: str) -> dict:
    types = collections.Counter()
    parts = collections.Counter()
    shape = collections.Counter()
    total = 0
    pattern = os.path.join(str(resolve_project_path(suite_dir)),
                           "WG*", "PC*", "run_*", "*__result.json")
    for path in sorted(glob.glob(pattern)):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        for cand in data.get("candidate_results", []) or []:
            asserts = cand["compiled_candidate"]["step"]["asserts"]
            total += 1
            ps = set()
            for _s, prop, obj in asserts:
                if prop == "SOMA.isOccurrenceOf":
                    types[obj] += 1
                elif prop == "DUL.hasParticipant":
                    parts[obj] += 1
                    ps.add(obj)
            resource = "PhysicalObject_Medicine1" in ps
            agent = bool(ps & {"Agent_Shadow", "Agent_Nurse"})
            shape["names the affected resource" if resource else
                  ("agents only" if agent else "neither")] += 1
    return {"candidates": total,
            "top_event_types": types.most_common(10),
            "participants": parts.most_common(10),
            "shape": dict(shape)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    report = {}
    for backend, suite in SUITES.items():
        report[backend] = {"variants": {}, "proposed": described(suite)}
        for label, overrides in VARIANTS.items():
            report[backend]["variants"][label] = score(suite, overrides)

    for backend in SUITES:
        print("=" * 72)
        print(backend)
        for label in VARIANTS:
            v = report[backend]["variants"][label]
            row = "   ".join(
                f"{c} {v['by_condition'][c]['adequate']:3d}/"
                f"{v['by_condition'][c]['candidates']:3d} "
                f"({v['by_condition'][c]['rate']:5.1f}%)"
                for c in CONDITIONS)
            print(f"  {label:<38s} {row}")
        p = report[backend]["proposed"]
        print(f"  what was proposed ({p['candidates']} candidates): {p['shape']}")
        print("  most frequent mechanisms: "
              + ", ".join(f"{t} ({n})" for t, n in p["top_event_types"][:5]))

    if args.out:
        path = resolve_project_path(args.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nwritten: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
