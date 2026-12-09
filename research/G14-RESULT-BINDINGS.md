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
