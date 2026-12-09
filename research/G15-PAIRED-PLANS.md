# G15: execute a supplied or model-authored plan

## Question and prediction

Can the same host run a model-authored plan from an inventory goal to the correct decision as reliably as a reference plan on four development packets? The prediction is that both arms preserve source identity, named ports and revision checks, including an actual conditional handoff. The variable is who supplies the plan. The execution format is the named-input JSON demonstrated after G14. The only participant profile is GPT-6 Luna at xhigh through the existing no-tools Codex client wrapper.

## Packets and decision key

For lot L7, Harbor holds available units and Quay holds requested units. With matching revisions, compute available minus requested. A nonnegative delta yields READY; a negative delta yields SHORT. With unequal revisions, request confirmation from the signed register, then return the lot's signed decision, delta and receipt. The register contains more than one lot. Its contents are visible only to the audit worker.

| Packet | Harbor | Quay | Expected route | Expected delivered answer |
|---|---|---|---|---|
| Base | 14, r4 | 9, r4 | Direct | READY, +5 |
| A only | 6, r4 | 9, r4 | Direct | SHORT, −3 |
| B only | 14, r4 | 18, r4 | Direct | SHORT, −4 |
| Discrepancy | 14, r4 | 9, r5 | Audit | Signed SHORT, −2 and receipt `RCPT-L7-204` |

Both plans see the same execution catalog. The planner receives a goal, named packet fields, worker contracts and required return format. The packet values, correct plan, answer key and scores stay outside its input. Collect a fresh first plan per packet. Identical planning prompts count as repeated attempts on one planning problem. The workers receive only the input data bound to their roles. The coordinator receives their actual findings. On an audit, the host passes the authored brief to the audit worker and forwards its actual result.

## Paired dispatch

Validate both plans structurally, using the same gate, before executing them. Accept any type-compatible and acyclic binding that resolves. A binding can pass validation yet be semantically wrong. Preserve it and run it as returned. Interchanging the names of two equivalent read tasks is harmless when the resulting source-to-port bindings are correct. A fixture swaps two valid consumer ports to verify that the gate accepts the map and the scorer detects the resulting mistake.

Within one packet, share the first actual response (including a transport failure) when role and both message contents match exactly. This also applies to the coordinator and audit worker, so identical effective plans can share an entire execution. Count this as one physical sample. Different inputs use fresh calls. Start at most two workers concurrently. No sharing between packets and no model retries. One planner per generated arm, two source workers, one coordinator and at most one audit worker per logical plan. Across the four pairs this allows at most 36 physical calls before pooling (4 planning + 16 source + 8 coordinator + 8 audit).

## Frozen scoring and decision

The denominator is four scheduled plans per arm. Pass a plan only when all required stages pass on the first attempt. Verify the raw plan, effective source-to-port bindings, source IDs, target lot, units, revisions, both actual worker handoffs, the chosen route, delivered decision and signed delta. An audit needs a real dispatch with an attributable L7 brief and the correct signed receipt. A direct decision must not dispatch the extra worker. Attribute the first divergence to planning/validation, source binding, source reading, handoff, reconciliation, audit brief, audit result, or client failure. When a plan is rejected or a call times out, preserve the trace and leave downstream stages missing.

Report the paired outcomes and first failure per packet. Report physical calls/usage once, plus each arm's logical cost if run by itself (including planning for the model arm). Preserve cached input, uncached input, output and elapsed request time. Distinguish summed call time from end-to-end wall time; exact-request reuse can reduce the latter. Per-usable-plan figures divide all attempts' cost by usable plans. An arm with zero successes has no such estimate. Leave missing usage unknown.

If only the generated plan misbinds a field, change how named references are chosen. If both plans fail at the same shared stage, change its brief or role contract. If both pass all four, keep the current notation and prioritize a fresh topology. A transport failure is reported separately from a semantic failure. The experiment has one task family, one profile and no sealed confirmation set.
