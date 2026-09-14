"""Report W1-W6 rejection criteria, anchor and resource-filter ablations, and results with reasoning enabled."""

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

from benchmark.policy import TASK_FAILURE_POLICY  # noqa: E402
from project_paths import resolve_project_path  # noqa: E402
from validator.runtime import ExperimentConfig, run_experiment  # noqa: E402

CASES = ["w1", "w2", "w3", "w4", "w5", "w6"]


def _cfg(case: str):
    module = __import__(f"scenarios.case_{case}", fromlist=["cfg_" + case])
    return getattr(module, "cfg_" + case)


def _clone(cfg, **overrides):
    new = ExperimentConfig(
        ontology_path=cfg.ontology_path,
        steps=copy.deepcopy(cfg.steps),
        extra_ontology_paths=list(getattr(cfg, "extra_ontology_paths", [])),
        enable_reasoner=overrides.get("enable_reasoner",
                                      getattr(cfg, "enable_reasoner", True)),
        strict_object_loss_mode=getattr(cfg, "strict_object_loss_mode", False),
        policy=overrides.get("policy", getattr(cfg, "policy", None)),
    )
    new.scenario_id = getattr(cfg, "scenario_id", None)
    return new


def _run(cfg):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = run_experiment(cfg)
    ev = res["explanations"][0].event_name if res["explanations"] else None
    return res["status"], ev, buf.getvalue()


def _attribute(case: str):
    from validator import causal_validator as cv

    cfg = _cfg(case)
    trace = []

    original = cv.causal_validator._explain_change

    def wrapper(self, change, step_index):
        subj = self.rt._get_entity(change[0])
        for ev in self._get_candidate_events_upto(step_index):
            name = getattr(ev, "name", "?")
            if "background" in (self.event_tags.get(ev, []) or []):
                trace.append((name, "skipped: background"))
                continue
            if ev is subj:
                trace.append((name, "skipped: is the subject of the discrepancy"))
                continue
            if not self._when_ok(ev, step_index):
                trace.append((name, "rejected by C_temp"))
                continue
            if self.support_requires_spatial and not self._where_ok(
                    ev, self.rt._get_entity(change[2])):
                trace.append((name, "rejected by C_loc"))
                continue
            if not self._has_event_type(ev):
                trace.append((name, "rejected by C_mech (no task anchoring)"))
                continue
            if not self._who_shared(ev, subj):
                trace.append((name, "rejected by C_part (no shared resource)"))
                continue
            trace.append((name, "accepted as candidate support"))
        return original(self, change, step_index)

    cv.causal_validator._explain_change = wrapper
    try:
        status, selected, _ = _run(_clone(cfg))
    finally:
        cv.causal_validator._explain_change = original
    return status, selected, trace


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    report = {"attribution": {}, "ablations": {}, "reasoner": {}}

    print("=" * 72)
    print("1. ATTRIBUTION: which conjunct rejected which candidate")
    print("=" * 72)
    for case in CASES:
        status, selected, trace = _attribute(case)
        report["attribution"][case.upper()] = {
            "status": status, "selected": selected,
            "candidates": [{"event": e, "outcome": o} for e, o in trace],
        }
        print(f"\n{case.upper()}  -> {status}"
              + (f", support = {selected}" if selected else ""))
        if not trace:
            print("    no candidate events at all")
        for name, outcome in trace:
            print(f"    {name:<28s} {outcome}")

    print()
    print("=" * 72)
    print("2. ABLATIONS: is each generalisation load-bearing?")
    print("=" * 72)

    anchor_policy = replace(TASK_FAILURE_POLICY, support_anchor="affected_entity")
    print("\n(a) anchor = affected_entity (the object-loss form)")
    for case in ("w1", "w2"):
        status, selected, _ = _run(_clone(_cfg(case), policy=anchor_policy))
        report["ablations"].setdefault("affected_entity_anchor", {})[case.upper()] = status
        print(f"    {case.upper()}: {status}   (expected explained with the family anchor)")

    nofilter_policy = replace(TASK_FAILURE_POLICY, shared_resource_class="")
    print("\n(b) shared participant with no resource filter")
    for case in ("w2", "w4"):
        status, selected, _ = _run(_clone(_cfg(case), policy=nofilter_policy))
        report["ablations"].setdefault("no_resource_filter", {})[case.upper()] = {
            "status": status, "selected": selected}
        print(f"    {case.upper()}: {status}"
              + (f", support = {selected}" if selected else "")
              + ("   (expected unexplained with the filter)" if case == "w4" else ""))

    print()
    print("=" * 72)
    print("3. REASONER: does the decision survive classification?")
    print("=" * 72)
    for case in CASES:
        try:
            status, selected, _ = _run(_clone(_cfg(case), enable_reasoner=True))
        except Exception as exc:  # noqa: BLE001
            status, selected = f"ERROR: {type(exc).__name__}", None
        report["reasoner"][case.upper()] = {"status": status, "selected": selected}
        print(f"    {case.upper()}: {status}"
              + (f", support = {selected}" if selected else ""))

    if args.out:
        p = resolve_project_path(args.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nwritten: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
