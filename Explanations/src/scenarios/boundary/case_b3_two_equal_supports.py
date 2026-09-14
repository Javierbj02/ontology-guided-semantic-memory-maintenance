"""B3: two stored events satisfy every check equally well."""
from validator.runtime import ExperimentConfig, Step, run_experiment
from scenarios.common_delivery_prefix import build_common_prefix, build_observed_loss_step


def _taking(name: str) -> Step:
    event = f"Action_{name}"
    return Step(
        name=name,
        types=[(event, "DUL.Action")],
        asserts=[
            (event, "DUL.hasParticipant", "Agent_Nurse"),
            (event, "DUL.hasParticipant", "Agent_Shadow"),
            (event, "DUL.hasParticipant", "PhysicalObject_Medicine1"),
            (event, "DUL.executesTask", "Task_TakeMedicine"),
        ],
    )


cfg_b3 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix() + [
        _taking("TakeMedicineFirst"),
        _taking("TakeMedicineSecond"),
        build_observed_loss_step(),
    ],
    enable_reasoner=False,
)
cfg_b3.scenario_id = "B3_two_equal_supports"

if __name__ == "__main__":
    run_experiment(cfg_b3)
