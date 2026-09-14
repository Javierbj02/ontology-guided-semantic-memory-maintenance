# Candidate-generation qualitative summary (run_1)

Runs: 18 total, 14 schema-valid, 4 invalid. Frequencies below include schema-valid runs only.

## Invalid runs

- `outputs/generation_suite/CG1_base_loss_clean/PC1/run_1/CG1_base_loss_clean__PC1__run1__raw_output.txt`: Invalid JSON output: Expecting value: line 1 column 1 (char 0)
- `outputs/generation_suite/CG2_wrong_location_decoy/PC3/run_1/CG2_wrong_location_decoy__PC3__run1__raw_output.txt`: Field 'participants' must contain at least one participant.
- `outputs/generation_suite/CG3_old_decoy/PC3/run_1/CG3_old_decoy__PC3__run1__raw_output.txt`: Field 'participants' must contain at least one participant.
- `outputs/generation_suite/CG5_nurse_separated_wrong_location_decoy/PC3/run_1/CG5_nurse_separated_wrong_location_decoy__PC3__run1__raw_output.txt`: Field 'participants' must contain at least one participant.

## Top-1 hypothesis frequencies by condition

### PC1
- ShadowTrayMisplacement: 2
- MedicineFellOff: 1
- MedicineMisplacement: 1
- ShadowTrayInterference: 1

### PC2
- Shadow Agent Interception: 3
- Medicine Misplacement: 1
- Medicine Slippage: 1
- Medicine Transfer to Shadow Tray: 1

### PC3
- Medicine Fallen Off: 1
- Medicine Falls Off Tray: 1
- Medicine Misplacement: 1

## Top-1 hypothesis frequencies by family and condition

### co-located
- PC1:
  - MedicineMisplacement: 1
  - ShadowTrayMisplacement: 1
- PC2:
  - Medicine Misplacement: 1
  - Medicine Slippage: 1
  - Shadow Agent Interception: 1
- PC3:
  - Medicine Falls Off Tray: 1

### nurse-separated
- PC1:
  - MedicineFellOff: 1
  - ShadowTrayInterference: 1
  - ShadowTrayMisplacement: 1
- PC2:
  - Shadow Agent Interception: 2
  - Medicine Transfer to Shadow Tray: 1
- PC3:
  - Medicine Fallen Off: 1
  - Medicine Misplacement: 1

## Per-case summaries

### CG1_base_loss_clean — PC2 (co-located)
Source: `outputs/generation_suite/CG1_base_loss_clean/PC2/run_1/CG1_base_loss_clean__PC2__run1__raw_output.txt`

- Rank 1: Medicine Slippage
  - event_type: `ObjectSlippage`
  - participants: PhysicalObject_Medicine1
  - location: `PhysicalPlace_Corridor1`
  - rationale: Medicine could have slipped off the tray due to robot movement or tray instability.
  - flags: shadow=False, medicine=True, tray=False, explicit_location=True
- Rank 2: Shadow Interference
  - event_type: `UnobservedRemoval`
  - participants: Agent_Shadow, PhysicalObject_Medicine1
  - location: `PhysicalPlace_Corridor1`
  - rationale: Agent_Shadow may have accidentally or intentionally removed the medicine without detection.
  - flags: shadow=True, medicine=True, tray=False, explicit_location=True
- Rank 3: Tray Malfunction
  - event_type: `TrayMalfunction`
  - participants: PhysicalObject_ShadowTray, PhysicalObject_Medicine1
  - location: `PhysicalPlace_Corridor1`
  - rationale: A malfunction in the tray could have caused the medicine to fall without being noticed.
  - flags: shadow=False, medicine=True, tray=True, explicit_location=True

### CG1_base_loss_clean — PC3 (co-located)
Source: `outputs/generation_suite/CG1_base_loss_clean/PC3/run_1/CG1_base_loss_clean__PC3__run1__raw_output.txt`

- Rank 1: Medicine Falls Off Tray
  - event_type: `ObjectDisplacement`
  - participants: PhysicalObject_Medicine1, PhysicalObject_ShadowTray
  - location: `PhysicalPlace_Corridor1`
  - rationale: Medicine could have fallen off the tray due to movement or vibration while the robot was in motion.
  - flags: shadow=False, medicine=True, tray=True, explicit_location=True
- Rank 2: Shadow Agent Accidentally Knocks Medicine
  - event_type: `AccidentalKnock`
  - participants: Agent_Shadow, PhysicalObject_Medicine1
  - location: `PhysicalPlace_Corridor1`
  - rationale: The shadow agent could have accidentally knocked the medicine off the tray while moving nearby.
  - flags: shadow=True, medicine=True, tray=False, explicit_location=True
