"""W5: valid support, but three steps before the observation."""

import os

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
    build_padding_step,
)
from validator.runtime import ExperimentConfig, Step, run_experiment

file_name = os.path.splitext(os.path.basename(__file__))[0]

cfg_w5 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix(
        extra_types=[("Task_DeliverMedicine", "SOMA.Task")],
    ) + [
        build_delivery_in_progress_step(),
        Step(
            name="Nurse_takes_medicine",
            types=[("Action_TakeMedicine", "DUL.Action")],
            asserts=[
                ("Action_TakeMedicine", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_TakeMedicine", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_TakeMedicine", "DUL.hasParticipant", "PhysicalObject_Medicine1"),
                ("Action_TakeMedicine", "DUL.executesTask", "Task_TakeMedicine"),
            ],
        ),
        build_padding_step("Idle_1"),
        build_padding_step("Idle_2"),
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    policy=TASK_FAILURE_POLICY,
)
cfg_w5.scenario_id = "case_w5_support_outside_window"

if __name__ == "__main__":
    run_experiment(cfg_w5)
