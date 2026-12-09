"""G14 pilot for binding consumer inputs to fields in named worker outputs."""
import argparse
import json
import random
import re
import subprocess
from collections import Counter
from pathlib import Path

from runner import _live_client_config, _parse_json_answer
from client_pilot import capture


ARMS = ("english", "notation", "expanded", "host")
PORTS = ("observed", "baseline")
REPORTS = {"opal": {"east": 34, "west": 58}, "amber": {"east": 19, "west": 47}}
# English text, notation and key are maintained separately for this parser comparison.
CASES = {
    "cross_fwd": ("Compare Opal's east reading against Amber's west reading, using the latter as baseline.",
                  "[bind observed <- opal.east]\n[bind baseline <- amber.west]",
                  ("opal.east", "amber.west"), -13),
    "cross_rev": ("Use Opal's east reading as the baseline for Amber's west reading.",
                  "[bind baseline <- opal.east]\n[bind observed <- amber.west]",
                  ("amber.west", "opal.east"), 13),
    "within_fwd": ("Use Amber's east reading as the baseline for its west reading.",
                   "[bind baseline <- amber.east]\n[bind observed <- amber.west]",
                   ("amber.west", "amber.east"), 28),
    "within_rev": ("Compare Amber's east reading against its west reading, using the latter as baseline.",
                   "[bind observed <- amber.east]\n[bind baseline <- amber.west]",
                   ("amber.east", "amber.west"), -28),
}
BINDER = ("Fill both inputs for the next worker. Return only a JSON object with observed and baseline, "
          "each containing an exact catalog path written as report.field.\n")
LEGEND = "[bind P <- R.F] assigns field F from report R to input P.\n"
CONSUMER = ("Return only a JSON object with a single integer field delta. "
            "Compute observed minus baseline using the two supplied values.")


def catalog():
    return {f"{source}.{field}": value for source, fields in REPORTS.items() for field, value in fields.items()}


def validate_map(mapping):
    if set(mapping) != set(PORTS) or any(not isinstance(v, str) or v not in catalog() for v in mapping.values()):
        raise ValueError("Both input ports need a valid catalog path")
    return mapping


def compile_bindings(directive):
    mapping = {}
    for line in directive.splitlines():
        match = re.fullmatch(r"\[bind (observed|baseline) <- ([a-z]+\.[a-z]+)\]", line)
        if not match or match[1] in mapping:
            raise ValueError(f"Invalid or duplicate binding: {line!r}")
        mapping[match[1]] = match[2]
    return validate_map(mapping)


def messages(instruction, payload):
    return [{"role": "system", "content": instruction},
            {"role": "user", "content": json.dumps(payload)}]


def binder_messages(arm, case):
    english, raw, _, _ = CASES[case]
    if arm == "english":
        directive = english
    elif arm == "notation":
        directive = LEGEND + raw
    elif arm == "expanded":
        mapping = compile_bindings(raw)
        directive = "\n".join(f"Assign the value of {mapping[p]} to the {p} input." for p in PORTS)
    else:
        raise ValueError(arm)
    return messages(BINDER + directive, {"available_paths": list(catalog())})


def bound_values(mapping):
    return {p: catalog()[mapping[p]] for p in PORTS}


def schedule():
    cells = [(arm, case) for arm in ARMS for case in CASES]
    random.Random(1414).shuffle(cells)
    return cells


def compact_call(node, inputs, directory, client):
    try:
        r = capture({"id": node, "messages": inputs}, directory, *client, "g14-field-bindings")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        return {"id": node, "messages": inputs, "error": type(exc).__name__}
    return {k: r[k] for k in ("id", "messages", "instruction_file_text", "model", "effort", "client",
                               "answer", "usage", "elapsed_seconds", "item_types", "exit_code")}


def binding_for(arm, case, binder):
    if arm == "host":
        return compile_bindings(CASES[case][1])
    try:
        return validate_map(_parse_json_answer(binder.get("answer", "")))
    except (TypeError, ValueError):
        return None


def score(row):
    arm, case, binder, consumer = (row[k] for k in ("arm", "case", "binder", "consumer"))
    if (arm == "host") != (binder is None):
        raise ValueError("Unexpected binder assignment")
    if binder and binder["messages"] != binder_messages(arm, case):
        raise ValueError("Unexpected binder input")
    mapping = binding_for(arm, case, binder)
    if (mapping is None) != (consumer is None):
        raise ValueError("Unexpected consumer dispatch")
    if consumer and consumer["messages"] != messages(CONSUMER, bound_values(mapping)):
        raise ValueError("Consumer saw a different binding")
    try:
        result = _parse_json_answer((consumer or {}).get("answer", ""))
    except (TypeError, ValueError):
        result = {}
    _, _, key, delta = CASES[case]
    binding_ok = mapping == dict(zip(PORTS, key))
    result_ok = set(result) == {"delta"} and type(result["delta"]) is int and result["delta"] == delta
    return {"arm": arm, "case": case, "binding_ok": binding_ok, "result_ok": result_ok,
            "delta": result.get("delta"), "passed": binding_ok and result_ok}


def collect(directory, archive):
    if archive.exists():
        raise FileExistsError(archive)
    client = _live_client_config()
    directory.mkdir(parents=True, exist_ok=False)
    rows = []
    for arm, case in schedule():
        prefix = arm + "-" + case
        binder = None if arm == "host" else compact_call(prefix + "-binder", binder_messages(arm, case), directory, client)
        mapping = binding_for(arm, case, binder)
        consumer = None
        if mapping is not None:
            consumer = compact_call(prefix + "-consumer", messages(CONSUMER, bound_values(mapping)), directory, client)
        row = dict(arm=arm, case=case, binder=binder, consumer=consumer)
        (directory / (prefix + "-cell.json")).write_text(json.dumps(row), encoding="utf-8")
        rows.append(row)
        print(prefix, score(row)["passed"], flush=True)
    with archive.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def replay(archive):
    rows = [json.loads(line) for line in archive.read_text(encoding="utf-8").splitlines()]
    if [(r["arm"], r["case"]) for r in rows] != schedule():
        raise ValueError("Incomplete or unexpected trial grid")
    results = [score(row) for row in rows]
    summary = {}
    for arm in ARMS:
        passed = {r["case"]: r["passed"] for r in results if r["arm"] == arm}
        calls = [r[node] for r in rows if r["arm"] == arm for node in ("binder", "consumer") if r[node] is not None]
        usage = Counter()
        for c in calls:
            if "error" in c:
                continue
            if (c["model"], c["effort"], c["exit_code"]) != ("gpt-6-luna", "xhigh", 0):
                raise ValueError("Unexpected client configuration or failed exit")
            usage.update(c["usage"])
        summary[arm] = {"passed": sum(passed.values()), "plans": len(passed), "calls": len(calls),
                        "both_cross": passed["cross_fwd"] and passed["cross_rev"],
                        "both_within": passed["within_fwd"] and passed["within_rev"],
                        "calls_missing_usage": sum("usage" not in c for c in calls),
                        "uncached_input": usage["input_tokens"] - usage["cached_input_tokens"],
                        "cached_input": usage["cached_input_tokens"], "output_tokens": usage["output_tokens"]}
    return {"by_arm": summary, "cells": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--collect", metavar="NEW_TRACE_DIRECTORY", type=Path)
    args = parser.parse_args()
    if args.collect:
        collect(args.collect, args.archive)
    print(json.dumps(replay(args.archive), indent=2))
