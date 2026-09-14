"""W3: the delivery is observed as failed with no event to explain it."""

import os

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
)
from validator.runtime import ExperimentConfig, run_experiment

file_name = os.path.splitext(os.path.basename(__file__))[0]

cfg_w3 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix(
        extra_types=[("Task_DeliverMedicine", "SOMA.Task")],
    ) + [
        build_delivery_in_progress_step(),
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    policy=TASK_FAILURE_POLICY,
)
cfg_w3.scenario_id = "case_w3_unsupported_task_failure"

if __name__ == "__main__":
    run_experiment(cfg_w3)
