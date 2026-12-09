# Architecture generations

The unit of comparison is one task within one fixed model profile. A generation records the incumbent, the candidate change, its prediction, exact messages, frozen scoring keys and the decision. G1 is a development pilot for Q-0009. The original brevity iteration remains separately scheduled.

## G1 design

Use the eight development items in data/generation-items.json, derived from the earlier alias trial. A supplies the ordinary task context. B adds a human English directive. C and D add named or compact directives with the same bilingual legend. D0 removes the legend from D. E renders the meaning of C in English. Compare B and E to detect wording effects. The system message contains the shared baseline, any teaching text and the arm's directives. The user message contains the same task payload for every arm within an item. Keep every key, arm label and run identifier outside participant messages.

Generate the draft with `python analysis/generation.py` from research. The two profile slots represent planned assignments. Enrollment requires an exact model identifier, effort, context and output limits, tool availability and a transport that supplies the specified roles. Use only author-approved participant models. Distinct slots alone provide no evidence of transfer across model families.

## Scoring and promotion

The primary metric within each arm and profile is the fraction of scheduled assignments that return a correct answer satisfying every applicable requirement within budget. Freeze budgets before enrollment. Count a failed first attempt in the denominator. Preserve missing usage as unknown. Report correctness, source use, word or option compliance, costs and latency separately. Have two blinded reviewers score meaning independently before adjudication. Keep their original scores.

Archive each response with the request, profile, finish reason, attempt, elapsed time and provider usage. Pair by task and profile. The check and reverse tasks share a payload and form one source-reversal pair. Report whether both choices follow the specified source. Treat the pair as one task cluster when estimating uncertainty.

Development results nominate candidates. Before confirmation, reserve fresh items and freeze a noninferiority margin, worthwhile cost saving, sample size and uncertainty rule. Retain the incumbent when evidence is inconclusive. Record the ordinary English control in every generation.

For A, check and reverse send identical messages but have different target keys. An A answer that distinguishes both tables can be factually complete without selecting one. Record factual correctness and unsolicited target selection separately. Interpret A as the spontaneous adherence baseline. Use B and E for comparisons that require a specified source.

## Development log

2026-12-09. Two isolated Luna xhigh workers received the same source packet in a single task message. Changing the English instruction from Table A to Table B reversed the verdict. One independent reviewer and the coordinator agreed with both keys. The raw messages and word counts are in [the dry-run record](data/source-pair-dry-run.json). This checks the scoring example. Architecture enrollment and cost measurement remain pending.

2026-12-09. Independent pre-enrollment review identified a difference in line breaks between English and annotated priority instructions, missing choices in the baseline priority packet, and differences in meaning between several English controls and their operators. G1 uses its own item revision so these defects can be corrected while retaining the original four-arm design for reproduction.

2026-12-09. The first preparation snapshot passed the independent structural audit for all 96 rows. Semantic review found that its teaching text included unused operator families and repeated the target source. Its baseline also restricted answers to information in the packet, which could interfere with generating alternatives. This draft is excluded from enrollment. Freeze the revised messages after checking both the structural invariants and the per-item teaching text.

2026-12-09. The revised preparation snapshot passed the structural audit. A local Codex client accepts a separate instruction file and user input. An initial two-word positional probe returned “instructions” instead of “violet”. A second probe combined a suffix exclusive to the instruction file with a label exclusive to the user packet, returning the expected “violetG71”. The client reported 12,977 input tokens on that second probe. Its additional context makes this a distinct client-profile development series. Request bytes at the provider boundary and the model snapshot remain unobserved.

The client series uses the first 48 scheduled rows belonging to profile slot 1, all eight items and all six arms, with gpt-6-luna at xhigh and the local CLI version recorded per response. Use fresh read-only temporary directories, ephemeral sessions and one attempt per assignment. A five-minute process timeout leaves a claim for manual reconciliation. Score the first answer and flag any tool activity. Report client usage in its original fields. There is no verified output-token ceiling for this client series. Keep these records separate from budget-controlled G1 enrollment. The runner is `analysis/client_pilot.py`; keep the same frozen input and output directory when resuming.

Preflight in Codex CLI 0.174.0 recorded four shell commands on the first assignment. A shell-disabled preflight recorded an MCP discovery call on the same assignment. Exclude both from comparisons. The client-direct-answer series adds a fixed instruction to answer directly without tools across all six arms, retains the shell restrictions, saves the complete instruction file and stops on unexpected tool activity. Raw local event captures may include host metadata.

The client-direct-answer series started on 2026-12-09. Its frozen request SHA-256 is `82c7c2aade1fd76e3b11401b67972d2f9ae45f9277a56c34d4fd0fdd4b47933d`. Independent reviewers receive the same shuffled opaque IDs, answer text, user task and applicable quality and target rubrics. Review packets omit arm, model, system message and usage. Rubric differences can still suggest that an item lacks an explicit constraint. Preserve separate initial ratings and adjudicate only after both are recorded.

Collection finished on 2026-12-09. All 48 scheduled client assignments returned an answer, each with a single recorded agent-message item. The [observation archive](data/g1-client-observations.jsonl) retains the input, wrapper, response, usage and elapsed time per run. Summed CLI fields are 574,023 input tokens and 8,960 output tokens, including 131,328 cached input tokens and 6,427 reasoning output tokens in their respective categories. Completion alone supplies no quality estimate. Two independent ratings are in progress.

2026-12-09. Both reviewers completed scoring. The coordinator resolved two disagreements. The [paired results and decision](G1-CLIENT-RESULTS.md) retain English as the incumbent and nominate one conditional revision for the next word-budget study.
