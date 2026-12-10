"""Verify first-attempt G15 transcripts and attribute paired plan outcomes offline."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

import g15_design as design
from derive_graph import resolve_inputs
from runner import _parse_json_answer


ARMS = ("manual", "generated")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def same(left, right):
    # Keep JSON booleans distinct from integer readings.
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def answer(call):
    if call is None or call.get("error") or not isinstance(call.get("answer"), str):
        return None
    try:
        return _parse_json_answer(call["answer"])
    except (TypeError, ValueError):
        return None


def first_row(report, lot):
    rows = [r for r in report["rows"] if r["lot"] == lot]
    require(len(rows) == 1, "The assigned report must uniquely identify the requested lot")
    return rows[0]


def finding(inputs):
    report = inputs["source"]
    row = first_row(report, inputs["lot"])
    return {"source_id": report["source_id"], "lot": row["lot"],
            "units": row["units"], "revision": row["revision"]}


def check_arm(name, case_id, arm, captures):
    packet = design.CASES[case_id]
    key = design.expected(case_id)
    failures = []
    seen = []
    effective = {}

    def request(call_id, inputs, stage, role):
        if call_id is None:
            failures.append([stage, "call absent"])
            return None
        cap = captures[call_id]
        require(cap["stage"] == role, f"{case_id}/{name}/{stage}: request executed by wrong role")
        require(same(cap["messages"], inputs), f"{case_id}/{name}/{stage}: dispatched input mismatch")
        seen.append(call_id)
        obj = answer(cap)
        if obj is None:
            failures.append([stage, "client failure" if cap.get("error") else "unusable response"])
        return obj

    def finish():
        return {"passed": not failures, "first_failure": failures[0] if failures else None,
                "failures": failures, "effective_sources": effective, "calls": list(dict.fromkeys(seen))}

    if name == "manual":
        require(arm["planner_call"] is None, "A manual arm unexpectedly invoked the planner")
        plan = design.REFERENCE
    else:
        plan = request(arm["planner_call"], design.planner_messages(), "planning", "planner")
    require(same(arm["plan"], plan), f"{case_id}/{name}: plan differs from its author")
    try:
        design.validate(plan)
    except (ValueError, KeyError, TypeError):
        if not failures:
            failures.append(["structural validation", "plan rejected"])
        require(not arm["worker_calls"] and not arm["reconcile_call"] and not arm["audit_call"]
                and arm["delivered"] is None, "Rejected plan reached a downstream stage")
        return finish()

    tasks = plan["tasks"]
    readers = sorted(n for n, spec in tasks.items() if spec["outputs"] == ["finding"])
    coordinator = plan["returns"]["outcome"].split(".")[0]
    coord = tasks[coordinator]["inputs"]
    for port, source in (("available", "harbor"), ("requested", "quay")):
        node, _ = coord[port].split(".")
        effective[port] = tasks[node]["inputs"]["source"]
        if effective[port] != "packet." + source:
            failures.append(["source binding", f"{port} does not read {source}"])

    outputs = {"packet": packet}
    for node in readers:
        inputs = resolve_inputs(tasks[node]["inputs"], outputs)
        obj = request(arm["worker_calls"].get(node), design.worker_messages(inputs), f"source reading ({node})", "worker")
        if obj is not None:
            if not same(obj, finding(inputs)):
                failures.append(["source reading", f"{node}: finding differs from assigned source"])
            outputs[node] = {"finding": obj}
    if any(n not in outputs for n in readers):
        require(not arm["reconcile_call"] and not arm["audit_call"] and arm["delivered"] is None,
                "Downstream activity without a required worker finding")
        return finish()
    if arm["reconcile_call"] is None:
        failures.append(["reconciliation", "coordinator did not run"])
        require(not arm["audit_call"] and arm["delivered"] is None, "Result without coordinator")
        return finish()
    bound = resolve_inputs(coord, outputs)
    outcome = request(arm["reconcile_call"], design.coordinator_messages(bound), "reconciliation", "coordinator")
    if outcome is None:
        require(not arm["audit_call"] and arm["delivered"] is None, "Result without a coordinator answer")
        return finish()
    route = outcome.get("route")
    delivered = arm["delivered"]
    if set(outcome) != {"route", "decision", "delta", "brief"} or not isinstance(outcome.get("brief"), str):
        failures.append(["reconciliation", "coordinator response does not satisfy its field contract"])
    if route != key["route"]:
        failures.append(["reconciliation", f"route {route!r}, expected {key['route']}"])
    if route == "AUDIT":
        if outcome.get("decision") is not None or outcome.get("delta") is not None:
            failures.append(["reconciliation", "audit route also supplied a provisional decision or delta"])
        brief = outcome.get("brief")
        if not isinstance(brief, str) or not re.search(r"\b" + re.escape(packet["lot"]) + r"\b", brief):
            failures.append(["audit brief", "requested lot missing"])
        if arm["audit_call"]:
            record = request(arm["audit_call"], design.audit_messages(brief), "audit result", "audit")
        else:
            record = None
            failures.append(["audit result", "audit not dispatched"])
        if record is not None:
            signed = first_row(design.REGISTER, packet["lot"])
            if not same(record, {k: signed[k] for k in ("lot", "delta", "decision", "receipt")}):
                failures.append(["audit result", "wrong signed record"])
            if delivered is not None:
                require(same(delivered, {"route": route, **{k: record.get(k) for k in ("decision", "delta", "receipt")}}),
                        "Delivery differs from the actual audit worker response")
        else:
            require(delivered is None, "Delivery without an audit answer")
    else:
        require(not arm["audit_call"], "Unexpected audit without coordinator authorization")
        if route == "DIRECT" and (outcome.get("decision") != key["decision"]
                                   or not same(outcome.get("delta"), key["delta"])):
            failures.append(["reconciliation", "direct decision or delta differs from key"])
        if delivered is not None:
            require(same(delivered, {"route": route, "decision": outcome.get("decision"),
                                     "delta": outcome.get("delta"), "receipt": None}),
                    "Delivery differs from the actual coordinator response")
    if not same(delivered, key):
        failures.append(["delivery", "delivered result differs from case key"])
    return finish()


def metrics(records):
    tokens = Counter()
    for record in records:
        tokens.update(record.get("usage") or {})
    return {
        "calls": len(records),
        "missing_usage": sum(not r.get("usage") for r in records),
        "missing_elapsed": sum(r.get("elapsed_seconds") is None for r in records),
        "uncached_input": tokens["input_tokens"] - tokens["cached_input_tokens"],
        "cached_input": tokens["cached_input_tokens"], "output": tokens["output_tokens"],
        "sum_call_seconds": round(sum(r.get("elapsed_seconds") or 0 for r in records), 3),
    }


def logical_seconds(arm, caps):
    """Model-call critical path assuming both ready source workers start together."""
    worker = list(arm["worker_calls"].values())
    sequential = [arm[k] for k in ("planner_call", "reconcile_call", "audit_call") if arm[k] is not None]
    if any(caps[k].get("elapsed_seconds") is None for k in worker + sequential):
        return None
    return round(max((caps[k]["elapsed_seconds"] for k in worker), default=0.0)
                 + sum(caps[k]["elapsed_seconds"] for k in sequential), 3)


def replay(rows, *, live=False):
    require(len(rows) == 4 and {r["case"] for r in rows} == set(design.CASES), "Incomplete G15 grid")
    physical = []
    results = []
    logical = {name: [] for name in ARMS}
    for row in rows:
        require(row.get("attempt") == 1, "G15 requires the first attempt for each packet")
        captures = {c["id"]: c for c in row["calls"]}
        require(len(captures) == len(row["calls"]), "Duplicate physical call ID")
        if live:
            for cap in captures.values():
                if cap.get("error"):
                    continue
                profile = cap.get("profile") or cap
                require((profile.get("model"), profile.get("effort"), cap.get("exit_code")) == ("gpt-6-luna", "xhigh", 0)
                        and bool(cap.get("answer")) and bool(cap.get("usage"))
                        and "agent_message" in cap.get("item_types", [])
                        and set(cap["item_types"]) <= {"agent_message", "reasoning"},
                        f"{cap['id']}: invalid live capture")
                wrapper = cap.get("wrapper", cap.get("instruction_file_text"))
                expected_wrapper = ("Answer the user directly in English. Use no tools. "
                                    "Return only your answer to the task.\n\n" + cap["messages"][0]["content"])
                require(wrapper == expected_wrapper, f"{cap['id']}: different client instructions")
        fingerprints = {(c["stage"], json.dumps(c["messages"], sort_keys=True)) for c in row["calls"]}
        require(len(fingerprints) == len(captures), "Repeated same-role request within one pair")
        used = set()
        memberships = Counter()
        cell = {"case": row["case"]}
        for name in ARMS:
            scored = check_arm(name, row["case"], row["arms"][name], captures)
            ids = scored.pop("calls")
            used.update(ids)
            memberships.update(ids)
            logical[name].extend(captures[k] for k in ids)
            scored["logical_critical_path_seconds"] = logical_seconds(row["arms"][name], captures)
            cell[name] = scored
        require(used == set(captures), "Unattributed physical calls")
        cell["physical_calls"] = len(captures)
        cell["shared_across_arms"] = sum(count == 2 for count in memberships.values())
        cell["wall_seconds"] = row.get("wall_seconds")
        results.append(cell)
        physical.extend(captures.values())
    by_arm = {}
    for name in ARMS:
        passed = sum(c[name]["passed"] for c in results)
        usage = metrics(logical[name])
        per_usable = {k: round(usage[k] / passed, 2) if passed and not usage["missing_usage"] else None
                      for k in ("uncached_input", "cached_input", "output")}
        by_arm[name] = {"passed": passed, "plans": len(rows), **usage, "tokens_per_usable": per_usable}
    require(len({c["id"] for c in physical}) == len(physical), "Reused physical ID across packets")
    totals = metrics(physical)
    if all(isinstance(r.get("wall_seconds"), (int, float)) for r in rows):
        totals["case_wall_seconds"] = round(sum(r["wall_seconds"] for r in rows), 3)
    return {"paired": results, "physical": totals, "arms": by_arm}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay([json.loads(l) for l in args.archive.read_text(encoding="utf-8").splitlines()],
                            live=True), indent=2))
