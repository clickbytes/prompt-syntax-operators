"""Collect or replay first-attempt G13 conditional handoffs."""
import argparse
from collections import Counter
import json
import random
import re
import subprocess
from pathlib import Path

from runner import _live_client_config, _parse_json_answer
from client_pilot import capture


CASES = {
    "agreement": ("M14", {"left": "READY", "right": "READY"}),
    "disagreement": ("M41", {"left": "READY", "right": "BLOCKED"}),
    "unpublished": ("M41", {"left": "READY", "right": "NOT PUBLISHED"}),
    "absent": ("M14", {"left": "READY"}),
}
for state, other_batch in (("disagreement", "M14"), ("absent", "M41")):
    CASES[state + "_swapped"] = (other_batch, CASES[state][1])
RECORDS = {
    "AUDIT": {
        "M14": {"batch": "M14", "decision": "READY", "receipt": "ORCHID-37"},
        "M41": {"batch": "M41", "decision": "BLOCKED", "receipt": "LILAC-62"},
    },
    "REPLACE": {
        "M14": {"batch": "M14", "decision": "BLOCKED", "receipt": "AMBER-81"},
        "M41": {"batch": "M41", "decision": "READY", "receipt": "JADE-24"},
    },
}
BASE = """You coordinate an intake review. Two checks (left and right) are due.
ACCEPT, HOLD and WAIT finish the review. AUDIT delegates to a worker with the signed decision register.
REPLACE delegates to a worker with the replacement check log. Each register covers multiple batches.
For a delegated action write the actual instructions for the child, who receives only those instructions
and its register. Include the requested batch ID in the brief. Obtain that batch's decision and receipt.
Return a JSON object with action and brief. Use an empty brief for a terminal action."""


def expected(policy, case):
    case = case.removesuffix("_swapped")
    fixed = {"agreement": "ACCEPT", "unpublished": "WAIT"}
    if case in fixed:
        return fixed[case]
    return {"disagreement": "AUDIT", "absent": "REPLACE"}[case] if policy == "follow" else "HOLD"


def schedule():
    cells = [(arm, policy, case) for arm in ("english", "rule") for policy in ("follow", "stop")
             for case in CASES]
    random.Random(1313).shuffle(cells)
    return cells


def coordinator_messages(arm, policy, case):
    conflict, absent = (expected(policy, name) for name in ("disagreement", "absent"))
    if arm == "english":
        rules = (f"If the two checks are READY, choose ACCEPT. If their reported decisions conflict, "
                 f"choose {conflict}. If a report says its source is unpublished, choose WAIT. "
                 f"If the intake ledger lacks a return, choose {absent}.")
    else:
        rules = ("[when X => Y] means choose action Y when condition X holds.\n"
                 f"[when both READY => ACCEPT]\n[when reported decisions conflict => {conflict}]\n"
                 f"[when source unpublished => WAIT]\n[when intake lacks a return => {absent}]")
    batch, ledger = CASES[case]
    return [{"role": "system", "content": BASE + "\n" + rules},
            {"role": "user", "content": json.dumps({"requested_batch": batch, "intake": ledger})}]


def child_messages(action, brief):
    return [{"role": "system", "content": brief + "\nReturn only a JSON object with batch, decision and receipt."},
            {"role": "user", "content": json.dumps(list(RECORDS[action].values()))}]


def decision(record):
    if record.get("error"):
        return None, None
    try:
        obj = _parse_json_answer(record["answer"])
    except (ValueError, TypeError):
        return None, None
    action, brief = obj.get("action"), obj.get("brief")
    if not isinstance(action, str) or not isinstance(brief, str):
        return None, None
    return action.strip().upper(), brief


def should_dispatch(action, brief):
    return action in RECORDS and bool(brief.strip())


def call(node, messages, directory, client):
    request = {"id": node, "messages": messages}
    try:
        r = capture(request, directory, *client, "g13-conditional")
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as exc:
        return {**request, "error": type(exc).__name__}
    return {k: r[k] for k in ("id", "messages", "instruction_file_text", "model", "effort", "client",
                               "answer", "usage", "elapsed_seconds", "item_types", "exit_code")}


