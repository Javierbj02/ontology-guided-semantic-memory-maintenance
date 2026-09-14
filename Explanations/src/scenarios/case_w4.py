"""W4: an event exists but it withdrew a resource the failed action did not use."""

import os

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
)
from validator.runtime import ExperimentConfig, Step, run_experiment

file_name = os.path.splitext(os.path.basename(__file__))[0]

cfg_w4 = ExperimentConfig(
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
            name="Take_clipboard",
            types=[("Action_TakeClipboard", "DUL.Action")],
            asserts=[
                ("Action_TakeClipboard", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_TakeClipboard", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_TakeClipboard", "DUL.hasParticipant", "PhysicalObject_Clipboard1"),
                ("Action_TakeClipboard", "DUL.executesTask", "Task_TakeClipboard"),
            ],
        ),
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    policy=TASK_FAILURE_POLICY,
)
cfg_w4.scenario_id = "case_w4_unrelated_resource"

if __name__ == "__main__":
    run_experiment(cfg_w4)
