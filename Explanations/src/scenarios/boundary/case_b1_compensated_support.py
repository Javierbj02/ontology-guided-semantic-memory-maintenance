"""B1: the licensed support event occurs and is then undone."""
from validator.runtime import ExperimentConfig, Step, run_experiment
from scenarios.common_delivery_prefix import build_common_prefix, build_observed_loss_step

cfg_b1 = ExperimentConfig(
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
            updates=[
                ("PhysicalObject_Medicine1", "DUL.hasLocation",
                 "PhysicalObject_ShadowTray", "Agent_Nurse"),
            ],
        ),
        Step(
            name="Nurse_returns_medicine",
            types=[("Action_ReturnMedicine", "DUL.Action")],
            asserts=[
                ("Action_ReturnMedicine", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_ReturnMedicine", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_ReturnMedicine", "DUL.hasParticipant", "PhysicalObject_Medicine1"),
                ("Action_ReturnMedicine", "DUL.executesTask", "Task_PlaceMedicine"),
            ],
            updates=[
                ("PhysicalObject_Medicine1", "DUL.hasLocation",
                 "Agent_Nurse", "PhysicalObject_ShadowTray"),
            ],
        ),
        build_observed_loss_step(),
    ],
    enable_reasoner=False,
)
cfg_b1.scenario_id = "B1_compensated_support"

if __name__ == "__main__":
    run_experiment(cfg_b1)
