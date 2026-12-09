# G11 first-attempt handoffs

On 2026-12-09, all 15 plans passed on GPT-6 Luna at xhigh through Codex CLI 0.174.0. Two source workers ran in parallel within each plan. A third, fresh session received their findings and decided the outcome. The host supplied the graph and gave each worker only its assigned source. The frozen [manifest](analysis/coordination/g11-paired.yaml) and runner are at commit `2a8d1e3`. The earlier English smoke run belongs to a separate series.

| Incoming reports (A, B) | Required decision | English | Named + legend | ASCII + legend |
|---|---|---:|---:|---:|
| Both support | Approve | Pass | Pass | Pass |
| Contradiction, support | Withhold for source conflict | Pass | Pass | Pass |
| Support, contradiction | Withhold for source conflict | Pass | Pass | Pass |
| Unpublished, support | Defer pending evidence | Pass | Pass | Pass |
| Support, unpublished | Defer pending evidence | Pass | Pass | Pass |

All 30 workers returned the designated source, verdict and required facts. All 15 coordinators received both workers' actual returned fields, then produced the specified route and decision. The 45 capture records each contain one agent-message item. The replay checks the model-facing source instructions, literal user packets, child answers, assembled handoff and final answer.

Relative to the agreement packet, changing either source to a contradiction changed the decision to withhold. Changing either source to unpublished changed it to defer. A fixed decision function reading only one source's **status** could score at most 3/5 on the five packets: when that source supports, the other source determines which of three decisions is correct. The paired outcomes show sensitivity to both source changes at the level of observed decisions. Internal model mechanisms remain unobserved.

| Five plans per spelling | Uncached input tokens | Cached input tokens | Output tokens incl. reasoning | Median plan duration (s) |
|---|---:|---:|---:|---:|
| English | 125,993 | 54,144 | 1,708 | 11.654 |
| Named + legend | 128,978 | 51,072 | 1,799 | 13.097 |
| ASCII + legend | 92,746 | 87,168 | 1,718 | 12.162 |

Token totals come from all three CLI calls within each plan. Duration is the per-cell Promptfoo wall time, so concurrent workers overlap. Trials ran in fixed English/named/ASCII order within packet, and cache hits differ substantially. Client usage supports descriptive comparisons only.

Run `python research/analysis/coordination/g11_series.py research/data/g11-handoff-observations.jsonl` from the repository root to verify the [portable first-attempt records](data/g11-handoff-observations.jsonl) without Promptfoo, the Codex CLI or a model connection.

## Development decision

Proceed to testing whether the planner can derive different dependencies from fresh task descriptions. Keep the three spellings available. Equivalent observed success on five packets leaves the best spelling unresolved. All arms received explicit English output rules and the worker only saw one report; this design tests the complete handoff, with limited power to isolate the value of the operator itself. Graph design and source isolation were host responsibilities in this series.
