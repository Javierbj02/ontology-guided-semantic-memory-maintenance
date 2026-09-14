"""Commit a stored CG1 proposal, then test its use as support for a subsequent loss."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, List, Optional

from benchmark.policy import OBJECT_LOSS_POLICY
from project_paths import resolve_project_path
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_observed_loss_step,
)
from validator import provenance as prov
from validator.causal_validator import HYPOTHESIS_TAG, causal_validator
from validator.runtime import ExperimentConfig, OntologyRuntime, Step

PROPOSAL_RESULT = "data/reproduction/provenance_proposal.json"
PROPOSAL_RANK = 1

SNAPSHOT_DIR = "outputs/provenance"
COMMITTED_SNAPSHOT = SNAPSHOT_DIR + "/memory_after_commit.owl"


def load_proposal_step() -> Step:
    path = resolve_project_path(PROPOSAL_RESULT)
    if not path.exists():
        raise FileNotFoundError(
            "the reference proposal is missing: %s. Restore the repository's "
            "data/reproduction directory; no model call is required." % path)

    data = json.loads(path.read_text(encoding="utf-8"))
    results = data.get("candidate_results") or []
    for entry in results:
        compiled = entry.get("compiled_candidate") or {}
        if compiled.get("rank") != PROPOSAL_RANK:
            continue
        raw = compiled["step"]
        return Step(
            name=raw["name"],
            types=[tuple(t) for t in raw.get("types", [])],
            asserts=[tuple(t) for t in raw.get("asserts", [])],
            retracts=[tuple(t) for t in raw.get("retracts", [])],
            updates=[tuple(t) for t in raw.get("updates", [])],
            tags=[HYPOTHESIS_TAG],
            deletes=list(raw.get("deletes", [])),
        )
    raise LookupError("no candidate of rank %d in %s" % (PROPOSAL_RANK, path))


def proposal_event_id() -> str:
    step = load_proposal_step()
    return step.types[0][0]


def build_round1_cfg(snapshot_path: str = COMMITTED_SNAPSHOT,
                     with_proposal: bool = True) -> ExperimentConfig:
    """Set with_proposal=False to commit the control memory without the generated event."""
    steps = build_common_prefix()
    if with_proposal:
        steps = steps + [load_proposal_step()]
    steps = steps + [build_observed_loss_step()]
    cfg = ExperimentConfig(
        ontology_path="data/ontologies/T_op.owl",
        steps=steps,
        enable_reasoner=False,
        strict_object_loss_mode=True,
        policy=OBJECT_LOSS_POLICY,
        track_provenance=True,
        snapshot_path=snapshot_path,
    )
    cfg.scenario_id = "P0_commit_round"
    return cfg


def build_round2_steps(delay: int = 0) -> List[Step]:
    """Restock and lose the medicine again after delay intervening steps."""
    padding = [Step(name="Idle_%d" % (n + 1)) for n in range(delay)]
    return padding + [
        Step(
            name="Restock_medicine",
            asserts=[
                ("PhysicalObject_Medicine1", "DUL.hasLocation",
                 "PhysicalObject_ShadowTray"),
            ],
        ),
        build_observed_loss_step(),
    ]


def build_round2_cfg(scenario_id: str,
                     memory_path: str,
                     enforce_provenance: bool,
                     delay: int = 0,
                     candidate_window: Optional[int] = None) -> ExperimentConfig:
    """Validate the loaded memory using the benchmark rule set, with strict probe mode disabled."""
    policy = OBJECT_LOSS_POLICY
    if candidate_window is not None:
        policy = replace(policy, candidate_window=candidate_window)

    cfg = ExperimentConfig(
        ontology_path=memory_path,
        steps=build_round2_steps(delay),
        enable_reasoner=False,
        strict_object_loss_mode=False,
        policy=policy,
        track_provenance=True,
        enforce_provenance=enforce_provenance,
    )
    cfg.scenario_id = scenario_id
    return cfg


def apply_transition(memory_in: str, memory_out: str,
                     event_name: str, action: str) -> str:
    """Observe or retract the committed event and persist the transition."""
    rt = OntologyRuntime(memory_in,
                         extra_paths=[prov.MAINTENANCE_ONTOLOGY_PATH])
    ind = rt._get_by_local_name(event_name.split(".")[-1])
    if ind is None:
        raise LookupError("no individual %r in %s" % (event_name, memory_in))

    if action == "observe":
        ok = prov.observe(rt, ind, source="independent_observation")
    elif action == "retract":
        ok = prov.retract(rt, event_name)
    else:
        raise ValueError("unknown lifecycle action: %r" % (action,))
    if not ok:
        raise RuntimeError("the transition did not apply; is the vocabulary loaded?")

    print("[Lifecycle] %s -> %s : %s" % (event_name, action, prov.read(rt, ind)))
    return rt.save_snapshot(memory_out)


def read_status(memory_path: str, event_name: str):
    rt = OntologyRuntime(memory_path,
                         extra_paths=[prov.MAINTENANCE_ONTOLOGY_PATH])
    ind = rt._get_by_local_name(event_name.split(".")[-1])
    if ind is None:
        return None, None
    return prov.read(rt, ind)
