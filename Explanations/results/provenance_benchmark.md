| Case | Description | Provenance | Status | Enforced | Delay | Window | Expected | Actual | Pass | Support used | Blocked by provenance |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P0 | control: nothing was committed | - | - | no | 0 | 2 | unexplained | unexplained | yes | - | - |
| P1 | provenance recorded, not enforced | generated | provisional | no | 0 | 2 | explained | explained | yes | GeneratedEvent_CG1_base_loss_clean_PC1_R1 | - |
| P2 | provenance enforced, proposal provisional | generated | provisional | yes | 0 | 2 | unexplained | unexplained | yes | - | GeneratedEvent_CG1_base_loss_clean_PC1_R1 |
| P3 | proposal independently observed between rounds | generated | confirmed | yes | 0 | 2 | explained | explained | yes | GeneratedEvent_CG1_base_loss_clean_PC1_R1 | - |
| P4 | proposal retracted between rounds | generated | retracted | yes | 0 | 2 | unexplained | unexplained | yes | - | GeneratedEvent_CG1_base_loss_clean_PC1_R1 |
| P5 | not enforced, discrepancy beyond the window | generated | provisional | no | 3 | 2 | unexplained | unexplained | yes | - | - |
| P6 | not enforced, beyond the window, no window bound | generated | provisional | no | 3 | -1 | explained | explained | yes | GeneratedEvent_CG1_base_loss_clean_PC1_R1 | - |