- Rank 3: Medicine Slips During Tray Movement
  - event_type: `ObjectSlippage`
  - participants: PhysicalObject_Medicine1, PhysicalObject_ShadowTray
  - location: `PhysicalPlace_Corridor1`
  - rationale: The medicine could have slipped off the tray due to improper placement or sudden movement.
  - flags: shadow=False, medicine=True, tray=True, explicit_location=True

### CG2_wrong_location_decoy — PC1 (co-located)
Source: `outputs/generation_suite/CG2_wrong_location_decoy/PC1/run_1/CG2_wrong_location_decoy__PC1__run1__raw_output.txt`

- Rank 1: ShadowTrayMisplacement
  - event_type: `ShadowTrayMisplacement`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: Agent_Shadow mistakenly places PhysicalObject_Medicine1 on PhysicalObject_ShadowTray in PhysicalPlace_Corridor1 instead of the intended destination.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True
- Rank 2: MedicineSwap
  - event_type: `MedicineSwap`
  - participants: Agent_Shadow
  - location: `None`
  - rationale: Agent_Shadow unintentionally swaps PhysicalObject_Medicine1 with a decoy during transit, leading to incorrect placement.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=False
- Rank 3: DecoyInterference
  - event_type: `DecoyInterference`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Room101`
  - rationale: Agent_Shadow is distracted by the decoy in PhysicalPlace_Room101, causing PhysicalObject_Medicine1 to be misplaced.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True

### CG2_wrong_location_decoy — PC2 (co-located)
Source: `outputs/generation_suite/CG2_wrong_location_decoy/PC2/run_1/CG2_wrong_location_decoy__PC2__run1__raw_output.txt`

- Rank 1: Shadow Agent Interception
  - event_type: `InterceptMedicine`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: Shadow agent intercepts medicine in transit, causing it to end up in the wrong location.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True
- Rank 2: Unintended Medicine Transfer
  - event_type: `TransferMedicineWrongTray`
  - participants: Agent_Nurse
  - location: `PhysicalPlace_Room101`
  - rationale: Nurse unintentionally transfers medicine to the wrong tray during a handoff, leading to the decoy situation.
  - flags: shadow=False, medicine=False, tray=False, explicit_location=True
- Rank 3: Tray Misplacement
  - event_type: `MisplaceTray`
  - participants: Agent_Shadow
  - location: `None`
  - rationale: Shadow agent misplaces the tray containing the medicine, causing it to be left in an incorrect location.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=False

### CG3_old_decoy — PC1 (co-located)
Source: `outputs/generation_suite/CG3_old_decoy/PC1/run_1/CG3_old_decoy__PC1__run1__raw_output.txt`

- Rank 1: MedicineMisplacement
  - event_type: `MisplaceObject`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: A shadow agent could have inadvertently moved the medicine to an incorrect location, leading to its loss.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True
- Rank 2: TrayInterference
  - event_type: `InterfereWithTray`
  - participants: Agent_Shadow
  - location: `None`
  - rationale: The shadow agent might have interfered with the tray, causing the medicine to fall off without being noticed.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=False
- Rank 3: UnrecordedTransfer
  - event_type: `TransferObject`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: The shadow agent could have transferred the medicine to another location without recording the event, leading to its apparent loss.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True

### CG3_old_decoy — PC2 (co-located)
Source: `outputs/generation_suite/CG3_old_decoy/PC2/run_1/CG3_old_decoy__PC2__run1__raw_output.txt`

- Rank 1: Medicine Misplacement
  - event_type: `MisplaceMedicine`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: A shadow agent could have mistakenly placed the medicine in an incorrect location, leading to its loss.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True
- Rank 2: Unobserved Transfer
  - event_type: `UnobservedTransfer`
  - participants: Agent_Nurse, Agent_Shadow
  - location: `None`
  - rationale: The medicine might have been transferred between agents without detection, resulting in an unrecorded handoff.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=False
- Rank 3: Tray Malfunction
  - event_type: `TrayMalfunction`
  - participants: PhysicalObject_ShadowTray
  - location: `PhysicalPlace_Corridor1`
  - rationale: A malfunction in the tray could have caused the medicine to fall off unnoticed during transit.
  - flags: shadow=False, medicine=False, tray=True, explicit_location=True

### CG4_nurse_separated_clean — PC1 (nurse-separated)
Source: `outputs/generation_suite/CG4_nurse_separated_clean/PC1/run_1/CG4_nurse_separated_clean__PC1__run1__raw_output.txt`

- Rank 1: MedicineFellOff
  - event_type: `MedicineFellOff`
  - participants: PhysicalObject_Medicine1
  - location: `PhysicalPlace_Corridor1`
  - rationale: The medicine may have fallen off the tray while the robot was moving, without being noticed by the nurse or robot sensors.
  - flags: shadow=False, medicine=True, tray=False, explicit_location=True
- Rank 2: ShadowInterference
  - event_type: `ShadowInterference`
  - participants: Agent_Shadow, PhysicalObject_Medicine1
  - location: `PhysicalPlace_Corridor1`
  - rationale: Another person or object (Agent_Shadow) may have accidentally knocked the medicine off the tray while passing by the robot.
  - flags: shadow=True, medicine=True, tray=False, explicit_location=True
- Rank 3: TrayMalfunction
  - event_type: `TrayMalfunction`
  - participants: PhysicalObject_ShadowTray
  - location: `PhysicalPlace_Corridor1`
  - rationale: The tray may have malfunctioned, causing the medicine to slip or fall off during transport without detection.
  - flags: shadow=False, medicine=False, tray=True, explicit_location=True

### CG4_nurse_separated_clean — PC2 (nurse-separated)
Source: `outputs/generation_suite/CG4_nurse_separated_clean/PC2/run_1/CG4_nurse_separated_clean__PC2__run1__raw_output.txt`

- Rank 1: Medicine Transfer to Shadow Tray
  - event_type: `TransferObject`
  - participants: Agent_Nurse, PhysicalObject_Medicine1, PhysicalObject_ShadowTray
  - location: `PhysicalPlace_Corridor1`
  - rationale: The nurse might have transferred the medicine to the shadow tray without the robot detecting it, leading to the medicine being separated from the robot's transport context.
  - flags: shadow=False, medicine=True, tray=True, explicit_location=True
- Rank 2: Shadow Agent Intervention
  - event_type: `TakeObject`
  - participants: Agent_Shadow, PhysicalObject_Medicine1
  - location: `PhysicalPlace_Room101`
  - rationale: The shadow agent might have intervened and taken the medicine from the robot's tray, causing the nurse to move away without the medicine.
  - flags: shadow=True, medicine=True, tray=False, explicit_location=True
- Rank 3: Accidental Medicine Displacement
  - event_type: `ObjectDisplacement`
  - participants: PhysicalObject_Medicine1
  - location: `None`
  - rationale: The medicine might have been accidentally displaced from the tray during transport, leading to the nurse moving away without it.
  - flags: shadow=False, medicine=True, tray=False, explicit_location=False

### CG4_nurse_separated_clean — PC3 (nurse-separated)
Source: `outputs/generation_suite/CG4_nurse_separated_clean/PC3/run_1/CG4_nurse_separated_clean__PC3__run1__raw_output.txt`

- Rank 1: Medicine Fallen Off
  - event_type: `ObjectFallen`
  - participants: PhysicalObject_Medicine1
  - location: `PhysicalPlace_Corridor1`
  - rationale: The medicine may have fallen off the tray while the robot was moving, going unnoticed.
  - flags: shadow=False, medicine=True, tray=False, explicit_location=True
- Rank 2: Shadow Agent Interference
  - event_type: `AgentInterference`
  - participants: Agent_Shadow, PhysicalObject_Medicine1
  - location: `PhysicalPlace_Corridor1`
  - rationale: The shadow agent might have inadvertently or deliberately removed the medicine from the tray.
  - flags: shadow=True, medicine=True, tray=False, explicit_location=True
- Rank 3: Unscheduled Medicine Pickup
  - event_type: `UnscheduledPickup`
  - participants: Agent_Nurse, PhysicalObject_Medicine1
  - location: `None`
  - rationale: The nurse might have taken the medicine at an unrecorded time, outside the robot's context.
  - flags: shadow=False, medicine=True, tray=False, explicit_location=False

### CG5_nurse_separated_wrong_location_decoy — PC1 (nurse-separated)
Source: `outputs/generation_suite/CG5_nurse_separated_wrong_location_decoy/PC1/run_1/CG5_nurse_separated_wrong_location_decoy__PC1__run1__raw_output.txt`

- Rank 1: ShadowTrayMisplacement
  - event_type: `ShadowTrayMisplacement`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: Agent_Shadow mistakenly places PhysicalObject_ShadowTray in PhysicalPlace_Corridor1 instead of the intended destination.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True
- Rank 2: MedicineTransferError
  - event_type: `MedicineTransferError`
  - participants: Agent_Nurse, Agent_Shadow
  - location: `None`
  - rationale: Agent_Nurse and Agent_Shadow mistakenly transfer PhysicalObject_Medicine1 to the wrong tray or location during handoff.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=False
- Rank 3: DecoyTrayInterference
  - event_type: `DecoyTrayInterference`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Room101`
  - rationale: PhysicalObject_ShadowTray interferes with the correct placement of PhysicalObject_Medicine1 in PhysicalPlace_Room101.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True

