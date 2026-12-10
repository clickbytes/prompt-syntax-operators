# G14 named inputs on a fixed graph

## What this changes

Two steps can have the correct dependency edge while exchanging the wrong fields. Ordering two reports before a comparison leaves open which report supplies the minuend and which supplies the subtrahend. G14 tests a candidate operator that binds named consumer inputs to fields in named worker outputs. The notation and host parser are confined to this experiment.

## Design and prediction

Four briefs form two reversal pairs. Both numbers come from different reports in the first pair and from different fields of the same report in the second. Within a pair, the packet and inventory stay fixed while the input bindings exchange places. The correct signed difference must reverse. Scripted worker outputs isolate binding from upstream extraction. Catalog names reach the binder; the values themselves reach only the host. A fresh consumer session sees the values under their assigned input names and must compute observed minus baseline. Its input excludes the brief and scoring key.

| Arm | How bindings reach the consumer |
|---|---|
| Human English | A model reads a handwritten directive and emits a binding map. |
| Raw notation | A model reads the candidate bracketed directives and their legend and emits a map. |
| Expanded English | The host parses those same directives and renders canonical English for the same model binder. |
| Host binding | The host parses the same directives and supplies the mapped values directly to the consumer. |

Use one first attempt per assignment in seeded order. The host checks that both requested inputs resolve to fields that exist. A structurally valid but reversed model map is executed as returned and scored as a binding error. Invalid maps stop their assignment before the consumer. Missing attempts remain in the denominator. Model binder and consumer use the established Luna xhigh client wrapper with tools disabled.

## Decision rule

Report exact binding maps, usable final answers, correct reversal pairs, calls, and cached/uncached input and output tokens. The plan passes only if the binding map and the signed result are correct. A deterministic host parse is an implementation control on supported syntax. The host arm uses one fewer model call by design. A correct consumer arithmetic result under a wrong map cannot rescue the plan. Ties on four packets retain the existing default. Confirm generality, cost savings and authoring preferences on separate, reserved tasks before adopting middleware.

## Result on 2026-12-09

| Arm | Usable plans | Both cross-report directions | Both within-report directions | Calls | Uncached input | Cached input | Output |
|---|---:|---|---|---:|---:|---:|---:|
| Human English | 3/4 | Yes | No | 7 | 39,868 | 43,776 | 723 |
| Taught notation | 4/4 | Yes | Yes | 8 | 43,233 | 51,072 | 419 |
| Expanded English | 3/4 | No | Yes | 7 | 39,638 | 43,776 | 544 |
| Host binding | 4/4 | Yes | Yes | 4 | 14,942 | 32,512 | 121 |

Two model binders added a literal `report.` prefix to each catalog entry. Both assignments stopped at the binding check, before any consumer received numbers. Every launched consumer returned the correct signed difference. A secondary inspection that removes the extra prefix recovers both intended maps, but the original failure counts stand. The [archive](data/g14-binding-observations.jsonl) is from the design frozen at `ca309a0`. Reproduce the counts from the repository root with `python research/analysis/coordination/binding_trial.py research/data/g14-binding-observations.jsonl`.

The host-binding arm resolved the authored expression and saved one model call per successful plan relative to the raw-notation arm. This is a predictable consequence of the two execution paths. With a tiny fixed grammar, the host can reliably resolve these references. The experiment leaves open whether authoring the references is easier or less error-prone for people.

## Follow-up prediction

An output instruction showing the schematic path `report.field` may invite the binder to copy the word `report`. Compare the original English shape instruction with a directive to copy one listed path verbatim. Keep the four English directives and the fresh catalog identical across arms. Use eight first calls in seeded order, score exact maps without correction, and record a tie as inconclusive about improvement. This is a targeted development probe selected after inspecting G14. It measures the binder stage only.

Both wordings produced the exact map for all four fresh briefs (4/4 each). The error did not recur under the original wording, so this sample provides no estimate of the improvement from changing it. Preserve the observed G14 failures and the exact-path check. Replay the [eight first answers](data/g14-catalog-copy-observations.jsonl) with `python research/analysis/coordination/catalog_copy_probe.py research/data/g14-catalog-copy-observations.jsonl`.
