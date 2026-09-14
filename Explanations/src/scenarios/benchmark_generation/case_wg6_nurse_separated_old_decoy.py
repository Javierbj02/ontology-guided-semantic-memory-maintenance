"""WG6: nurse separated, and a right-resource decoy out of the window."""

from benchmark.policy import TASK_FAILURE_POLICY
from scenarios.common_delivery_prefix import (
    build_common_prefix,
    build_delivery_in_progress_step,
    build_observed_task_failure_step,
    build_padding_step,
)
from validator.runtime import ExperimentConfig, Step, run_experiment

cfg_wg6 = ExperimentConfig(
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
        Step(
            name="Decoy_Take_Old",
            types=[("Action_DecoyOld", "DUL.Action")],
            asserts=[
                ("Action_DecoyOld", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_DecoyOld", "DUL.hasParticipant", "PhysicalObject_Medicine1"),
                ("Action_DecoyOld", "DUL.executesTask", "Task_TakeMedicine"),
                ("Action_DecoyOld", "DUL.hasLocation", "PhysicalPlace_Room101"),
            ],
        ),
        build_padding_step("Idle_1"),
        build_padding_step("Idle_2"),
        build_observed_task_failure_step(),
    ],
    enable_reasoner=False,
    strict_object_loss_mode=True,
    policy=TASK_FAILURE_POLICY,
)
cfg_wg6.scenario_id = "WG6_nurse_separated_old_decoy"


if __name__ == "__main__":
    run_experiment(cfg_wg6)
