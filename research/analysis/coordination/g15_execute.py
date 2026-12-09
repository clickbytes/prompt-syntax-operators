"""Execute a paired G15 plan from an injected capture callback; never retries calls."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs" / "g15"
ANALYSIS = HERE.parent
if str(ANALYSIS) not in sys.path:
    sys.path.insert(0, str(ANALYSIS))


def _messages(value: Any) -> list[dict[str, str]]:
    if isinstance(value, tuple) and len(value) == 2 and all(isinstance(v, str) for v in value):
        value = [{"role": "system", "content": value[0]}, {"role": "user", "content": value[1]}]
    if not isinstance(value, list) or not all(
        isinstance(m, dict) and isinstance(m.get("role"), str) and isinstance(m.get("content"), str)
        for m in value
    ):
        raise ValueError("Design messages must be a system/user message list")
    return [{"role": m["role"], "content": m["content"]} for m in value]


def _object(answer: Any) -> dict[str, Any]:
    if not isinstance(answer, str):
        raise ValueError("capture has no text answer")
    text = answer.strip()
    if text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip() == "```":
            lines.pop()
        text = "\n".join(lines).strip()
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("capture answer must be a JSON object")
    return value


def luna_capture(trace_dir: Path):
    """Return a durable G1 client_pilot.capture adapter; invoking it is live dispatch."""
    from client_pilot import capture
    executable = shutil.which("codex.cmd") or shutil.which("codex")
    version = subprocess.check_output([executable, "--version"], text=True).strip() if executable else None

    def call(call_id: str, stage: str, messages: list[dict[str, str]]) -> dict[str, Any]:
        if not executable:
            return {"error": "CodexUnavailable", "client": None,
                    "profile": {"model": "gpt-6-luna", "effort": "xhigh"}}
        destination = trace_dir / "captures" / call_id
        destination.mkdir(parents=True, exist_ok=False)
        error = None
        try:
            record = capture({"id": call_id, "messages": messages}, destination,
                             executable, version, f"g15-{stage}")
        except Exception as exc:
            error = type(exc).__name__
            saved = destination / (call_id + ".json")
            record = json.loads(saved.read_text(encoding="utf-8")) if saved.is_file() else {}
            if isinstance(exc, subprocess.TimeoutExpired):
                for label, content in (("stdout", exc.stdout), ("stderr", exc.stderr)):
                    if content:
                        (destination / (label + ".partial")).write_bytes(
                            content if isinstance(content, bytes) else content.encode("utf-8"))
        return {"error": error, "answer": record.get("answer"), "usage": record.get("usage"),
                "elapsed_seconds": record.get("elapsed_seconds"),
                "item_types": record.get("item_types"),
                "wrapper": record.get("instruction_file_text"), "client": version,
                "profile": {"model": record.get("model", "gpt-6-luna"), "effort": record.get("effort", "xhigh")},
                "exit_code": record.get("exit_code")}
    return call


def _compact(call_id: str, stage: str, messages: list[dict[str, str]], invoke, case_start: float) -> dict[str, Any]:
    started = time.monotonic()
    base = {"id": call_id, "stage": stage, "messages": messages,
            "answer": None, "usage": {}, "elapsed_seconds": None,
            "item_types": [], "wrapper": None, "client": None,
            "profile": {}, "error": None,
            "start_s": round(started - case_start, 6), "end_s": None}
    try:
        result = invoke(call_id, stage, messages)
        if not isinstance(result, Mapping):
            raise TypeError("capture callback must return an object")
        for field in ("answer", "usage", "elapsed_seconds", "item_types", "wrapper",
                      "client", "profile", "exit_code", "error"):
            if field in result:
                base[field] = result[field]
        if result.get("error"):
            raw_error = str(result["error"])
            base["error"] = raw_error if raw_error.isidentifier() and len(raw_error) <= 48 else "capture_error"
    except Exception as exc:
        base["error"] = type(exc).__name__
    finished = time.monotonic()
    base["end_s"] = round(finished - case_start, 6)
    if not isinstance(base.get("elapsed_seconds"), (int, float)):
        base["elapsed_seconds"] = round(finished - started, 6)
    return base


def _stage(spec: Mapping[str, Any]) -> str:
    outputs = spec.get("outputs")
    if outputs == ["finding"]:
        return "worker"
    if outputs == ["outcome"]:
        return "coordinator"
    raise ValueError(f"Unsupported task output signature: {outputs!r}")


def run_case(case_id: str, call) -> dict[str, Any]:
    """Run manual and generated G15 arms, pooling exact same-role requests in-case.

    ``call(call_id, stage, messages)`` returns a compact capture object. This
    offline entry point does not write files. The callback runs at most once
    per stage and byte-identical role-message pair; errors are pooled too.
    """
    import g15_design as design
    from derive_graph import resolve_inputs

    if case_id not in design.CASES:
        raise ValueError(f"Unknown G15 case: {case_id}")
    calls: list[dict[str, Any]] = []
    cache: dict[tuple[str, tuple[tuple[str, str], ...]], dict[str, Any]] = {}
    by_id: dict[str, dict[str, Any]] = {}
    started = time.monotonic()
    arms = {
        "manual": {"plan": json.loads(json.dumps(design.REFERENCE)), "planner_call": None,
                   "worker_calls": {}, "reconcile_call": None, "audit_call": None,
                   "delivered": None, "error": None},
        "generated": {"plan": None, "planner_call": None, "worker_calls": {},
                      "reconcile_call": None, "audit_call": None,
                      "delivered": None, "error": None},
    }
    case_packet = design.CASES[case_id]

    def dispatch(requests, pool):
        refs, fresh = {}, []
        for consumer, stage, messages in requests:
            key = (stage, tuple((m["role"], m["content"]) for m in messages))
            if key in cache:
                entry = cache[key]
                entry["consumers"].append(consumer)
            else:
                call_id = f"g15-{case_id}-{len(calls) + len(fresh) + 1:02d}-{stage}"
                entry = {"id": call_id, "stage": stage, "messages": messages,
                         "consumers": [consumer], "_key": key}
                cache[key] = entry
                fresh.append(entry)
            refs[consumer] = cache[key]["id"]
        futures = {pool.submit(_compact, e["id"], e["stage"], e["messages"], call, started): e for e in fresh}
        completed = {}
        for future in as_completed(futures):
            entry = futures[future]
            completed[entry["_key"]] = future.result()
        for entry in fresh:
            record = completed[entry["_key"]]
            record["consumers"] = entry["consumers"]
            cache[entry["_key"]] = record
            calls.append(record)
            by_id[record["id"]] = record
        return refs

    def execute_arm(name: str, pool, planner_id: str | None = None, arm_started: float | None = None):
        arm = arms[name]
        arm_started = arm_started or time.monotonic()
        try:
            if name == "generated":
                arm["planner_call"] = planner_id
                planner_capture = by_id.get(planner_id, {})
                if planner_capture.get("error"):
                    arm["error"] = planner_capture["error"]
                    return
                arm["plan"] = _object(planner_capture.get("answer"))
                derived = design.validate(arm["plan"])
            else:
                derived = design.validate(arm["plan"])
            if not isinstance(derived, Mapping) or "parallel_waves" not in derived:
                from derive_graph import derive
                derived = derive(arm["plan"])
            tasks = arm["plan"]["tasks"]
            results = {"packet": case_packet}
            for wave in derived["parallel_waves"]:
                requests, contexts = [], {}
                for task_id in wave:
                    spec = tasks[task_id]
                    inputs = resolve_inputs(spec["inputs"], results)
                    stage = _stage(spec)
                    messages = _messages(design.worker_messages(inputs) if stage == "worker"
                                         else design.coordinator_messages(inputs))
                    consumer = f"{name}:{task_id}"
                    contexts[task_id] = (stage, inputs, consumer)
                    requests.append((consumer, stage, messages))
                ids = dispatch(requests, pool)
                failed = False
                for task_id in wave:
                    stage, inputs, consumer = contexts[task_id]
                    call_id = ids[consumer]
                    record = by_id[call_id]
                    if stage == "worker":
                        arm["worker_calls"][task_id] = call_id
                    else:
                        arm["reconcile_call"] = call_id
                    if record.get("error"):
                        arm["error"] = record["error"]
                        failed = True
                        continue
                    try:
                        raw = _object(record.get("answer"))
                    except Exception as exc:
                        arm["error"] = f"{type(exc).__name__}: invalid {stage} answer"
                        failed = True
                        continue
                    results[task_id] = {"finding": raw} if stage == "worker" else {"outcome": raw}
                if failed:
                    return
            returned = resolve_inputs(arm["plan"]["returns"], results)
            outcome = returned.get("outcome")
            if not isinstance(outcome, Mapping):
                raise ValueError("plan did not return an outcome object")
            if outcome.get("route") == "DIRECT":
                arm["delivered"] = {"route": "DIRECT", "decision": outcome.get("decision"),
                                    "delta": outcome.get("delta"), "receipt": None}
            elif outcome.get("route") == "AUDIT":
                messages = _messages(design.audit_messages(outcome.get("brief", "")))
                consumer = f"{name}:audit"
                audit_id = dispatch([(consumer, "audit", messages)], pool)[consumer]
                arm["audit_call"] = audit_id
                audit_record = by_id[audit_id]
                if audit_record.get("error"):
                    arm["error"] = audit_record["error"]
                    return
                audit_result = _object(audit_record.get("answer"))
                arm["delivered"] = {"route": "AUDIT", **{
                    field: audit_result.get(field) for field in ("decision", "delta", "receipt")
                }}
            else:
                raise ValueError(f"Unknown coordinator route: {outcome.get('route')!r}")
        except (ValueError, TypeError) as exc:
            arm["error"] = f"{type(exc).__name__}: execution failed"
        finally:
            arm["wall_seconds"] = round(time.monotonic() - arm_started, 6)

    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="g15") as pool:
        planner_messages = _messages(design.planner_messages())
        planner_started = time.monotonic()
        planner_consumer = "generated:planner"
        planner_id = dispatch([(planner_consumer, "planner", planner_messages)], pool)[planner_consumer]
        arms["generated"]["planner_call"] = planner_id
        execute_arm("manual", pool, arm_started=time.monotonic())
        execute_arm("generated", pool, planner_id, planner_started)

    row = {"case": case_id, "attempt": 1, "calls": calls, "arms": arms,
           "wall_seconds": round(time.monotonic() - started, 6)}
    return row


def collect(case_id: str) -> dict[str, Any]:
    """Run one live first attempt, preserving each raw capture before proceeding."""
    import g15_design as design

    if case_id not in design.CASES:
        raise ValueError(f"Unknown G15 case: {case_id}")
    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    trace_dir = RUNS / f"{case_id}-{stamp}-{uuid.uuid4().hex[:8]}"
    trace_dir.mkdir(exist_ok=False)
    row = run_case(case_id, luna_capture(trace_dir))
    row["trace_id"] = trace_dir.name
    archive = trace_dir / "case.jsonl"
    with archive.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    return row


def main(argv=None):
    import g15_design as design
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--collect", choices=tuple(design.CASES),
                        help="dispatch one live first-attempt case through Luna")
    selection.add_argument("--series", type=Path, help="collect the four pairs in a new portable JSONL file")
    args = parser.parse_args(argv)
    if args.series:
        with args.series.open("x", encoding="utf-8", newline="\n") as archive:
            for case in design.CASES:
                row = collect(case)
                archive.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                archive.flush()
                print(case, len(row["calls"]), row["wall_seconds"], flush=True)
        return 0
    result = collect(args.collect)
    print(json.dumps({"case": result["case"], "trace_id": result["trace_id"],
                      "calls": len(result["calls"]), "wall_seconds": result["wall_seconds"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
