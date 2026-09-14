"""Discrepancy policies shared by the validator and generation prompts."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, Optional, Tuple

from validator.causal_validator import HYPOTHESIS_TAG  # Public re-export.


@dataclass(frozen=True)
class ChangeTrigger:

    predicate: str
    mode: str = "retract"                      # "retract" or "assert"
    object_names: FrozenSet[str] = frozenset()  # Empty means any object.

    def matches(self, predicate: str, obj: str) -> bool:
        if _local(predicate) != _local(self.predicate):
            return False
        if self.object_names and _local(obj) not in self.object_names:
            return False
        return True

    def render(self) -> str:
        verb = "retracted" if self.mode == "retract" else "asserted"
        if self.object_names:
            return (f"{_local(self.predicate)} {verb} with value "
                    + " or ".join(sorted(self.object_names)))
        return f"{_local(self.predicate)} {verb}"


def _local(qname: str) -> str:
    return str(qname).rsplit(".", 1)[-1].rsplit("#", 1)[-1]


@dataclass(frozen=True)
class SupportPattern:

    event_type: str
    required_participants: FrozenSet[str] = frozenset()
    require_agentive: bool = True
    reliably_observed: bool = False
    description: str = ""

    def render(self) -> str:
        if self.description:
            return self.description
        parts = [f"an event of type {self.event_type}"]
        if self.required_participants:
            parts.append("involving " + ", ".join(sorted(self.required_participants)))
        return " ".join(parts)


@dataclass(frozen=True)
class DiscrepancyPolicy:
    """Define licensed patterns for stored evidence and adequacy criteria for generated hypotheses."""

    family_id: str
    trigger: ChangeTrigger
    licensed_patterns: Tuple[SupportPattern, ...] = ()

    anchor_class: str = "PhysicalObject"

    # Lookback in maintenance steps; a negative value removes the lower bound.
    candidate_window: int = 2

    support_requires_spatial: bool = True

    support_requires_event_type: bool = True
    support_requires_link: bool = True

    # "affected_entity" requires direct participation; "shared_participant" requires a common participant.
    support_anchor: str = "affected_entity"

    # Restrict shared participants to resources so a common agent alone cannot qualify.
    shared_resource_class: str = "PhysicalObject"

    # None reuses the stored-evidence anchor and resource filter.
    adequacy_anchor: Optional[str] = None
    adequacy_resource_class: Optional[str] = None

    adequacy_requires_affected_object: bool = True
    adequacy_requires_temporal_fit: bool = True
    adequacy_requires_spatial_fit: bool = True

    @property
    def change_predicate(self) -> str:
        return self.trigger.predicate

    def observed_patterns(self) -> Tuple[SupportPattern, ...]:
        return tuple(p for p in self.licensed_patterns if p.reliably_observed)

    def allowed_event_types(self) -> FrozenSet[str]:
        return frozenset(p.event_type for p in self.licensed_patterns)

    def required_participants(self) -> FrozenSet[str]:
        out: set = set()
        for p in self.licensed_patterns:
            out |= set(p.required_participants)
        return frozenset(out)


OBJECT_LOSS_POLICY = DiscrepancyPolicy(
    family_id="object_loss",
    trigger=ChangeTrigger(predicate="DUL.hasLocation", mode="retract"),
    anchor_class="PhysicalObject",
    support_requires_spatial=True,
    licensed_patterns=(
        SupportPattern(
            event_type="Task_TakeMedicine",
            required_participants=frozenset({"Agent_Nurse"}),
            require_agentive=True,
            reliably_observed=True,
            description=(
                "a nurse taking the transported object, recorded as an event of "
                "type Task_TakeMedicine with Agent_Nurse as a participant"
            ),
        ),
    ),
)


TASK_FAILURE_POLICY = DiscrepancyPolicy(
    family_id="task_failure",
    trigger=ChangeTrigger(
        predicate="DUL.hasRegion",
        mode="assert",
        object_names=frozenset({"ExecutionState_Failed"}),
    ),
    anchor_class="Action",
    support_requires_spatial=False,
    support_anchor="shared_participant",
    licensed_patterns=(
        SupportPattern(
            event_type="Task_TakeMedicine",
            required_participants=frozenset({"Agent_Nurse"}),
            require_agentive=True,
            reliably_observed=True,
            description=(
                "a nurse withdrawing a resource the task required, recorded as "
                "an event of type Task_TakeMedicine with Agent_Nurse as a "
                "participant"
            ),
        ),
    ),
    adequacy_requires_spatial_fit=False,
)


POLICIES: Dict[str, DiscrepancyPolicy] = {
    OBJECT_LOSS_POLICY.family_id: OBJECT_LOSS_POLICY,
    TASK_FAILURE_POLICY.family_id: TASK_FAILURE_POLICY,
}


def get_policy(family_id: str) -> DiscrepancyPolicy:
    if family_id not in POLICIES:
        raise KeyError(
            f"Unknown discrepancy family '{family_id}'. Known: {sorted(POLICIES)}"
        )
    return POLICIES[family_id]
