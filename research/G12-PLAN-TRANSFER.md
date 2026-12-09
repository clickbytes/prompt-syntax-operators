# G12 planner-only transfer development trial

## Purpose

This is a small development trial of whether a planner can infer task dependencies from data requirements across several graph shapes. It tests planning only: a proposed graph is scored before any task is executed, and the script never starts workers.

The existing G12 candidate-plan check asks whether a proposed graph matches one fixed three-node join. This trial uses multiple different dependency structures so a planner cannot succeed by repeating one reference chain. It does not validate unrestricted planning or establish an empirical advantage for planning.

## Design

The default design has five graph types, each shown in two paired variants, for ten cells. The four core types are fan-in, a serial dependency chain, independent parallel deliverables, and fork-join. The optional crosstalk control uses two tasks about the same release topic that do not depend on each other; only the check-count task feeds the recommendation task. Run `--without-crosstalk` to omit that pair.

Each pair preserves the same task meanings and dependency structure while changing the task IDs to randomly assigned neutral labels and shuffling the task description order. The case names, logical labels and correct graph are kept in `keys/private-key.jsonl`; only neutral task IDs and task descriptions go to the planner. The design seed is recorded in the manifest.

The trial uses one plain-English instruction arm. There is no established planning operator in the current notation set, so introducing named and ASCII spellings would add a second question. Keeping the instruction fixed isolates the planning task. Each prompt asks for exactly two JSON fields: `nodes` and `dependencies`; an empty `dependencies` array is required when the tasks are independent.

## Scoring

The private key lists the required task IDs and the data dependencies implied by the task descriptions. The scorer compares reachability, not the exact edge list. It accepts a direct edge, an equivalent path through other tasks, or extra direct edges that do not change the graph’s reachability.

For each answer it reports:

- **Node inventory:** missing, extra and duplicate task IDs.
- **Missing relations:** required predecessor relationships that the proposed graph does not imply.
- **Gratuitous relations:** task orderings implied by the proposed graph that the brief does not require.
- **Format and graph validity:** both fields must be present, dependencies must be an array even when empty, dependency endpoints must be known task IDs, and the graph must be acyclic.

The paired summary records each variant separately and whether both variants passed. The parallel deliverables and crosstalk packets are negative controls for unnecessary ordering. A miss and a gratuitous relation remain separate outcomes.

## Capture and resumption

Live cells use `research/analysis/client_pilot.py`’s `capture()` wrapper, which fixes the profile at GPT-6 Luna, xhigh. One first answer is saved for each cell with its exact messages, answer, elapsed time, usage and item types. Before a score can pass, the raw capture must report the expected model and effort, exit code zero, a completed turn, an agent message, and no unexpected item types. The compact record retains the candidate score and marks a failed capture as unaccepted.

Each invocation creates a unique directory under `research/analysis/coordination/runs/`. The private key, requests and attempt records are separate files. `--resume PATH` reuses that run directory and skips every recorded attempt. A leftover lock or partial file stops resumption for that cell; the script does not automatically retry or repeat a possibly started call.

## Commands

From `research/analysis/coordination`, run the credential-free fixture to check the design and scorer without participant calls:

```powershell
.venv\Scripts\python.exe planner_trial.py --fixture
```

For a future, explicitly authorized development collection, start a live run with a small limit, then resume the same directory to complete it:

```powershell
.venv\Scripts\python.exe planner_trial.py --live --limit 2
.venv\Scripts\python.exe planner_trial.py --live --resume runs\planner-trial-<run-id>
```

The fixture emits plans using the full transitive closure, so it checks that equivalent edge lists are accepted. It records zero participant calls. The implementation smoke run used fixture mode only; no live dispatch was made.

## Interpretation

Report cell-level and paired-variant results by graph type. These prompts are a development sample for checking whether the task, capture wrapper and scorer behave as intended. A later validation should use reserved task wording, frozen criteria, an appropriate comparison condition and independent review of the private-key mapping before any outcome is interpreted as evidence about planning generally.

## First series and offline replay

The first live series completed all ten cells: 10/10 cell scores passed, with both neutral-ID variants passing for each of the five graph types. The portable first-attempt records are in [`g12-planner-observations.jsonl`](data/g12-planner-observations.jsonl). The separate coordinator key is under the archived run directory at `analysis/coordination/runs/g12-first-series/planner-trial-20261209T151455.457945Z-d5398710/keys/private-key.jsonl`.

Replay the compact archive and compare its stored scores to a separate offline implementation that rebuilds node inventory, acyclicity and transitive reachability from the answer and private key:

```powershell
research\analysis\coordination\.venv\Scripts\python.exe research\analysis\coordination\planner_trial.py --replay research\data\g12-planner-observations.jsonl --key-file research\data\g12-planner-keys.jsonl
```

The replay checks all ten IDs, pair/variant identity, capture metadata and validation flags, recomputed scores, and agreement with the saved score fields. It exits successfully only when all ten cells pass. This replay made no model calls. The compact archive retains the capture validator's `completed_turn` check, not the original raw event stream, so replay can verify the recorded flag but cannot independently inspect that event again.

The result is limited to one Luna xhigh profile, one English instruction arm, ten first attempts across five hand-authored task types, and three or four tasks per graph. It includes no child execution or downstream outcome, and it does not compare planning with another instruction strategy. The offline replay verifies record-to-key scoring consistency; it does not independently establish that the key itself is the only defensible reading of each brief. Treat 10/10 as a development result for these packets, not validation of unrestricted planning.
