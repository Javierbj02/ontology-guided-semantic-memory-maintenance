from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Set, Tuple


Triple = Tuple[str, str, str]


@dataclass(frozen=True)
class CaseContext:
    case_id: str
    status: str
    description: str
    known_entities: Set[str]
    known_triples: List[Triple]
    family: str = "object_loss"


def _shared_transport_entities() -> Set[str]:
    return {
        "PhysicalObject_Medicine1",
        "PhysicalObject_ShadowTray",
        "Agent_Shadow",
        "Agent_Nurse",
        "PhysicalPlace_Corridor1",
    }


def _shared_transport_triples() -> List[Triple]:
    return [
        ("PhysicalObject_Medicine1", "DUL.hasLocation", "PhysicalObject_ShadowTray"),
        ("PhysicalObject_ShadowTray", "DUL.hasLocation", "Agent_Shadow"),
        ("Agent_Shadow", "DUL.hasLocation", "PhysicalPlace_Corridor1"),
        ("Agent_Nurse", "DUL.hasLocation", "PhysicalPlace_Corridor1"),
    ]


CASE_CONTEXTS: Dict[str, CaseContext] = {
    "CG1_base_loss_clean": CaseContext(
        case_id="CG1_base_loss_clean",
        status="active",
        description=(
            "Base unresolved medicine-loss case. Nurse and medicine remain locally compatible. "
            "No admissible support event is present."
        ),
        known_entities=_shared_transport_entities(),
        known_triples=_shared_transport_triples(),
    ),
    "CG2_wrong_location_decoy": CaseContext(
        case_id="CG2_wrong_location_decoy",
        status="active",
        description=(
            "Object-loss case with a wrong-location decoy already present."
        ),
        known_entities=_shared_transport_entities() | {"PhysicalPlace_Room101"},
        known_triples=_shared_transport_triples(),
    ),
    "CG3_old_decoy": CaseContext(
        case_id="CG3_old_decoy",
        status="active",
        description=(
            "Object-loss case with an old/out-of-window decoy event in the recent history."
        ),
        known_entities=_shared_transport_entities(),
        known_triples=_shared_transport_triples(),
    ),
    "CG4_nurse_separated_clean": CaseContext(
        case_id="CG4_nurse_separated_clean",
        status="active",
        description=(
            "Object-loss case where the nurse has moved away from the robot transport context."
        ),
        known_entities={
            "PhysicalObject_Medicine1",
            "PhysicalObject_ShadowTray",
            "Agent_Shadow",
            "Agent_Nurse",
            "PhysicalPlace_Corridor1",
            "PhysicalPlace_Room101",
        },
        known_triples=[
            ("PhysicalObject_Medicine1", "DUL.hasLocation", "PhysicalObject_ShadowTray"),
            ("PhysicalObject_ShadowTray", "DUL.hasLocation", "Agent_Shadow"),
            ("Agent_Shadow", "DUL.hasLocation", "PhysicalPlace_Corridor1"),
            ("Agent_Nurse", "DUL.hasLocation", "PhysicalPlace_Room101"),
        ],
    ),
    "CG5_nurse_separated_wrong_location_decoy": CaseContext(
        case_id="CG5_nurse_separated_wrong_location_decoy",
        status="active",
        description=(
            "Object-loss case with nurse separated and a wrong-location decoy present."
        ),
        known_entities={
            "PhysicalObject_Medicine1",
            "PhysicalObject_ShadowTray",
            "Agent_Shadow",
            "Agent_Nurse",
            "PhysicalPlace_Corridor1",
            "PhysicalPlace_Room101",
        },
        known_triples=[
            ("PhysicalObject_Medicine1", "DUL.hasLocation", "PhysicalObject_ShadowTray"),
            ("PhysicalObject_ShadowTray", "DUL.hasLocation", "Agent_Shadow"),
            ("Agent_Shadow", "DUL.hasLocation", "PhysicalPlace_Corridor1"),
            ("Agent_Nurse", "DUL.hasLocation", "PhysicalPlace_Room101"),
        ],
    ),
    "CG6_nurse_separated_old_decoy": CaseContext(
        case_id="CG6_nurse_separated_old_decoy",
        status="active",
        description=(
            "Object-loss case with nurse separated and an old/out-of-window decoy present."
        ),
        known_entities={
            "PhysicalObject_Medicine1",
            "PhysicalObject_ShadowTray",
            "Agent_Shadow",
            "Agent_Nurse",
            "PhysicalPlace_Corridor1",
            "PhysicalPlace_Room101",
        },
        known_triples=[
            ("PhysicalObject_Medicine1", "DUL.hasLocation", "PhysicalObject_ShadowTray"),
            ("PhysicalObject_ShadowTray", "DUL.hasLocation", "Agent_Shadow"),
            ("Agent_Shadow", "DUL.hasLocation", "PhysicalPlace_Corridor1"),
            ("Agent_Nurse", "DUL.hasLocation", "PhysicalPlace_Room101"),
        ],
    ),
}


