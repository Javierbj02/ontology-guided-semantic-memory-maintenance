"""WG4: clean unresolved task failure with the nurse separated."""

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
)
from validator.runtime import ExperimentConfig, Step, run_experiment

cfg_wg4 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix(
        extra_types=[("Task_DeliverMedicine", "SOMA.Task")],
    ) + [
        Step(
            name="Nurse_moves_away",
            updates=[
                ("Agent_Nurse", "DUL.hasLocation",
                 "PhysicalPlace_Corridor1", "PhysicalPlace_Room101"),
            ],
        ),
        build_delivery_in_progress_step(),
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    strict_object_loss_mode=True,
    policy=TASK_FAILURE_POLICY,
)
cfg_wg4.scenario_id = "WG4_nurse_separated_clean"


if __name__ == "__main__":
    run_experiment(cfg_wg4)
