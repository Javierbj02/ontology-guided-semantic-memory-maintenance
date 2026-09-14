from validator.runtime import Step


def build_common_prefix(extra_types=None, extra_asserts=None):
    extra_types = extra_types or []
    extra_asserts = extra_asserts or []

    return [
        Step(
            name="Init",
            types=[
                ("Agent_Nurse", "DUL.Agent"),
                ("Agent_Shadow", "DUL.Agent"),
                ("PhysicalPlace_Hospital", "DUL.PhysicalPlace"),
                ("PhysicalPlace_Hall", "DUL.PhysicalPlace"),
                ("PhysicalPlace_Room101", "DUL.PhysicalPlace"),
                ("PhysicalPlace_Corridor1", "DUL.PhysicalPlace"),
                ("PhysicalObject_ShadowTray", "DUL.PhysicalObject"),
                ("PhysicalObject_Medicine1", "DUL.PhysicalObject"),
                ("Goal_DeliveryAssistance", "DUL.Goal"),
                ("Plan_DeliverMedicine", "DUL.Plan"),
                ("Collaboration_Collaborate", "ocra.Collaboration"),
                ("Task_PlaceMedicine", "SOMA.Task"),
                ("Task_TakeMedicine", "SOMA.Task"),
                ("Task_FollowSupervisor", "DUL.Task"),
                *extra_types,
            ],
            asserts=[
                ("PhysicalPlace_Hall", "DUL.isPartOf", "PhysicalPlace_Hospital"),
                ("PhysicalPlace_Hall", "DUL.hasLocation", "PhysicalPlace_Hospital"),
                ("Agent_Nurse", "DUL.hasLocation", "PhysicalPlace_Hall"),
                ("Agent_Shadow", "DUL.hasLocation", "PhysicalPlace_Hall"),
                ("PhysicalObject_Medicine1", "DUL.hasLocation", "PhysicalPlace_Hall"),

                ("PhysicalPlace_Room101", "DUL.isPartOf", "PhysicalPlace_Hospital"),
                ("PhysicalPlace_Room101", "DUL.hasLocation", "PhysicalPlace_Hospital"),
                ("PhysicalPlace_Corridor1", "DUL.isPartOf", "PhysicalPlace_Hospital"),
                ("PhysicalPlace_Corridor1", "DUL.hasLocation", "PhysicalPlace_Hospital"),

                ("PhysicalObject_ShadowTray", "DUL.isPartOf", "Agent_Shadow"),
                ("PhysicalObject_ShadowTray", "DUL.hasLocation", "Agent_Shadow"),

                ("Plan_DeliverMedicine", "SOMA.isPlanFor", "Task_PlaceMedicine"),
                ("Plan_DeliverMedicine", "SOMA.isPlanFor", "Task_TakeMedicine"),
                ("Plan_DeliverMedicine", "SOMA.isPlanFor", "Task_FollowSupervisor"),
                ("Plan_DeliverMedicine", "DUL.hasComponent", "Goal_DeliveryAssistance"),

                ("Collaboration_Collaborate", "ocra.executesPlan", "Plan_DeliverMedicine"),
                ("Collaboration_Collaborate", "DUL.hasParticipant", "Agent_Nurse"),
                ("Collaboration_Collaborate", "DUL.hasParticipant", "Agent_Shadow"),

                ("Agent_Nurse", "ocra.hasPlan", "Plan_DeliverMedicine"),
                ("Agent_Shadow", "ocra.hasPlan", "Plan_DeliverMedicine"),
                ("Agent_Nurse", "ocra.hasGoal", "Goal_DeliveryAssistance"),
                ("Agent_Shadow", "ocra.hasGoal", "Goal_DeliveryAssistance"),
                *extra_asserts,
            ],
        ),

        Step(
            name="Place_medicine",
            types=[("Action_PlaceMedicine", "DUL.Action")],
            asserts=[
                ("Action_PlaceMedicine", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_PlaceMedicine", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_PlaceMedicine", "DUL.hasParticipant", "PhysicalObject_Medicine1"),
                
                ("Action_PlaceMedicine", "DUL.executesTask", "Task_PlaceMedicine"),
            ],
            retracts=[],
            updates=[
                ("PhysicalObject_Medicine1", "DUL.hasLocation", "PhysicalPlace_Hall", "PhysicalObject_ShadowTray"),
            ],
        ),

        Step(
            name="Cleanup",
            types=[],
            asserts=[],
            retracts=[],
            updates=[],
            deletes=["Action_PlaceMedicine"],
        ),

        Step(
            name="Following",
            tags=["background"],
            types=[("Action_Follow", "DUL.Action")],
            asserts=[
                ("Action_Follow", "DUL.hasParticipant", "Agent_Shadow"),
                ("Action_Follow", "DUL.hasParticipant", "Agent_Nurse"),
                ("Action_Follow", "DUL.executesTask", "Task_FollowSupervisor"),
            ],
            retracts=[],
            updates=[],
        ),

        Step(
            name="Move_to_corridor",
            types=[],
            asserts=[],
            retracts=[],
            updates=[
                ("Agent_Nurse", "DUL.hasLocation", "PhysicalPlace_Hall", "PhysicalPlace_Corridor1"),
                ("Agent_Shadow", "DUL.hasLocation", "PhysicalPlace_Hall", "PhysicalPlace_Corridor1"),
            ],
        ),
    ]
    
    
def build_observed_loss_step():
    return Step(
        name="Observed_loss_of_medicine",
        types=[],
        asserts=[],
        retracts=[
            ("PhysicalObject_Medicine1", "DUL.hasLocation", "PhysicalObject_ShadowTray"),
        ],
        updates=[],
    )
    
    
def build_padding_step(name: str):
    return Step(name=name)


# Use DUL.hasRegion because pruning removed SOMA.hasExecutionState.

def build_delivery_in_progress_step():
    return Step(
        name="Delivery_in_progress",
        types=[("Action_DeliverMedicine", "DUL.Action")],
        asserts=[
            ("Action_DeliverMedicine", "DUL.hasParticipant", "Agent_Shadow"),
            ("Action_DeliverMedicine", "DUL.hasParticipant", "PhysicalObject_Medicine1"),
            ("Action_DeliverMedicine", "DUL.executesTask", "Task_DeliverMedicine"),
            ("Action_DeliverMedicine", "DUL.hasLocation", "PhysicalPlace_Corridor1"),
        ],
    )


def build_observed_task_failure_step():
    return Step(
        name="Observed_delivery_failure",
        types=[],
        asserts=[
            ("Action_DeliverMedicine", "DUL.hasRegion", "ExecutionState_Failed"),
        ],
        retracts=[],
        updates=[],
    )