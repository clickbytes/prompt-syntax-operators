# Coordination experiments

For the completed series, run `python replay_series.py` from this directory. It uses the checked-in portable records and the Python standard library. See [the coordination graph and decisions](../../COORDINATION.md) for study scope and interpretation. The setup below is needed for the Promptfoo and LangGraph examples.

Run these commands from `research/analysis/coordination`. The workspace uses the existing Codex client for Luna and installs the optional evaluation tools locally. To recreate the tested Windows environment with Python 3.14 and Node 24, run:

```powershell
uv venv --python 3.14 .venv
uv pip sync requirements.txt --python .venv/Scripts/python.exe
npm ci
```

## G11 handoffs

`npm run eval` exercises the three instruction spellings (English, named and ASCII) against the agreement, conflict and pending-report packets. Each plan has two concurrent source checks followed by one coordinator call. Promptfoo runs one plan at a time. The default participant is a deterministic fixture. Its score checks the wiring of the experiment.

To run the same matrix with the existing signed-in Luna client, set `$env:COORDINATION_BACKEND = 'luna'` before the command. A complete live matrix uses 27 participant calls. Set it back to `'fixture'` to return to offline evaluation. Input, output and intermediate task records are kept in separate run directories under `runs/`. Disable Promptfoo response caching when comparing fresh attempts, as the supplied npm script does.

The three spellings are experimental. The coordinator receives the source workers' returned findings. Inspect those findings alongside the final decision when scoring a plan. The host enforces the G11 dependency order.

For one live handoff use `.venv\Scripts\python.exe runner.py --live --arm english --case conflict`. Each source worker receives only its assigned report. The live coordinator receives the claim and their returned findings. This fixture design tests handoffs with source isolation enforced by the host. A source-selection experiment with distractors would require a different packet.

For the first live comparison, use `npm run eval -- -c g11-paired.yaml`. The expanded manifest pairs conflict and pending with the same reports swapped between workers. It has 15 plans (45 participant calls with the Luna backend). Use one first attempt per cell, exclude earlier smoke runs, and count a plan as successful only if both workers supply the correct source, verdict and facts and the coordinator supplies the correct route and decision. Report each case and spelling separately. Compare the agreement case with the two versions of each change while holding the other source fixed. These contrasts test sensitivity to each source on this packet.

## G12 candidate plans

Run `.venv\Scripts\python.exe runner.py --plan reference-plan.json` to validate a dependency map offline. For a live planner smoke test, `--generate-plan` requests a map from Luna and checks it before starting the fixture workers. Adding `--live` also sends the accepted plan's worker and coordinator requests to Luna. The checker currently scores the two-check join with fixed task IDs.

## G13 conditional routing

Run `.venv\Scripts\python.exe routes.py --fixture all` for the LangGraph routing examples. The fixtures include conflicting findings, a pending report and a missing worker. Each route records the selected branch. A routing example exercises the host's decision about the next step.

To replay the host routing decision on a captured handoff, run `.venv\Scripts\python.exe routes.py --input runs/<trace>/outputs/run.json` with the actual trace directory. Run `.venv\Scripts\python.exe -m unittest test_coordination` for the offline regression checks.

## G15 paired plan execution

From this directory, run `python g15_score.py ../../data/g15-paired-plans.jsonl` to reconstruct both arms from the archived first attempts. The output shows each plan's effective source bindings, first failure, physical usage and logical cost per usable plan. Run `python -m unittest test_g15` for the offline controls, including a valid port swap that produces a misleadingly correct final receipt.

The [G15 protocol and results](../../G15-PAIRED-PLANS.md) specify the four packet changes and scoring rules. For a separate live replication, `python g15_execute.py --series runs/replication.jsonl` calls the signed-in Luna client and requires a new output file in an existing directory. Each completed pair is flushed to that file. Raw client traces stay under `runs/g15/`.
