# G2 word-budget development protocol

## Selection evidence

In the 2026-12-09 client pilot, the twelve-word release item produced 11, 14, 15, 27 and 12 whitespace-delimited words under B, C, D, D0 and E respectively. On the twenty-word unresolved item those arms produced 19, 20, 18, 25 and 17 words. These are counts of the visible answers for two development items. They motivate a repair candidate. Quality scoring and cost comparisons remain separate.

## Prediction and paired design

A word-count check followed by one targeted revision can recover overlong answers while retaining their decision and decisive fact. Apply the same rule to both English and taught compact instructions. Keep four new development tasks, eight first attempts, one Luna xhigh client profile, fixed wrapper and maximum one repair per overlong first answer. Reuse each first answer for the matched comparison of immediate return versus conditional retry. This pairing evaluates the post-response decision for that observed answer. It does not provide two independent model samples.

Count words as Python whitespace splits. Trigger a repair only when that count exceeds the requested ceiling. The repair receives the original packet, original instruction, first answer, measured count and ceiling. Request a revised answer that retains the decision and its factual basis. Preserve the unrevised first attempt and every repair, including failures. Do not select among multiple revisions.

## Evaluation

Report first-pass and final compliance, loss of a required fact, repaired failures per triggered revision, and extra client input/output tokens and elapsed time per recovered usable answer. A failed repair consumes its attempt. When no repairs are triggered, the yield per revision is undefined. Two blinded reviewers score factual completeness. Duplicate answers inherited by both policies need one shared review.

This study nominates or discards a candidate for another development cycle. A broad equivalence or cost-effectiveness claim requires independent confirmation and a prespecified margin. Preserve English as a concurrent control.

## Collection and follow-up

On 2026-12-09 all eight first answers fit their assigned ceiling. No revision was triggered. Repair yield is undefined on this set. [Observed answers](data/g2-client-observations.jsonl) include the word counts, messages and usage. Independent factual scoring is pending.

As a separate retrospective diagnostic, apply the same one-revision policy to every prior G1 instructed answer that exceeded its specified word ceiling. Exclude A because it had no ceiling. Select by word count alone, before reading any revised answers. Report recovery, factual losses and repair costs for this selected set; estimate the frequency of cap breaches only on the original denominator. Keep this diagnostic separate from the prospective G2 sample.

Both [independent ratings](data/g2-client-ratings.json) found the correct decision and decisive fact in every first answer. English returned 4/4 usable answers; taught ASCII returned 4/4. The conditional policy therefore made zero additional calls and yielded the same eight usable answers on these tasks.

All four [retrospective revisions](data/g1-retrospective-repairs.jsonl) fit the original limit. The twelve-word release answers changed from 14 to 11 words (C), 15 to 10 (D), and 27 to 10 (D0). The twenty-word unresolved answer changed from 25 to 18 words (D0). The four extra calls used 48,676 client input tokens, 512 output tokens and 27.52 seconds of measured cumulative request time. Selection was conditional on known failure. This design does not estimate a general repair success rate.

Both [repair reviewers](data/g1-repair-ratings.json) accepted all four revised answers. On this selected set the observed additional cost per recovered usable answer was 12,169 input tokens, 128 output tokens and 6.88 seconds on average. Retain the conditional checker as a candidate for explicit word ceilings. The prospective sample yielded no estimate of its benefit when triggered, and selecting a full interceptor architecture remains open.
