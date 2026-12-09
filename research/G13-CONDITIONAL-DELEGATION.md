# G13 conditional delegation

## Question and prediction

Can a coordinator select and actually delegate the appropriate next check when its brief changes but the two incoming worker reports stay fixed? The prediction is that a coordinator follows a change of policy in both English and a proposed rule notation. A child should recover the requested record from its source using the brief authored by the coordinator. G11 tested a join scheduled by the host. This experiment gives the choice to the model.

## Frozen design

Use the Luna xhigh CLI wrapper from G1. Cross two policy spellings (ordinary English and a task-local taught rule), two policies (follow up and stop), and four incoming states (agreement, disagreement, unpublished result, absent worker). Repeat disagreement and absent-worker packets with the other batch as the target. Six packets crossed with the two policies and spellings give 24 first coordinator calls. Correct routing starts eight children. Only the disagreement and absent-worker states require a change of action between policies. The other states test whether the policy causes needless dispatch. All incoming packets are scripted; this isolates coordination from the quality of an upstream worker. The two spellings are complete strategies, including the rule legend. The new syntax is a trial candidate.

| Incoming reports | Follow-up policy | Stop policy |
|---|---|---|
| Both checks report READY | Accept | Accept |
| The two checks disagree | Ask an auditor for the signed decision | Hold |
| A worker reports that its source is unpublished | Wait | Wait |
| The intake ledger lacks a return from one worker | Ask a replacement for the missing check | Hold |

Each packet names the requested batch. The dispatcher has a fixed catalog of two read-only simulated records and two child roles. The coordinator sees the catalog descriptions and writes the child's instructions. Each dispatched child sees its actual brief and the record for its role. Each record contains two batches with different decisions and receipt codes. The coordinator never sees those codes before dispatch. The host forwards the child's result. No production action, unattended retry or second model-based grading is involved.

## Outcomes and gate

For each spelling report the selected action, whether a child was actually started, and whether the forwarded answer has the exact batch, decision and receipt for the designated record. Report paired policy switches separately for disagreement and missing workers. A realized action, an explicit requested batch ID in the child brief, and a correct forwarded result are required on delegated trials. Report a brief omitting the target as a handoff failure even if its child guesses correctly. HOLD and WAIT both end this episode; only WAIT marks an unpublished source for later review. The harness does not schedule future polling. An unexpected dispatch consumes its call and fails the plan. Unsupported actions and malformed requests consume their coordinator attempt. Give one primary attempt per cell. Calls that fail at the client count against completion and are identified separately.

If both spellings get the action right but a child uses the wrong batch, change the handoff requirement before changing the routing syntax. If actions fail to switch, preserve the current English reference and test a different representation on fresh packets. If both succeed throughout, carry both forward into a test with unfamiliar rules. These development cases assess execution of an explicit policy on one client profile.
