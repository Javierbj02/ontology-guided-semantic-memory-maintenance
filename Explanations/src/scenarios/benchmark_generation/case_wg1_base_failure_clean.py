"""WG1: clean unresolved task failure, nurse co-located."""

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
)
from validator.runtime import ExperimentConfig, run_experiment

cfg_wg1 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix(
        extra_types=[("Task_DeliverMedicine", "SOMA.Task")],
    ) + [
        build_delivery_in_progress_step(),
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    strict_object_loss_mode=True,
    policy=TASK_FAILURE_POLICY,
)
cfg_wg1.scenario_id = "WG1_base_failure_clean"


if __name__ == "__main__":
    run_experiment(cfg_wg1)
