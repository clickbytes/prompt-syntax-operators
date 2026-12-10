# Prompt Syntax Operators

**Research candidate.** An instruction can end with readable names, compact ASCII aliases, or both. The parser normalizes them into the same representation. Experimental trials will measure comprehension, quality and total token use.

```text
Assess the claim. [verify][evidence 2: Table 2][brief 2: 30 words]
Assess the claim. [?=][^^(Table 2)][..30]
```

These lines request the same verdict, source and ceiling. The [complete operator map](OPERATOR_TREE.md) lists all 23 families, strength levels and argument types. Raw source material belongs outside annotated instructions. The host resolves references and handles authorization.

Run `python -B -m unittest discover -s tests` for the reader. Use `prompt_operators.parse(text)` for the current candidate or `legacy_modifiers.parse(text)` for the original message-wide reader.

[Smaller-agent alias trial](research/SMALL_AGENTS.md) · [Original brevity pilot](research/PROTOCOL.md) · [Compendium](research/README.md)

## Research status

The reader is implemented. Agent effectiveness and token savings remain open questions. Three prepared designs measure different outcomes.

| Study | Design | Primary observation |
| --- | --- | --- |
| [Priority](research/PRIORITY.md), recommended next diagnostic | 48 assignments | Does the choice follow the mark when line order reverses? |
| [Alias comprehension](research/SMALL_AGENTS.md) | 64 assignments | Do readable and compact forms produce the same deliverable? |
| [Brevity](research/PROTOCOL.md), first planned compendium iteration | 144 assignments | How many tokens does compression save while preserving required content? |

The three original schedules await collection. The separate [G1 client pilot](research/G1-CLIENT-RESULTS.md) reports paired results for 48 responses across six arms on Luna xhigh. The [G2 word-budget study](research/G2-WORD-BUDGETS.md) reports eight first answers and a separate diagnostic covering four revisions of earlier failures. Manifest generators run from the research directory print JSON Lines without starting agents.

[G3](research/G3-PRIORITY.md) records 32 priority choices under swapped rankings and presentation orders. [G4](research/G4-SOURCE-MATERIAL.md) records 12 source choices with quoted editor notes. The [architecture decision](research/decisions/D-0002.md) describes the message channels and interpretation strategies used in these trials.

The [architecture status](research/ARCHITECTURE-STATUS.md) links each branch to its evidence and open questions, including the [G5 hybrid comparison](research/G5-HYBRID.md) and [teaching cost analysis](research/G1-TEACHING-COST.md).

Expand or retire operators according to measured usefulness against plain English and existing combinations. Include teaching, correction and usage costs. An agent should be able to follow a clue and conclude that the clue fails.

The [G6–G10 diagnostics](research/SECOND-CYCLE.md) compare English with taught ASCII on source selection, scoped references, ranked lists and eligibility.

The [G11–G15 coordination studies](research/COORDINATION.md) test source handoffs, dependency planning, conditional delegation and bindings between result fields. In G15 a host executed both supplied and model-authored plans through the final delivery. Each study includes first-attempt records and an offline replay.

## Licence

Public domain. Everything written for this project (text, data and code) is dedicated to the public domain under [CC0 1.0](LICENSE): no rights are claimed, and anyone may copy, change and use it for any purpose without asking. Third-party material keeps its own licence; it is listed in [`CREDITS.md`](CREDITS.md) and marked file by file in [`REUSE.toml`](REUSE.toml).

If you think I deserve a contribution, please put my name somewhere in credits list. That should warm my heart <3
