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

## Results, 2026-12-09

The reference and generated plans each passed **4/4 first attempts**. We froze the protocol at `99864cc` and the executable and scorer at `9f1dd3f`. Codex CLI 0.174.0 ran GPT-6 Luna at xhigh through the existing client instruction-file wrapper. Each generated plan assigned Harbor to available stock and Quay to demand. The planner used three different sets of task names across the four packets.

| Packet | Reference delivered | Generated delivered | Shared calls / physical calls | Pair wall time | Logical critical path, reference / generated |
|---|---|---|---:|---:|---:|
| Base | DIRECT READY +5 | DIRECT READY +5 | 3 / 4 | 39.64 s | 24.91 / 39.60 s |
| A only | DIRECT SHORT −3 | DIRECT SHORT −3 | 3 / 4 | 36.27 s | 21.28 / 36.23 s |
| B only | DIRECT SHORT −4 | DIRECT SHORT −4 | 3 / 4 | 40.80 s | 23.84 / 40.76 s |
| Discrepancy | AUDIT SHORT −2, RCPT-L7-204 | AUDIT SHORT −2, RCPT-L7-204 | 4 / 5 | 55.61 s | 37.30 / 55.56 s |

On the discrepancy packet the coordinator identified lot L7 and both actual revisions in its brief. The host sent that text in the user message with the signed register. The audit worker returned the L7 receipt and signed delta. The host forwarded its result. On the other three packets the coordinator returned a decision directly. Every source-reader pair overlapped in wall time. All 17 physical calls returned usage and a successful exit. There were no retries.

### Cost per usable plan

| Accounting | Usable / scheduled | Calls | Uncached input tokens | Cached input tokens | Output tokens | Sum of call time |
|---|---:|---:|---:|---:|---:|---:|
| Reference, logical | 4 / 4 | 13 | 137,539 | 14,592 | 893 | 153.57 s |
| Generated, logical | 4 / 4 | 17 | 179,729 | 21,888 | 2,196 | 218.38 s |
| Physical collection | 4 pairs | 17 | 179,729 | 21,888 | 2,196 | 218.38 s |

Per usable reference plan the client reported 34,384.75 uncached input tokens, 3,648 cached input tokens and 223.25 output tokens. Per usable generated plan the corresponding figures were 44,932.25, 5,472 and 549. The four planner calls added an average **16.20 seconds** to the logical critical path. Critical paths count the longer of the two concurrent reader durations and add sequential call durations. The four measured case wall times summed to 172.31 seconds. Token counts include the client wrapper and its runtime context.

Thirteen physical calls supplied results to both arms, including the audit worker. Adding the two logical rows would double-count them. The 4/4 comparison establishes that four fresh planner responses produced the intended behavior on this catalog. There were four executions and four separately observed planning costs. The downstream responses were paired by design. Reliability on a new graph, the effect of ASCII spelling and the cost of a production intermediary all remain open.

### Decision for G16

Keep the named-input JSON and the host's reference and cycle checks. Use the reference plan when this catalog and workflow are already known. Test one new dependency shape before investing in an intermediary between the user and the model.

```text
select lot from manifest
  ├─ read Harbor for selected lot ─┐
  └─ read Quay for selected lot ───┴─ reconcile findings → decision or audit
```

In G16 the lot ID first appears in the selector's actual response. Freeze a reference graph, then ask a planner to bind both readers to that output. Pair two packets with the same reports and a different selection in the manifest. Each report must contain both lots, with distinguishable outcomes. A usable plan must deliver the newly selected lot to both readers and return the correct result. Record the first broken binding and cost per usable plan. This directly tests whether a model-authored plan can carry one computed value to multiple consumers.

The [portable records](data/g15-paired-plans.jsonl) include actual messages, responses, recorded durations and consumer IDs. From the repository root, run `python research/analysis/coordination/g15_score.py research/data/g15-paired-plans.jsonl` for offline replay.
