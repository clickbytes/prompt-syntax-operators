# Analysis guide

The [coordination harness](coordination/README.md) runs and traces the G11 handoffs, G12 plan checks and G13 routing examples.

How a reader reproduces each number. Every calculation the records or the manuscript quote has a row here: the claim, the script, its inputs, the command and what a run verifies. For a new or revised calculation, update its row in the same change.

## Rules for a calculation

- **Every random computation takes an explicit seed**, written in the script and in the iteration's method.
- **A table is written by its script and never typed.** A test regenerates it and compares it with the saved file; where a second implementation can check the result, it checks the newly generated table, not the saved one.
- **A figure that displays data is generated from the data**, not drawn.
- **An input records where it came from**: its source, its version or access date, and a checksum. Inputs that are not committed are listed in [`data/inputs.tsv`](../data/inputs.tsv).
- **A number is quoted with its denominator, its unit and its date.** A number with a time in it names what the time was.
- **Examples and self-tests are labelled as such**, and a missing input is named, not worked around.

## Guide

One table row per calculation, with these columns: the claim, the script, its inputs, the command, and what a run verifies.


| Study | Script | Input | Command from research | Output |
| --- | --- | --- | --- | --- |
| G1 architecture pilot | generation.py | data/generation-items.json | `python analysis/generation.py` | Deterministic assignments with separate system and user content |
| G1 preparation snapshot | freeze_generation.py | G1 assignments and scoring keys | `python analysis/freeze_generation.py analysis/results/g1-preparation` | Exact role-tagged messages, private coordinator key, frozen items and byte hashes |
| Client pilot outcomes | reproduce_client_results.py | Tracked G1–G5 observations, fixed designs and reviewer records | `python analysis/reproduce_client_results.py` | Recomputed target counts, source choices and usable answers; requires no model calls |
| Paired teaching cost | teaching_cost.py | G1 observations, coordinator keys and reconciled ratings | `python analysis/teaching_cost.py` | Signed token and target deltas for each task in four contrasts |

The exporter requires a new output directory. Send only the two objects in a request's messages array to its participant. Keep the keys and the copy of the input items with the coordinator.

Run `python analysis/check_snapshot.py analysis/results/g1-preparation` to independently verify hashes, run IDs, grid coverage, exact user payloads, roles and the correspondence between assignments and keys.

## Simulations

A simulation lives in `simulations/<model>/` with a README that states the question it answers, its parameters, the command and the check. Report what the model shows and how sensitive that is to its parameters separately from empirical support: a simulation changes the status of no observation.

Run 'python analysis/second_cycle.py' from the research directory to replay the five G6–G10 exact-answer comparisons from the archived client observations.
