# Coordination graphs

The smallest useful handoff in this study is a named task that consumes specified inputs and returns a finding to a named consumer. A finding carries its source, facts and verdict. The fixed G11 graph has three model calls, with at most two running at once.

```mermaid
flowchart LR
    A[Claim and report A] --> WA[Worker A]
    B[Claim and report B] --> WB[Worker B]
    WA -->|Finding A| J[Coordinator]
    WB -->|Finding B| J
    J --> D[Decision]
    WA -.-> S[First-attempt scoring]
    WB -.-> S
    D --> S
```

In G11 the host supplies the edges and controls when a node is ready. The coordinator decides what the two findings imply. In G12 the model proposes edges and a checker compares them with the data each task needs. In G13 the model decides whether to open another task and writes the brief that the child actually receives.

The [machine-readable example](analysis/coordination/bound-plan.json) names each input, its producer and the producer's output field. Run `python research/analysis/coordination/derive_graph.py research/analysis/coordination/bound-plan.json` from the repository root. It regenerates the G11 predecessor map and returns two scheduling waves: first `check_a` and `check_b`, then `reconcile`. This offline derivation is a reference implementation for future trials. It verifies declared references and cycles. A swap between valid left and right sources preserves the same order, so source and port semantics still require a task-specific check.

The same reference resolver reconstructed the archived coordinator inputs in all 15 G11 plans and the numeric inputs of all 14 consumers that started in G14. This is a retrospective compatibility check. Those live trials ran the frozen runners described in the individual studies.

| Step | Evidence to keep | What advancing requires |
|---|---|---|
| 1. Run a supplied graph | Actual inputs and answers for both sources and their consumer | Changing only A, then only B, changes the decision as required. |
| 2. Derive a graph | Task description, role catalog, first proposed graph and required dependencies | Plans preserve required paths on several task shapes and allow independent work to proceed. |
| 3. Choose and execute a branch | Incoming findings, policy, selected action, dispatched brief and returned result | A policy switch changes the action for the same packet. The child returns the correct source record. Terminal actions launch no child. |
| 4. Select an architecture | Paired end-to-end outcomes on fresh tasks, first failure stage, full usage | A predetermined quality margin and worthwhile cost or authoring gain are met on reserved tasks. |

When a plan fails, inspect the first disagreement in the trace. An incorrect dependency points to planning; the right child with a changed source or target points to the handoff; correct findings followed by a wrong decision point to reconciliation. A case in which the verifier rejects a permitted output needs a verifier correction and a separate replay score. Keep the original result visible.

## What the first series establish

| Study | Observed result on Luna xhigh | Design implication |
|---|---|---|
| [G11 handoff](G11-HANDOFF-RESULTS.md) | 15/15 first plans passed and all 30 findings reached the coordinator intact. | Keep an explicit join and preserve each worker's source and evidence. |
| [G12 planning](G12-PLAN-TRANSFER.md) | Both ID/order variants passed for each of five graph types. | Check missing dependencies and unnecessary ordering separately. The test stopped at the proposed graph. |
| [G13 conditional work](G13-CONDITIONAL-DELEGATION.md) | 23/24 plans completed correctly. One coordinator timed out. All seven dispatched children returned the requested batch record. | Separate a missing worker response from a valid finding of unpublished evidence. Preserve both the policy and the realized child brief. |
| [G14 field binding](G14-RESULT-BINDINGS.md) | Host binding and taught notation passed 4/4 each. Human and expanded English passed 3/4 each. In both failures the proposed path had an extra prefix. | An edge describes order. A binding describes which result field fills which input. Validate the reference before running the consumer. |
| [G15 paired execution](G15-PAIRED-PLANS.md) | Reference and model-authored plans each passed 4/4. All four generated graphs bound both sources correctly. The plans shared 13 downstream calls. | Retain named ports. Fresh planning added one call and 16.20 seconds on average for this known graph. |

G11 supplied the graph, G12 scored planning only, G13 started from scripted incoming reports and G14 used scripted upstream values. G15 ran a model-authored graph through delivery on one task family, including a real conditional handoff.

The G12 plans also illustrate how to size a worker pool. Scheduling all ready tasks in waves gives widths of 1–1–1–1 for the serial plan, 2–1–1 for fan-in, 1–2–1 for fork-join, 2–1 for the shared-topic control, and 3 for the parallel deliverables. Both ID variants give the same widths. These are potential concurrency levels derived from the recorded graphs. G12 measured no execution times. A team cap of six would leave spare slots on every one of these packets.

## Next experiment

G16 introduces a selector before the two independent source readers. Change only which lot the manifest selects. Trace the selected lot through both readers and the final decision, and compare the first model-authored plan with a supplied plan. The [G15 decision](G15-PAIRED-PLANS.md#decision-for-g16) specifies the graph and success criteria.

Replay G11–G14 offline from the repository root with `python research/analysis/coordination/replay_series.py` (120 attempted participant calls, usage for 119). Replay G15 with `python research/analysis/coordination/g15_score.py research/data/g15-paired-plans.jsonl` (17 physical calls, complete usage). Each study uses its own denominator.

Implementation entry points are the [G11 reference graph](analysis/coordination/reference-plan.json) and the [local harness](analysis/coordination/README.md).
