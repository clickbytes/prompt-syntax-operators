"""Reproduce the observed coordination series without contacting a model."""
import json
from collections import Counter
from pathlib import Path

import binding_trial
import catalog_copy_probe
import conditional_trial
import g11_series
import planner_trial
from derive_graph import resolve_inputs


DATA = Path(__file__).resolve().parents[2] / "data"


def load(name):
    return [json.loads(line) for line in (DATA / name).read_text(encoding="utf-8").splitlines()]


def replay():
    first = load("g11-handoff-observations.jsonl")
    plans = load("g12-planner-observations.jsonl")
    branches = load("g13-conditional-observations.jsonl")
    bindings = load("g14-binding-observations.jsonl")
    probe = load("g14-catalog-copy-observations.jsonl")

    requests, keys = planner_trial._make_design(planner_trial.SEED, include_crosstalk=True)
    if {r["id"]: r["messages"] for r in requests} != {r["id"]: r["messages"] for r in plans}:
        raise ValueError("G12 requests differ from frozen packets")
    archived_keys = load("g12-planner-keys.jsonl")
    if sorted(keys, key=lambda k: k["id"]) != sorted(archived_keys, key=lambda k: k["id"]):
        raise ValueError("G12 key differs from frozen design")

    # Post-collection check of the proposed common port representation.
    example = json.loads(Path(__file__).with_name("bound-plan.json").read_bytes())
    ports = example["tasks"]["reconcile"]["inputs"]
    for cell in first:
        stages = cell["stages"]
        sent = json.loads(stages["reconcile"]["messages"][1]["content"])
        produced = {node: {"finding": json.loads(stages[node]["answer"])} for node in ("check_a", "check_b")}
        produced["packet"] = {"claim": g11_series.CASES[cell["case"]]["claim"]}
        actual = resolve_inputs(ports, produced)
        if actual != {"claim": sent["claim"], "left": sent["findings"]["check_a"], "right": sent["findings"]["check_b"]}:
            raise ValueError("Bound plan differs from G11 archived handoff")
    for cell in bindings:
        if cell["consumer"] is not None:
            mapping = binding_trial.binding_for(cell["arm"], cell["case"], cell["binder"])
            sent = json.loads(cell["consumer"]["messages"][1]["content"])
            if resolve_inputs(mapping, binding_trial.REPORTS) != sent:
                raise ValueError("Bound plan differs from G14 archived inputs")

    calls = [c for row in first for c in row["stages"].values()] + plans
    for rows, stages in ((branches, ("coordinator", "child")), (bindings, ("binder", "consumer"))):
        calls.extend(r[s] for r in rows for s in stages if r[s] is not None)
    calls.extend(r["capture"] for r in probe)
    errors = Counter()
    usage = Counter()
    for call in calls:
        if call.get("error"):
            errors[call["error"]] += 1
            continue
        if ((call["model"], call["effort"], call["exit_code"]) != ("gpt-6-luna", "xhigh", 0)
                or not call["answer"] or call["item_types"] != ["agent_message"] or not call["usage"]):
            raise ValueError(f"Unexpected archived client activity for {call['id']}")
        usage.update(call["usage"])

    planner = planner_trial.replay(DATA / "g12-planner-observations.jsonl", DATA / "g12-planner-keys.jsonl")
    if not all(c["stored_score_matches"] for c in planner["cells"]):
        raise ValueError("G12 stored scores disagree with replay")
    return {
        "calls": {"attempted": len(calls), "with_usage": len(calls) - sum(errors.values()),
                  "errors": errors, "known_uncached_input": usage["input_tokens"] - usage["cached_input_tokens"],
                  "known_cached_input": usage["cached_input_tokens"], "known_output": usage["output_tokens"]},
        "G11": g11_series.replay(first),
        "G12": {"correct_graphs": planner["passed_cells"], "plans": planner["total_cells"]},
        "G13": conditional_trial.replay(DATA / "g13-conditional-observations.jsonl")["by_arm"],
        "G14": binding_trial.replay(DATA / "g14-binding-observations.jsonl")["by_arm"],
        "G14_copy_probe": catalog_copy_probe.replay(DATA / "g14-catalog-copy-observations.jsonl"),
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
