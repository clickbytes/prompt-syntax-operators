"""Export and replay the frozen 15-plan G11 first series. No model calls."""
import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import median

from runner import (ARM_DIRECTIVES, CASES, CHECKS, WORKER_TO_SOURCE, _parse_json_answer,
                    _reconcile_request, _score_reconciliation, _source_prompt)


NODES = (*CHECKS, "reconcile")
CAPTURE_FIELDS = ("id", "series", "messages", "instruction_file_text", "answer", "usage",
                  "client", "model", "effort", "elapsed_seconds", "exit_code", "item_types")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def export(promptfoo):
    cells = []
    for cell in json.loads(promptfoo.read_bytes())["results"]["results"]:
        result = json.loads(cell["response"]["output"])
        arm, case = cell["prompt"]["raw"], cell["vars"]["case"]
        label = f"{arm}/{case}"
        require((arm, case, "luna") == (result["arm"], result["case"], result["backend"]), label)
        path = Path(result["trace_dir"]) / "outputs"
        stages = {}
        for node in NODES:
            matches = list((path / node / "live_capture").glob("*.json"))
            require(len(matches) == 1, f"{label}/{node}: expected one completed call, found {len(matches)}")
            capture = json.loads(matches[0].read_bytes())
            stages[node] = {k: capture[k] for k in CAPTURE_FIELDS}
        run = json.loads((path / "run.json").read_bytes())
        require(run["passed"] == result["passed"] == cell["success"], f"{label}: inconsistent scores")
        cells.append(dict(arm=arm, case=case, stages=stages, passed=run["passed"],
                          decision=run["decision"], latency_ms=cell["latencyMs"]))
    return cells


def check_input(cap, prompt, cell_id, series):
    expected = [dict(role=role, content=value) for role, value in zip(("system", "user"), prompt)]
    require(cap["messages"] == expected, f"{cell_id}: message or handoff mismatch")
    require(cap["id"] == cell_id and cap["series"] == series, f"{cell_id}: assignment mismatch")
    require(cap["instruction_file_text"] == ("Answer the user directly in English. Use no tools. "
            "Return only your answer to the task.\n\n" + prompt[0]), f"{cell_id}: wrapper mismatch")
    require((cap["model"], cap["effort"], cap["exit_code"]) == ("gpt-6-luna", "xhigh", 0)
            and cap["item_types"] == ["agent_message"] and cap["usage"], f"{cell_id}: invalid capture")


def replay(cells):
    grid = {(arm, case) for arm in ARM_DIRECTIVES for case in CASES}
    require(len(cells) == len(grid) and {(c["arm"], c["case"]) for c in cells} == grid,
            "Missing, duplicate or unexpected first-attempt cell")
    scores = {}
    for c in cells:
        arm, case, stages = c["arm"], c["case"], c["stages"]
        key = CASES[case]
        prefix = f"g11-{case}-{arm}-"
        require(set(stages) == set(NODES), prefix + "incomplete node grid")
        workers = {}
        for node in CHECKS:
            cap = stages[node]
            prompt = _source_prompt(arm, key, WORKER_TO_SOURCE[node])
            check_input(cap, prompt, prefix + node, "g11-two-source-check")
            workers[node] = dict(_parse_json_answer(cap["answer"]), worker_id=node)
        cap = stages["reconcile"]
        check_input(cap, _reconcile_request(key, workers), prefix + "reconcile", "g11-reconcile")
        scored = _score_reconciliation(key, workers, _parse_json_answer(cap["answer"]))
        require((c["passed"], c["decision"]) == (scored["passed"], scored["decision"]), prefix + "score mismatch")
        scores[arm, case] = scored

    summary = {}
    for arm in ARM_DIRECTIVES:
        group = [c for c in cells if c["arm"] == arm]
        usage = Counter()
        for c in group:
            for cap in c["stages"].values():
                usage.update(cap["usage"])
        summary[arm] = {
            "passes": sum(scores[arm, c]["passed"] for c in CASES), "plans": len(group),
            "both_conflict_positions": all(scores[arm, c]["passed"] for c in ("conflict", "conflict_a")),
            "both_pending_positions": all(scores[arm, c]["passed"] for c in ("pending", "pending_a")),
            "failed_stages": {c: [k for k, s in scores[arm, c]["scores"].items() if not s["passed"]]
                              for c in CASES if not scores[arm, c]["passed"]},
            "uncached_input": usage["input_tokens"] - usage["cached_input_tokens"],
            "cached_input": usage["cached_input_tokens"], "output_tokens": usage["output_tokens"],
            "median_seconds": median(c["latency_ms"] for c in group) / 1000,
        }
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--from-promptfoo", type=Path)
    args = parser.parse_args()
    if args.from_promptfoo:
        cells = export(args.from_promptfoo)
        replay(cells)
        with args.archive.open("x", encoding="utf-8") as file:
            for cell in cells:
                file.write(json.dumps(cell) + "\n")
    cells = [json.loads(line) for line in args.archive.read_text(encoding="utf-8").splitlines()]
    print(json.dumps(replay(cells), indent=2))
