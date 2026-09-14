from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from validator import provenance as prov
from validator.causal_validator import HYPOTHESIS_TAG, STORED_EVENT_STEP
from validator.runtime import ExperimentConfig, OntologyRuntime, Step, run_experiment


def test_generated_provisional_licenses_nothing():
    assert prov.licenses_support(prov.GENERATED, prov.PROVISIONAL) is False


def test_generated_confirmed_licenses():
    assert prov.licenses_support(prov.GENERATED, prov.CONFIRMED) is True


def test_generated_retracted_licenses_nothing():
    assert prov.licenses_support(prov.GENERATED, prov.RETRACTED) is False


def test_observed_licenses_unless_retracted():
    assert prov.licenses_support(prov.OBSERVED, prov.PROVISIONAL) is True
    assert prov.licenses_support(prov.OBSERVED, prov.CONFIRMED) is True
    assert prov.licenses_support(prov.OBSERVED, prov.RETRACTED) is False


def test_inferred_licenses():
    assert prov.licenses_support(prov.INFERRED, prov.CONFIRMED) is True


def test_unannotated_defaults_to_observed():
    assert prov.licenses_support(None, None) is True


def test_unknown_values_are_rejected_rather_than_ignored():
    rt = OntologyRuntime("data/ontologies/T_op.owl",
                         extra_paths=[prov.MAINTENANCE_ONTOLOGY_PATH])
    ind = rt._get_by_local_name("ExecutionState_Failed")
    with pytest.raises(ValueError):
        prov.annotate(rt, ind, "guessed", prov.CONFIRMED)
    with pytest.raises(ValueError):
        prov.annotate(rt, ind, prov.OBSERVED, "maybe")


def _runtime():
    return OntologyRuntime("data/ontologies/T_op.owl",
                           extra_paths=[prov.MAINTENANCE_ONTOLOGY_PATH])


def test_annotate_then_read_round_trips():
    rt = _runtime()
    ind = rt._get_by_local_name("ExecutionState_Failed")
    assert prov.annotate(rt, ind, prov.GENERATED, prov.PROVISIONAL)
    assert prov.read(rt, ind) == (prov.GENERATED, prov.PROVISIONAL)


def test_observation_of_a_proposal_confirms_it_without_erasing_its_origin():
    rt = _runtime()
    ind = rt._get_by_local_name("ExecutionState_Failed")
    prov.annotate(rt, ind, prov.GENERATED, prov.PROVISIONAL)
    prov.observe(rt, ind)
    assert prov.read(rt, ind) == (prov.GENERATED, prov.CONFIRMED)


def test_a_proposal_cannot_downgrade_an_observation():
    rt = _runtime()
    ind = rt._get_by_local_name("ExecutionState_Failed")
    prov.observe(rt, ind)
    assert prov.hypothesise(rt, ind) is False
    assert prov.read(rt, ind)[0] == prov.OBSERVED


def test_without_the_vocabulary_nothing_is_recorded():
    rt = OntologyRuntime("data/ontologies/T_op.owl")
    ind = rt._get_by_local_name("ExecutionState_Failed")
    assert prov.annotate(rt, ind, prov.OBSERVED, prov.CONFIRMED) is False
    assert prov.read(rt, ind) == (None, None)


def test_sequence_index_round_trips():
    rt = _runtime()
    ind = rt._get_by_local_name("ExecutionState_Failed")
    prov.set_sequence_index(rt, ind, 7)
    assert prov.sequence_index(rt, ind) == 7
    assert prov.max_sequence_index(rt) == 7


def _loss_scenario(**kwargs):
    from benchmark.policy import OBJECT_LOSS_POLICY
    from scenarios.common_delivery_prefix import (
        build_common_prefix, build_observed_loss_step)

    cfg = ExperimentConfig(
        ontology_path="data/ontologies/T_op.owl",
        steps=build_common_prefix() + [
            Step(
                name="Nurse_takes_medicine",
                types=[("Action_TakeMedicine", "DUL.Action")],
                asserts=[
                    ("Action_TakeMedicine", "DUL.hasParticipant", "Agent_Nurse"),
                    ("Action_TakeMedicine", "DUL.hasParticipant", "Agent_Shadow"),
                    ("Action_TakeMedicine", "DUL.hasParticipant",
                     "PhysicalObject_Medicine1"),
                    ("Action_TakeMedicine", "DUL.executesTask", "Task_TakeMedicine"),
                ],
            ),
            build_observed_loss_step(),
        ],
        enable_reasoner=False,
        policy=OBJECT_LOSS_POLICY,
        **kwargs,
    )
    cfg.scenario_id = "test_v1_like"
    return cfg


def test_v1_like_case_is_explained_with_the_layer_off():
    assert run_experiment(_loss_scenario())["status"] == "explained"


def test_v1_like_case_is_explained_with_the_layer_on():
    result = run_experiment(_loss_scenario(track_provenance=True))
    assert result["status"] == "explained"


def test_the_layer_off_writes_no_annotations(tmp_path):
    snapshot = tmp_path / "off.owl"
    run_experiment(_loss_scenario(snapshot_path=str(snapshot)))
    assert snapshot.exists()
    assert prov.PROVENANCE_PROP not in snapshot.read_text(encoding="utf-8")


def test_a_committed_proposal_does_not_license_the_next_discrepancy(tmp_path):
    from scenarios.provenance_lifecycle import build_round1_cfg, build_round2_cfg

    snapshot = str(tmp_path / "memory.owl")
    first = run_experiment(build_round1_cfg(snapshot))
    assert first["status"] == "explained"
    assert first["committed_generated"], "nothing was committed as generated"

    unenforced = run_experiment(build_round2_cfg(
        "t_unenforced", snapshot, enforce_provenance=False))
    enforced = run_experiment(build_round2_cfg(
        "t_enforced", snapshot, enforce_provenance=True))

    assert unenforced["status"] == "explained"
    assert enforced["status"] == "unexplained"


def test_a_confirmed_proposal_does_license(tmp_path):
    from scenarios.provenance_lifecycle import (
        apply_transition, build_round1_cfg, build_round2_cfg, proposal_event_id)

    committed = str(tmp_path / "memory.owl")
    confirmed = str(tmp_path / "memory_confirmed.owl")
    run_experiment(build_round1_cfg(committed))
    apply_transition(committed, confirmed, proposal_event_id(), "observe")

    result = run_experiment(build_round2_cfg(
        "t_confirmed", confirmed, enforce_provenance=True))
    assert result["status"] == "explained"


def test_a_stored_event_without_a_position_is_not_a_candidate():
    from validator.causal_validator import causal_validator
    rt = _runtime()
    v = causal_validator(rt, track_provenance=True)
    marker = object()
    v.event_birth_step[marker] = STORED_EVENT_STEP
    assert marker not in v._get_candidate_events_upto(5)


def test_an_admitted_proposal_is_reported_as_a_hypothesis(tmp_path):
    from scenarios.provenance_lifecycle import build_round1_cfg
    result = run_experiment(build_round1_cfg(str(tmp_path / "m.owl")))
    exp = result["explanations"][0]
    assert exp.support_standing == "hypothesis under test"
    assert exp.support_provenance == prov.GENERATED
    assert "not a claim that it occurred" in exp.reason


def test_stored_evidence_is_reported_as_stored_evidence():
    result = run_experiment(_loss_scenario(track_provenance=True))
    exp = result["explanations"][0]
    assert exp.support_standing == "stored evidence"