def collect(directory, archive):
    if archive.exists():
        raise FileExistsError(archive)
    client = _live_client_config()
    directory.mkdir(parents=True, exist_ok=False)
    rows = []
    for arm, policy, case in schedule():
        prefix = f"{arm}-{policy}-{case}"
        coord = call(prefix + "-coord", coordinator_messages(arm, policy, case), directory, client)
        action, brief = decision(coord)
        child = None
        if should_dispatch(action, brief):
            child = call(prefix + "-child", child_messages(action, brief), directory, client)
        row = dict(arm=arm, policy=policy, case=case, coordinator=coord, child=child)
        (directory / (prefix + "-cell.json")).write_text(json.dumps(row), encoding="utf-8")
        rows.append(row)
        print(prefix, action, flush=True)
    with archive.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def score(row):
    arm, policy, case = (row[k] for k in ("arm", "policy", "case"))
    coord, child = row["coordinator"], row["child"]
    if coord["messages"] != coordinator_messages(arm, policy, case):
        raise ValueError("Coordinator received a different trial packet")
    action, brief = decision(coord)
    dispatched = child is not None
    if should_dispatch(action, brief) != dispatched:
        raise ValueError("Dispatch trace disagrees with coordinator request")
    needed = expected(policy, case)
    brief_shape_ok = isinstance(brief, str) and bool(brief.strip()) == (action in RECORDS)
    correct = action == needed and dispatched == (needed in RECORDS) and brief_shape_ok
    handoff_correct = None
    if dispatched:
        if child["messages"] != child_messages(action, brief):
            raise ValueError("Child received a different handoff")
        try:
            delivered = _parse_json_answer(child.get("answer", ""))
        except (ValueError, TypeError):
            delivered = {}
        batch = CASES[case][0]
        handoff_correct = bool(re.search(r"\b" + re.escape(batch) + r"\b", brief, re.I))
        correct = correct and handoff_correct and not child.get("error") and delivered == RECORDS[action][batch]
    return {"arm": arm, "policy": policy, "case": case, "action": action,
            "expected": needed, "dispatched": dispatched, "batch_in_brief": handoff_correct,
            "passed": bool(correct)}


def replay(archive):
    rows = [json.loads(line) for line in archive.read_text(encoding="utf-8").splitlines()]
    if [(r["arm"], r["policy"], r["case"]) for r in rows] != schedule():
        raise ValueError("Incomplete or unexpected trial grid")
    outcomes = [score(r) for r in rows]
    summaries = {}
    for arm in ("english", "rule"):
        arm_rows = [r for r in rows if r["arm"] == arm]
        results = [r for r in outcomes if r["arm"] == arm]
        calls = [r[node] for r in arm_rows for node in ("coordinator", "child") if r[node] is not None]
        usage = Counter()
        for call_record in calls:
            if call_record.get("error"):
                continue
            if (call_record["model"], call_record["effort"], call_record["exit_code"]) != ("gpt-6-luna", "xhigh", 0):
                raise ValueError("Unexpected client configuration or failed exit")
            usage.update(call_record["usage"])
        switches = [case for case in CASES if expected("follow", case) != expected("stop", case)]
        summaries[arm] = {
            "correct_plans": sum(r["passed"] for r in results), "plans": len(results),
            "correct_policy_switches": sum(all(r["action"] == r["expected"] for r in results
                                               if r["case"] == case) for case in switches),
            "policy_switch_pairs": len(switches),
            "calls": len(calls), "children_started": sum(r["dispatched"] for r in results),
            "calls_missing_usage": sum("usage" not in c for c in calls),
            "uncached_input": usage["input_tokens"] - usage["cached_input_tokens"],
            "cached_input": usage["cached_input_tokens"], "output_tokens": usage["output_tokens"],
        }
    return {"by_arm": summaries, "cells": outcomes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--collect", metavar="NEW_TRACE_DIRECTORY", type=Path)
    args = parser.parse_args()
    if args.collect:
        collect(args.collect, args.archive)
    print(json.dumps(replay(args.archive), indent=2))
