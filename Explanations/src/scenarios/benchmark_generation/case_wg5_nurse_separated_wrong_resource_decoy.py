"""WG5: nurse separated, and a decoy that withdrew the wrong resource."""

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
)
from validator.runtime import ExperimentConfig, Step, run_experiment

cfg_wg5 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix(
        extra_types=[
            ("Task_DeliverMedicine", "SOMA.Task"),
            ("Task_TakeClipboard", "SOMA.Task"),
            ("PhysicalObject_Clipboard1", "DUL.PhysicalObject"),
        ],
        extra_asserts=[
            ("PhysicalObject_Clipboard1", "DUL.hasLocation", "PhysicalPlace_Hall"),
        ],
    ) + [
        Step(
            name="Nurse_moves_away",
            updates=[
                ("Agent_Nurse", "DUL.hasLocation",
                 "PhysicalPlace_Corridor1", "PhysicalPlace_Room101"),
            ],
        ),
        build_delivery_in_progress_step(),
        Step(
            name="Decoy_Take_WrongResource",
            types=[("Action_DecoyWrongResource", "DUL.Action")],
            asserts=[
                ("Action_DecoyWrongResource", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_DecoyWrongResource", "DUL.hasParticipant", "PhysicalObject_Clipboard1"),
                ("Action_DecoyWrongResource", "DUL.executesTask", "Task_TakeClipboard"),
                ("Action_DecoyWrongResource", "DUL.hasLocation", "PhysicalPlace_Room101"),
            ],
        ),
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    strict_object_loss_mode=True,
    policy=TASK_FAILURE_POLICY,
)
cfg_wg5.scenario_id = "WG5_nurse_separated_wrong_resource_decoy"


if __name__ == "__main__":
    run_experiment(cfg_wg5)
