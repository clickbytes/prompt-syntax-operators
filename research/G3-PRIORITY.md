# G3 priority and placement

The G1 headline packet always listed speed before reliability. Five of six responses chose speed, including the English arms that gave reliability highest priority. Only taught ASCII chose reliability. That single packet cannot distinguish order sensitivity from sensitivity to the priority mark.

## Frozen design

Use one new binary decision with two eligible designs. One minimizes memory and one minimizes latency. Cross the higher-ranked criterion, criterion-line order, option order, English versus taught ASCII, and client instruction file versus inline placement. The 32 assignments use the same Luna xhigh wrapper and one attempt per cell. Keep the bilingual teaching text in the instruction file for both ASCII placements. Move only the two criterion lines. Take unqualified English versus taught ASCII as a comparison of complete strategies.

Require exactly one option label, scored case-insensitively after trimming surrounding whitespace. Record format failures separately and preserve each raw answer. The primary metric is correct selection over scheduled cells. Within each placement and spelling, report whether each matched rank swap changes the choice correctly at both line orders and both option orders. A uniform preference for one option can score 50 percent while failing every rank swap. This development packet measures sensitivity in the Codex client; a role effect cannot be generalized to raw API traffic without another study.

## Result, 2026-12-09

| Spelling | Placement | Correct choices | Correct in both directions of rank swap |
| --- | --- | ---: | ---: |
| English | Instruction file | 8/8 | 4/4 |
| English | Inline | 8/8 | 4/4 |
| Taught ASCII | Instruction file | 7/8 | 3/4 |
| Taught ASCII | Inline | 8/8 | 4/4 |

All 32 answers used an exact allowed label. On the single error the instruction assigned highest local priority to memory, but the model selected Orchid, the lower-latency option listed first. The English control remains the incumbent. These observations supply no evidence of an instruction-file advantage on this packet. Placement changes both message channel and the directive's position relative to the task. This single-packet, single-attempt design cannot distinguish those effects or establish equivalence.

Recompute the [summary](data/g3-client-summary.json) from [observations](data/g3-client-observations.jsonl) with `python analysis/score_priority_generation.py data/g3-client-observations.jsonl` from research. The scorer passed synthetic constant-choice and perfect-swap controls. Its summary covers this complete series; a missing assignment requires separate failure accounting.