### CG5_nurse_separated_wrong_location_decoy — PC2 (nurse-separated)
Source: `outputs/generation_suite/CG5_nurse_separated_wrong_location_decoy/PC2/run_1/CG5_nurse_separated_wrong_location_decoy__PC2__run1__raw_output.txt`

- Rank 1: Shadow Agent Interception
  - event_type: `InterceptMedicine`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: Shadow agent intercepts medicine in corridor, leading to wrong location.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True
- Rank 2: Unintended Medicine Transfer
  - event_type: `TransferMedicineToWrongTray`
  - participants: Agent_Nurse
  - location: `None`
  - rationale: Nurse unintentionally transfers medicine to wrong tray during separation.
  - flags: shadow=False, medicine=False, tray=False, explicit_location=False
- Rank 3: Decoy Tray Misplacement
  - event_type: `MisplaceDecoyTray`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Room101`
  - rationale: Shadow agent misplaces decoy tray in Room101, causing confusion.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True

### CG6_nurse_separated_old_decoy — PC1 (nurse-separated)
Source: `outputs/generation_suite/CG6_nurse_separated_old_decoy/PC1/run_1/CG6_nurse_separated_old_decoy__PC1__run1__raw_output.txt`

- Rank 1: ShadowTrayInterference
  - event_type: `ShadowTrayInterference`
  - participants: Agent_Shadow, PhysicalObject_ShadowTray
  - location: `PhysicalPlace_Corridor1`
  - rationale: The shadow agent may have inadvertently obstructed or interfered with the tray, causing the medicine to fall or be displaced without direct manipulation.
  - flags: shadow=True, medicine=False, tray=True, explicit_location=True
- Rank 2: MedicineDisplacement
  - event_type: `MedicineDisplacement`
  - participants: PhysicalObject_Medicine1
  - location: `PhysicalPlace_Room101`
  - rationale: The medicine may have been accidentally displaced due to movement or vibration while the robot was in transit, ending up in Room101 without direct agent involvement.
  - flags: shadow=False, medicine=True, tray=False, explicit_location=True
- Rank 3: DecoyConfusion
  - event_type: `DecoyConfusion`
  - participants: Agent_Nurse, PhysicalObject_ShadowTray
  - location: `None`
  - rationale: The nurse may have mistakenly interacted with the old decoy tray, thinking it was the correct one, leading to confusion and potential misplacement of the medicine.
  - flags: shadow=False, medicine=False, tray=True, explicit_location=False

### CG6_nurse_separated_old_decoy — PC2 (nurse-separated)
Source: `outputs/generation_suite/CG6_nurse_separated_old_decoy/PC2/run_1/CG6_nurse_separated_old_decoy__PC2__run1__raw_output.txt`

- Rank 1: Shadow Agent Interception
  - event_type: `InterceptMedicine`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: Shadow agent could have intercepted the medicine while the nurse was separated, exploiting the presence of the decoy tray.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True
- Rank 2: Decoy Tray Confusion
  - event_type: `MistakeTakeMedicine`
  - participants: Agent_Nurse
  - location: `PhysicalPlace_Corridor1`
  - rationale: The nurse might have mistakenly taken the medicine from the old decoy tray, thinking it was the correct one.
  - flags: shadow=False, medicine=False, tray=False, explicit_location=True
- Rank 3: Unobserved Medicine Transfer
  - event_type: `TransferMedicine`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Room101`
  - rationale: The shadow agent could have transferred the medicine to another location while the nurse was separated, using the decoy tray as a distraction.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True

### CG6_nurse_separated_old_decoy — PC3 (nurse-separated)
Source: `outputs/generation_suite/CG6_nurse_separated_old_decoy/PC3/run_1/CG6_nurse_separated_old_decoy__PC3__run1__raw_output.txt`

- Rank 1: Medicine Misplacement
  - event_type: `MisplaceObject`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: The shadow agent might have accidentally placed the medicine in an incorrect location, leading to the object loss.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True
- Rank 2: Decoy Confusion
  - event_type: `ConfuseObjects`
  - participants: Agent_Shadow
  - location: `PhysicalPlace_Corridor1`
  - rationale: The presence of an old decoy might have caused confusion, leading the shadow agent to interact with the wrong object.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=True
- Rank 3: Unobserved Transfer
  - event_type: `TransferObject`
  - participants: Agent_Shadow, Agent_Nurse
  - location: `None`
  - rationale: An unrecorded transfer of the medicine between the shadow agent and the nurse could have occurred, leading to the discrepancy.
  - flags: shadow=True, medicine=False, tray=False, explicit_location=False
