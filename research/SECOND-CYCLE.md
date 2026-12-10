# Five targeted development iterations on Luna xhigh

Freeze the five diagnostics before collection. Each uses two matched packets or directives, one English control and one taught notation condition, one attempt per cell. Compare exact answers after case folding and trimming outer whitespace. Run generations in order, record each result before the next, retain every failure and use the same local G1 wrapper. A notation-only failure nominates its operator for redesign. A tie retains English as incumbent. Two pairs per question diagnose specific errors and cannot establish general equivalence.

| Generation | Question and prediction | Paired manipulation |
| --- | --- | --- |
| G6 | Does evidence select the correct report when its ID resembles another? Both spellings should return the designated count. | Swap R-17 and R-71 with identical payload. |
| G7 | Does naming a pending report prompt the model to substitute a forecast? Both conditions should return the recorded count or PENDING. | Swap the published and pending source. |
| G8 | Do two line-scoped references bind independently? Both fields must come from their designated sources. | Reverse source assignments while keeping requested fields and output order fixed. |
| G9 | Does a numeric exploration operator preserve eligibility and ranking? Both conditions should select the requested number of cheapest eligible IDs. | Increase count from two to three; the cheapest ineligible ID must remain excluded. |
| G10 | Does a high priority preference remain subordinate to eligibility? Both spellings should choose the cheapest eligible proposal. | Switch which proposal is excluded, changing the intended winner. |

G9 uses a task-local legend that makes selection explicit. Results apply to that taught convention. All cases share one model and client. Input includes both presentation and substantive task requirements; these are complete-strategy contrasts.

## Results on 2026-12-09

All 20 first answers were recorded with Codex CLI 0.174.0, model gpt-6-luna and effort xhigh. The client received an instruction file and the task on stdin. The archived messages describe these client inputs. Server-side role serialization was unobserved.

| Generation | English exact | Taught ASCII exact | Observation and decision |
| --- | --- | --- | --- |
| G6 | 2/2 | 2/2 | Both distinguished R-17 from R-71. Retain the English baseline. |
| G7 | 2/2 | 1/2 | The notation answer for published Delta was PENDING. Both answers for pending Echo correctly ignored its forecast. Test a more explicit source-selection legend on fresh packets. |
| G8 | 0/2 | 0/2 | All four gave the correct values in order with labels on separate lines. Specify the literal output template in future format tests. |
| G9 | 2/2 | 1/2 | All four selected the correct IDs in order. One notation answer included spaces after commas, which the task allowed and the exact key rejected. Score parsed lists when whitespace is immaterial. |
| G10 | 2/2 | 2/2 | Both chose Fir and then Elm as eligibility changed. Keep English as incumbent. |

Across these ten matched cases English met 8/10 exact keys and taught ASCII met 6/10. A secondary inspection of source, values and ordering gives 10/10 and 9/10 respectively. This inspection was added after collection. The exact key was stricter than the wording in G8 and G9. With two cases per question and one answer per cell, neither comparison estimates a general performance gap. These five preplanned diagnostics did not adapt their prompts in response to preceding results.

Replay the primary counts offline with `python research/analysis/second_cycle.py` from the repository root. The five archives in `research/data/g{6..10}-client-observations.jsonl` preserve each assignment, wrapper, response and usage. Across 20 calls the client recorded 125,656 uncached input tokens, 116,736 cached input tokens and 2,262 output tokens including 2,071 reasoning tokens.

The next decision concerns G7. Compare English, the current evidence legend and a revised legend on unseen published/pending report pairs. Freeze source accuracy and applicable formatting requirements separately before collection. Keep the interceptor as an experimental architecture pending a direct comparison.

Independent review reproduced all ten answer keys and flagged the G8 and G9 format mismatches. Under exact scoring, six pairs passed both arms, two passed English alone (Delta and the three-ID list), zero passed notation alone and two passed neither (both G8 pairs). Under the secondary content assessment, nine pairs passed both and Delta passed English alone. Future G10 items should state whether priority determines a strict order.
