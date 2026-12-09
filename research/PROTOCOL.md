# Prompt operator study protocol

The [small-agent alias pilot](SMALL_AGENTS.md) adds a separate 64-assignment comparison of names, ASCII aliases and plain English. Keep its outcomes separate from the original brevity experiment.

**Prepared for review.** The artifact language and trial language are English. The first iteration tests model interpretation of raw text. Do not expand the suffix with the parser before dispatch. Run the independent parser suite when evaluating a host implementation.

## Programme

Q-0001 reserves adoption of the formulation for the author. Q-0002 drives the first iteration. The remaining records specify tests for teaching cost, dose, priority and scope, composition, transfer and syntax comprehension. See [question index](OPEN_QUESTIONS.md). No model or human trials have been conducted.

## Pilot design

From the research directory, run `python analysis/pilot.py` to print the seeded dispatch manifest. Each of three fixed profiles gets every one of twelve tasks in four fresh sessions per task. The total is 144 scheduled responses. P1 through P3 are slots. Before collecting responses, record exact provider, model/version, effort, context, sampling settings, tool availability and date for each slot. Two settings of the same model count as separate profiles, not independent model families. Cap concurrent participant workers at three. The coordinator owns scheduling and never answers trial items.

A uses the task alone. B appends the concise English instruction. C appends [..] and supplies its definition as an instruction. D appends [..] without a definition. All other host instructions and output limits must match within profile. Dispatch only instruction and prompt into a fresh isolated session without tools, project files, cross-run memory or access to rubrics. Record truncation, refusal, outage and any retry as separate linked observations. Report missing usage fields as missing. Task design, analytical keys and shuffled dispatch order can be audited in [pilot.json](data/pilot.json) and [pilot.py](analysis/pilot.py).

## Capture and score

Archive the manifest, its SHA-256, parser and data revisions, platform settings and raw response for each run. Record run ID, attempt number, status, finish reason, elapsed time, input/output token counts, cached and reasoning token fields and provider accounting definitions. Store the assignment key separately. Give two independent reviewers only the opaque run ID, base task, required items and answer, shuffled again. Flag each required item as present or absent, factual errors, redundant sentences, and words before the direct answer. For editing tasks the delivered text itself is the answer. Count words as whitespace-separated units. Resolve disagreements after recording both scores. Count a completed answer as correct and complete only if every required item is present and there are no factual errors.

## Analysis and decisions

Compare C–A for behavioral effect, C–B for parity with English and C–D for the teaching effect. Within each profile pair by task. Report completion rate over all scheduled attempts, quality rate over all scheduled tasks counting unsuccessful attempts as unsuccessful, number of pairs where both answers were correct and complete, and length change on those pairs. Also show lengths for all returned answers, critical omissions, floor tasks and results by family. Distinguish an unavailable answer from a measured omission. Repeated attempts never inflate the primary sample. Use the first attempt for primary estimates.

For each provider count total usage from non-overlapping components only. Compare full observed request costs first. For a deployment with a genuinely shared one-time legend, cumulative saving after n uses equals the sum of English request costs minus shorthand request costs minus the one-time setup cost. State which values were measured and which were modeled. Report break-even only when cumulative saving turns positive.

The pilot is descriptive. Suggested held-out criteria for review before enrollment are at least 10% lower total output tokens against A and at most 5 percentage points loss of correct-and-complete rate against B and A. Freeze margins, held-out tasks, repetitions and sample size before accessing held-out responses. Estimate paired uncertainty by resampling tasks within family, retaining all conditions and repeats together. Report each profile separately. A bound crossing a decision margin leaves the joint claim unresolved. Record null, adverse and inconclusive outcomes.

## Following iterations

For dose compare the four levels within item. For scope select two of three optional facts, swap priorities, then permute position. For composition use a 2×2 depth/brevity design on objectively scored problems. For transfer reserve fresh, unseen packets before tuning. For syntax comprehension give novice readers one randomized spelling with identical task wording and blind-score expected deliverable, scope and launch decision. Human and model outcomes belong to separate records. Each iteration gets a prediction and scoring rule before collection.
