"""W6: an event involving the medicine, but with no task anchoring."""

import os

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
)
from validator.runtime import ExperimentConfig, Step, run_experiment

file_name = os.path.splitext(os.path.basename(__file__))[0]

cfg_w6 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix(
        extra_types=[("Task_DeliverMedicine", "SOMA.Task")],
    ) + [
        build_delivery_in_progress_step(),
        Step(
            name="Handle_medicine",
            types=[("Action_HandleMedicine", "DUL.Action")],
            asserts=[
                ("Action_HandleMedicine", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_HandleMedicine", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_HandleMedicine", "DUL.hasParticipant", "PhysicalObject_Medicine1"),
            ],
        ),
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    policy=TASK_FAILURE_POLICY,
)
cfg_w6.scenario_id = "case_w6_missing_operational_typing"

if __name__ == "__main__":
    run_experiment(cfg_w6)
