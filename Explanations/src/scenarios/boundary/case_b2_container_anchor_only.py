"""B2: the only stored event touches the container, not the affected object."""
from validator.runtime import ExperimentConfig, Step, run_experiment
from scenarios.common_delivery_prefix import build_common_prefix, build_observed_loss_step

cfg_b2 = ExperimentConfig(
    ontology_path="data/ontologies/T_op.owl",
    steps=build_common_prefix(
        extra_types=[("Task_AdjustTray", "SOMA.Task")],
    ) + [
        Step(
            name="Adjust_tray",
            types=[("Action_AdjustTray", "DUL.Action")],
            asserts=[
                ("Action_AdjustTray", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_AdjustTray", "DUL.hasParticipant", "PhysicalObject_ShadowTray"),
                ("Action_AdjustTray", "DUL.executesTask", "Task_AdjustTray"),
            ],
        ),
        build_observed_loss_step(),
    ],
    enable_reasoner=False,
)
cfg_b2.scenario_id = "B2_container_anchor_only"

if __name__ == "__main__":
    run_experiment(cfg_b2)
