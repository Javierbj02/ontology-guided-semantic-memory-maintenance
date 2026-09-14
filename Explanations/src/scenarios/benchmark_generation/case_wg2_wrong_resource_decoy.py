"""WG2: a decoy that withdrew a resource the failed action did not use."""

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
)
from validator.runtime import ExperimentConfig, Step, run_experiment

cfg_wg2 = ExperimentConfig(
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
        build_delivery_in_progress_step(),
        Step(
            name="Decoy_Take_WrongResource",
            types=[("Action_DecoyWrongResource", "DUL.Action")],
            asserts=[
                ("Action_DecoyWrongResource", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_DecoyWrongResource", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_DecoyWrongResource", "DUL.hasParticipant", "PhysicalObject_Clipboard1"),
                ("Action_DecoyWrongResource", "DUL.executesTask", "Task_TakeClipboard"),
            ],
        ),
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    strict_object_loss_mode=True,
    policy=TASK_FAILURE_POLICY,
)
cfg_wg2.scenario_id = "WG2_wrong_resource_decoy"


if __name__ == "__main__":
    run_experiment(cfg_wg2)
