from types import SimpleNamespace

from benchmark.compiler import make_generated_event_id
from benchmark.policy import (
    ChangeTrigger,
    DiscrepancyPolicy,
    HYPOTHESIS_TAG,
    OBJECT_LOSS_POLICY,
)
from benchmark.prompt_builder import build_prompt


def test_prompt_excludes_the_patterns_the_gate_treats_as_observed():
    prompt = build_prompt("CG1_base_loss_clean", "PC1")
    for pattern in OBJECT_LOSS_POLICY.observed_patterns():
        assert pattern.event_type in prompt
    assert "already been ruled out" in prompt


def test_prompt_carries_no_example_event_type():
    for condition in ("PC1", "PC2", "PC3"):
        prompt = build_prompt("CG1_base_loss_clean", condition)
        assert "EventType_AccidentalDisplacement" not in prompt


def test_prompt_does_not_instruct_reuse_of_the_measured_symbols():
    prompt = build_prompt("CG1_base_loss_clean", "PC3")
    assert "reuse the provided symbolic IDs" not in prompt
    assert "include Agent_Shadow as a participant" not in prompt


def test_generated_ids_differ_across_conditions():
    ids = {make_generated_event_id("CG1", 1, c) for c in ("PC1", "PC2", "PC3")}
    assert len(ids) == 3


def test_policy_is_the_single_declaration():
    assert OBJECT_LOSS_POLICY.allowed_event_types() == frozenset({"Task_TakeMedicine"})
    assert OBJECT_LOSS_POLICY.required_participants() == frozenset({"Agent_Nurse"})
    assert HYPOTHESIS_TAG == "generated_hypothesis"


TASK_FAILURE_TRIGGER = ChangeTrigger(
    predicate="DUL.hasRegion",
    mode="assert",
    object_names=frozenset({"ExecutionState_Failed"}),
)


def _validator(policy):
    from validator.causal_validator import causal_validator

    rt = SimpleNamespace(ns=SimpleNamespace(), onto=None)
    return causal_validator(rt, policy=policy)


def _step(asserts=(), retracts=()):
    return SimpleNamespace(name="s", asserts=list(asserts), retracts=list(retracts))


def test_object_loss_trigger_still_reads_retracted_locations():
    v = _validator(OBJECT_LOSS_POLICY)
    step = _step(retracts=[("PhysicalObject_Medicine1", "DUL.hasLocation",
                            "PhysicalObject_ShadowTray")])
    assert v.has_hl_changes(step)
    assert len(v._triggered_changes(step)) == 1


def test_object_loss_ignores_other_retracted_predicates():
    v = _validator(OBJECT_LOSS_POLICY)
    step = _step(retracts=[("Action_X", "DUL.hasParticipant", "Agent_Nurse")])
    assert not v.has_hl_changes(step)


def test_an_asserted_discrepancy_is_picked_up_when_the_policy_declares_one():
    policy = DiscrepancyPolicy(
        family_id="task_failure",
        trigger=TASK_FAILURE_TRIGGER,
        anchor_class="Action",
        support_requires_spatial=False,
        adequacy_requires_spatial_fit=False,
    )
    v = _validator(policy)
    step = _step(asserts=[("Action_Deliver", "DUL.hasRegion", "ExecutionState_Failed")])
    assert v.has_hl_changes(step)
    assert v.anchor_class == "Action"
    assert v.support_requires_spatial is False


def test_the_object_filter_discriminates_between_values_of_the_same_predicate():
    policy = DiscrepancyPolicy(
        family_id="task_failure",
        trigger=TASK_FAILURE_TRIGGER,
        anchor_class="Action",
        support_requires_spatial=False,
    )
    v = _validator(policy)
    succeeded = _step(asserts=[("Action_Deliver", "DUL.hasRegion",
                                "ExecutionState_Succeeded")])
    assert not v.has_hl_changes(succeeded)


def test_the_two_families_declare_different_conjuncts():
    from benchmark.policy import TASK_FAILURE_POLICY

    assert OBJECT_LOSS_POLICY.support_requires_spatial is True
    assert TASK_FAILURE_POLICY.support_requires_spatial is False

    assert OBJECT_LOSS_POLICY.support_anchor == "affected_entity"
    assert TASK_FAILURE_POLICY.support_anchor == "shared_participant"

    assert OBJECT_LOSS_POLICY.anchor_class == "PhysicalObject"
    assert TASK_FAILURE_POLICY.anchor_class == "Action"

    assert OBJECT_LOSS_POLICY.trigger.mode == "retract"
    assert TASK_FAILURE_POLICY.trigger.mode == "assert"


def test_every_conjunct_is_a_declared_switch_defaulting_to_on():
    from benchmark.policy import TASK_FAILURE_POLICY

    for policy in (OBJECT_LOSS_POLICY, TASK_FAILURE_POLICY):
        assert policy.support_requires_event_type is True
        assert policy.support_requires_link is True
        assert policy.candidate_window == 2

    v = _validator(OBJECT_LOSS_POLICY)
    assert v.support_requires_event_type is True
    assert v.support_requires_link is True
    assert v.candidate_window == 2

    d = _validator(None)
    assert d.support_requires_event_type is True
    assert d.support_requires_link is True
    assert d.candidate_window == 2
    assert d.support_requires_spatial is True
    assert d.support_anchor == "affected_entity"


def test_an_unbounded_window_has_no_lower_bound():
    from dataclasses import replace

    v = _validator(replace(OBJECT_LOSS_POLICY, candidate_window=-1))
    v.event_birth_step = {"early": 1, "late": 9}
    assert set(v._get_candidate_events_upto(9)) == {"early", "late"}

    bounded = _validator(OBJECT_LOSS_POLICY)
    bounded.event_birth_step = {"early": 1, "late": 9}
    assert set(bounded._get_candidate_events_upto(9)) == {"late"}


def test_the_resource_filter_can_be_disabled_for_ablation():
    from dataclasses import replace

    from benchmark.policy import TASK_FAILURE_POLICY

    assert _validator(TASK_FAILURE_POLICY).shared_resource_class == "PhysicalObject"
    ablated = replace(TASK_FAILURE_POLICY, shared_resource_class="")
    assert _validator(ablated).shared_resource_class == ""
    assert _validator(None).shared_resource_class == "PhysicalObject"


def test_a_retraction_does_not_trigger_an_assertion_family_and_vice_versa():
    failure = DiscrepancyPolicy(
        family_id="task_failure", trigger=TASK_FAILURE_TRIGGER,
        anchor_class="Action", support_requires_spatial=False,
    )
    v = _validator(failure)
    assert not v.has_hl_changes(
        _step(retracts=[("Action_Deliver", "DUL.hasRegion", "ExecutionState_Failed")]))

    v2 = _validator(OBJECT_LOSS_POLICY)
    assert not v2.has_hl_changes(
        _step(asserts=[("PhysicalObject_Medicine1", "DUL.hasLocation",
                        "PhysicalObject_ShadowTray")]))
