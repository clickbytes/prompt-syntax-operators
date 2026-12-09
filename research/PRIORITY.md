# Priority diagnostic

This diagnostic develops Q-0005. The first planned compendium iteration remains the brevity study. Generate the 48-row manifest with `python analysis/priority.py`. Each task follows three steps.

1. **Predict.** For the headline, choose the fact matching the higher-ranked topic. For the design, choose the eligible option that best serves the higher-ranked criterion. For the summary, retain the mandatory decision and the higher-ranked optional fact.
2. **Vary.** Cross the higher-ranked criterion with preference-line order, English versus taught punctuation, and Luna/low versus Terra/medium. Each profile gets every condition in an isolated session. Pin client, exact model, effort and date. Freeze settings within profile. Dispatch only instruction and prompt. The ASCII legend is part of its input cost.
3. **Score.** Blind reviewers receive the base packet, response and expected choice. Score preference selection and mandatory content separately. For each task, spelling and profile, count a full pattern pass only when both priority swaps change the choice and reversing line order preserves it. Report missing runs and first-attempt token totals as in PROTOCOL.md.

Qualification uses the English arm to diagnose packets where neither choice can be steered reliably. Keep failed items in the report. Within each packet option order stays fixed while priority direction changes. Counterbalance option order across fresh held-out packets before making general claims. Three packets support a diagnostic comparison only.

For the boundary suite, predict both compatible preferences will survive and increase the space budget to test it; predict an explicit eligibility requirement will survive and raise a conflicting preference to test it; predict a verdict will track the evidence and swap supporting, contradicting and inconclusive packets to test it. Score each predicted invariant separately. Follow with adjacent-strength comparisons and independent held-out replication if the extremes work.