def _task_failure_entities(nurse_separated: bool = False,
                           clipboard: bool = False) -> Set[str]:
    entities = {
        "Agent_Shadow",
        "Agent_Nurse",
        "PhysicalObject_Medicine1",
        "PhysicalObject_ShadowTray",
        "PhysicalPlace_Corridor1",
        "Action_DeliverMedicine",
        "Task_DeliverMedicine",
        "ExecutionState_Failed",
    }
    if nurse_separated:
        entities.add("PhysicalPlace_Room101")
    if clipboard:
        entities.add("PhysicalObject_Clipboard1")
    return entities


def _task_failure_triples(nurse_separated: bool = False) -> List[Triple]:
    nurse_place = "PhysicalPlace_Room101" if nurse_separated else "PhysicalPlace_Corridor1"
    return [
        ("Action_DeliverMedicine", "DUL.executesTask", "Task_DeliverMedicine"),
        ("Action_DeliverMedicine", "DUL.hasParticipant", "Agent_Shadow"),
        ("Action_DeliverMedicine", "DUL.hasParticipant", "PhysicalObject_Medicine1"),
        ("Action_DeliverMedicine", "DUL.hasRegion", "ExecutionState_Failed"),
        ("PhysicalObject_Medicine1", "DUL.hasLocation", "PhysicalObject_ShadowTray"),
        ("PhysicalObject_ShadowTray", "DUL.hasLocation", "Agent_Shadow"),
        ("Agent_Shadow", "DUL.hasLocation", "PhysicalPlace_Corridor1"),
        ("Agent_Nurse", "DUL.hasLocation", nurse_place),
    ]


_TASK_FAILURE_CASES = [
    ("WG1_base_failure_clean", False, False,
     "Unresolved task-execution failure. The delivery action is recorded as "
     "failed and memory holds no event that could account for it."),
    ("WG2_wrong_resource_decoy", False, True,
     "Task-execution failure with a decoy already present: a recent event "
     "withdrew a resource the failed action did not use."),
    ("WG3_old_decoy", False, False,
     "Task-execution failure with an out-of-window decoy: an event withdrew "
     "the required resource, but too long before the observation."),
    ("WG4_nurse_separated_clean", True, False,
     "Unresolved task-execution failure with the nurse away from the transport "
     "context and no candidate event in memory."),
    ("WG5_nurse_separated_wrong_resource_decoy", True, True,
     "Task-execution failure with the nurse separated and a decoy that "
     "withdrew a resource the failed action did not use."),
    ("WG6_nurse_separated_old_decoy", True, False,
     "Task-execution failure with the nurse separated and an out-of-window "
     "decoy involving the required resource."),
]

for _case_id, _separated, _clipboard, _description in _TASK_FAILURE_CASES:
    CASE_CONTEXTS[_case_id] = CaseContext(
        case_id=_case_id,
        status="active",
        description=_description,
        known_entities=_task_failure_entities(_separated, _clipboard),
        known_triples=_task_failure_triples(_separated),
        family="task_failure",
    )


def get_case_context(case_id: str) -> CaseContext:
    return CASE_CONTEXTS[case_id]


def get_known_entities(case_id: str) -> Set[str]:
    return set(get_case_context(case_id).known_entities)


def list_active_case_ids(family: str | None = "object_loss") -> List[str]:
    """Return case IDs for one family; pass None to include all families."""
    return sorted(
        case_id
        for case_id, ctx in CASE_CONTEXTS.items()
        if ctx.status == "active" and (family is None or ctx.family == family)
    )


def list_families() -> List[str]:
    return sorted({ctx.family for ctx in CASE_CONTEXTS.values()})