"""B4: valid support placed 2 steps before the observation."""
from validator.runtime import ExperimentConfig, Step, run_experiment
from scenarios.common_delivery_prefix import (
    build_common_prefix, build_observed_loss_step, build_padding_step,
)

cfg_b4_2 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix() + [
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
        *[build_padding_step(f"Idle_{i}") for i in range(1, 2)],
        build_observed_loss_step(),
    ],
    enable_reasoner=False,
)
cfg_b4_2.scenario_id = "B4_window_distance_2"

if __name__ == "__main__":
    run_experiment(cfg_b4_2)
