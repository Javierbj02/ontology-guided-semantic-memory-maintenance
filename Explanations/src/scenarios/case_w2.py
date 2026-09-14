"""W2: valid support plus a distractor event."""

import os

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
)
from validator.runtime import ExperimentConfig, Step, run_experiment

file_name = os.path.splitext(os.path.basename(__file__))[0]

cfg_w2 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix(
        extra_types=[
            ("Task_DeliverMedicine", "SOMA.Task"),
            ("Task_AdjustTray", "SOMA.Task"),
        ],
    ) + [
        build_delivery_in_progress_step(),
        Step(
            name="Adjust_tray",
            types=[("Action_AdjustTray", "DUL.Action")],
            asserts=[
                ("Action_AdjustTray", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_AdjustTray", "DUL.hasParticipant", "PhysicalObject_ShadowTray"),
                ("Action_AdjustTray", "DUL.executesTask", "Task_AdjustTray"),
            ],
        ),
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
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    policy=TASK_FAILURE_POLICY,
)
cfg_w2.scenario_id = "case_w2_supported_with_distractor"

if __name__ == "__main__":
    run_experiment(cfg_w2)
