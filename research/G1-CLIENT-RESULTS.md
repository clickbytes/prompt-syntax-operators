# G1 client results, 2026-12-09

The completed development series comprises eight paired tasks in six conditions on GPT-6 Luna at xhigh through Codex CLI 0.174.0. All 48 attempts returned answers with no recorded tool activity. Two independent Luna reviewers each scored the 48 anonymized returns. They agreed on both ratings for 46 of 48 answers. The coordinator adjudicated the remaining two using the stored rubrics. Word ceilings use whitespace units.

| Arm | Quality passes | Target passes | Items missing the target |
| --- | ---: | ---: | --- |
| A, ordinary task | 8/8 | 3/8 | Priority, cap, pending evidence, reversed source, options |
| B, human English | 7/8 | 7/8 | Priority |
| C, taught names | 6/8 | 6/8 | Cap, priority |
| D, taught ASCII | 6/8 | 6/8 | Reversed source, cap |
| D0, untaught ASCII | 4/8 | 4/8 | Options, cap, priority, unresolved |
| E, canonical English | 7/8 | 7/8 | Priority |

A measures spontaneous adherence. Its ordinary-quality score uses the requirements visible to the participant. Both English conditions passed the same seven items. C and D achieved the same total on different items. C followed the source reversal and missed priority. D followed priority but drew the verdict for Table B from Table A. Both taught forms exceeded the twelve-word cap.

The English control stays incumbent. These eight development tasks, including two sharing one source packet, provide insufficient evidence of equivalence or of a reliable advantage for a prompting architecture. [G2](G2-WORD-BUDGETS.md) tests whether one conditional revision recovers capped answers under both English and compact prompting.

The [observations](data/g1-client-observations.jsonl), [first ratings](data/g1-client-ratings/judge1.jsonl), [second ratings](data/g1-client-ratings/judge2.jsonl) and [adjudications](data/g1-client-ratings/adjudication.jsonl) preserve the evidence. Cached input and reasoning output are subsets of the reported totals. Provider prices, exact model snapshot and any raw API system-role comparison remain unmeasured.
