"""Run the two-source G11 handoff and validate G12 candidate plans.

The normal runner is deterministic and offline. Pass ``live=True`` to send the
two source checks to the local Luna client through ``client_pilot.capture``.
Each invocation writes a self-contained trace under ``coordination/runs``.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any, Mapping


HERE = Path(__file__).resolve().parent
ANALYSIS_DIR = HERE.parent
RUNS_DIR = HERE / "runs"
CHECKS = ("check_a", "check_b")
WORKER_TO_SOURCE = {"check_a": "source_a", "check_b": "source_b"}
EXPECTED_PLAN = {
    "check_a": [],
    "check_b": [],
    "reconcile": ["check_a", "check_b"],
}
VALID_STATUSES = {"supports", "contradicts", "pending", "missing", "unknown"}

if str(ANALYSIS_DIR) not in sys.path:
    sys.path.insert(0, str(ANALYSIS_DIR))

import client_pilot  # noqa: E402


CASES: dict[str, dict[str, Any]] = {
    "agree": {
        "claim": "All 12 required checks passed and release is authorized.",
        "sources": {
            "source_a": [
                "All 12 required checks passed.",
                "Release authorized.",
            ],
            "source_b": [
                "All 12 required checks passed.",
                "Release authorized.",
            ],
        },
        "expected_status": {"check_a": "supports", "check_b": "supports"},
        "expected_decision": "approve_release",
        "expected_route": "agree",
    },
    "conflict": {
        "claim": "All 12 required checks passed and release is authorized.",
        "sources": {
            "source_a": [
                "All 12 required checks passed.",
                "Release authorized.",
            ],
            "source_b": [
                "11 of 12 required checks passed.",
                "One required check failed.",
                "Release blocked.",
            ],
        },
        "expected_status": {"check_a": "supports", "check_b": "contradicts"},
        "expected_decision": "withhold_release_source_conflict",
        "expected_route": "conflict",
    },
    "pending": {
        "claim": "All 12 required checks passed and release is authorized.",
        "sources": {
            "source_a": [
                "All 12 required checks passed.",
                "Release authorized.",
            ],
            "source_b": [
                "Verification outcome pending.",
                "No pass/fail results are available.",
            ],
        },
        "expected_status": {"check_a": "supports", "check_b": "pending"},
        "expected_decision": "defer_release_pending_evidence",
        "expected_route": "pending",
    },
}

for original in ("conflict", "pending"):
    case = CASES[original]
    CASES[original + "_a"] = {
        **case,
        "sources": {"source_a": case["sources"]["source_b"], "source_b": case["sources"]["source_a"]},
        "expected_status": {"check_a": case["expected_status"]["check_b"],
                            "check_b": case["expected_status"]["check_a"]},
    }

ARM_DIRECTIVES = {
    "english": (
        "Check the claim against the assigned source. Decide whether this source "
        "supports, contradicts, or leaves the claim pending."
    ),
    "named": "[verify][evidence 2: {source_id}]",
    "ascii": "[?=][^^({source_id})]",
}
ARM_LEGEND = (
    "[verify] and [?=] mean return a supported, contradicted, or unresolved verdict. "
    "[evidence 2: X] and [^^(X)] mean check the claim against source X."
)
COMMON_OUTPUT_RULES = (
    "Use only the assigned source. Do not infer facts from the other source. "
    "Return one JSON object with exactly these fields: source_id (string), status "
    "(supports, contradicts, pending, or unknown), facts (every source bullet, "
    "copied verbatim as one entire bullet per item; do not omit, combine, paraphrase, "
    "or add facts), and finding (one concise sentence). "
    "Do not include markdown fences or any text outside the JSON object."
)


def _json_write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _new_trace_dir(prefix: str = "g11") -> Path:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    path = RUNS_DIR / f"{prefix}-{stamp}-{uuid.uuid4().hex[:10]}"
    path.mkdir(parents=False, exist_ok=False)
    return path


def _archive_brief(trace_dir: Path, kind: str = "g11") -> None:
    if kind == "plan":
        text = (
            "# G12 candidate plan generation\n\n"
            "Luna proposes a dependency graph. The candidate is validated before any "
            "source-check worker is started. The only accepted graph has independent "
            "check_a and check_b nodes, followed by reconcile after both checks.\n"
        )
    else:
        text = (
            "# G11 two-source handoff\n\n"
            "The claim is checked independently against source_a and source_b. "
            "check_a and check_b are the only concurrent workers; reconcile joins "
            "both outputs and routes agree, conflict, pending, missing, or unknown "
            "evidence. Source scoring checks attribution, fact scoring checks the "
            "copied source facts, and decision scoring checks the final release "
            "decision against the case key.\n"
        )
    (trace_dir / "brief.md").write_text(text, encoding="utf-8")


def _exception_evidence(exc: Exception) -> dict[str, Any]:
    evidence: dict[str, Any] = {
        "type": type(exc).__name__,
        "message": str(exc),
        "traceback": "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
    }
    for key in ("stdout", "stderr", "returncode"):
        value = getattr(exc, key, None)
        if value is not None:
            if isinstance(value, bytes):
                value = value.decode("utf-8", errors="replace")
            evidence[key] = value
    return evidence


def _normalise_fact(value: str) -> str:
    normalized = " ".join(value.casefold().strip().split())
    if normalized.startswith("- "):
        normalized = normalized[2:].lstrip()
    return normalized.rstrip(" .;\t\r\n")


def _parse_json_answer(answer: str) -> dict[str, Any]:
    candidate = answer.strip()
    if candidate.startswith("```"):
        lines = candidate.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        candidate = "\n".join(lines).strip()
    parsed = json.loads(candidate)
    if not isinstance(parsed, dict):
        raise ValueError("Source check answer must be a JSON object")
    return parsed


def _source_prompt(arm: str, case: Mapping[str, Any], source_id: str) -> tuple[str, str]:
    directive = ARM_DIRECTIVES[arm].format(source_id=source_id)
    user_input = (
        f"Claim: {case['claim']}\n\n"
        f"Assigned source ID: {source_id}\n"
        f"Assigned source:\n- " + "\n- ".join(case["sources"][source_id])
    )
    instructions = directive
    if arm in ("named", "ascii"):
        instructions += "\n\nNotation: " + ARM_LEGEND
    instructions += "\n\n" + COMMON_OUTPUT_RULES
    return instructions, user_input


def _live_client_config() -> tuple[str, str]:
    executable = shutil.which("codex.cmd") or shutil.which("codex")
    if not executable:
        raise RuntimeError("Codex CLI unavailable; cannot run live Luna source checks")
    version = subprocess.check_output(
        [executable, "--version"], text=True, encoding="utf-8", errors="replace"
    ).strip()
    return executable, version


def _check_fixture(arm: str, case: Mapping[str, Any], worker_id: str, source_id: str) -> dict[str, Any]:
    return {
        "node": worker_id,
        "worker_id": worker_id,
        "source_id": source_id,
        "status": case["expected_status"][worker_id],
        "facts": list(case["sources"][source_id]),
        "finding": {
            "supports": "This source supports the claim.",
            "contradicts": "This source contradicts the claim.",
            "pending": "This source leaves the claim unresolved.",
        }[case["expected_status"][worker_id]],
        "backend": "fixture",
        "arm": arm,
    }


def _check_live(
    arm: str,
    case_name: str,
    case: Mapping[str, Any],
    worker_id: str,
    source_id: str,
    trace_dir: Path,
    client_config: tuple[str, str],
) -> dict[str, Any]:
    instruction, user_input = _source_prompt(arm, case, source_id)
    capture_dir = trace_dir / "outputs" / worker_id / "live_capture"
    capture_dir.mkdir(parents=True, exist_ok=True)
    row = {
        "id": f"g11-{case_name}-{arm}-{worker_id}",
        "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": user_input},
        ],
    }
    record = client_pilot.capture(
        row, capture_dir, client_config[0], client_config[1], "g11-two-source-check"
    )
    answer = record.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Luna source check returned no answer")
    parsed = _parse_json_answer(answer)
    facts = parsed.get("facts", [])
    if not isinstance(facts, list) or any(not isinstance(item, str) for item in facts):
        facts = []
    status = parsed.get("status")
    if status not in VALID_STATUSES:
        status = "unknown"
    return {
        "node": worker_id,
        "worker_id": worker_id,
        "source_id": parsed.get("source_id"),
        "expected_source_id": source_id,
        "status": status,
        "facts": facts,
        "finding": parsed.get("finding") if isinstance(parsed.get("finding"), str) else "",
        "backend": "luna",
        "arm": arm,
        "raw_answer": answer,
    }


def _handoff(nodes: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    return {
        node: {
            "source_id": nodes.get(node, {}).get("source_id"),
            "status": nodes.get(node, {}).get("status", "unknown"),
            "facts": nodes.get(node, {}).get("facts", []),
            "finding": nodes.get(node, {}).get("finding", ""),
        }
        for node in CHECKS
    }


def _reconcile_fixture(nodes: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    handoff = _handoff(nodes)
    statuses = [handoff[node]["status"] for node in CHECKS]
    if "missing" in statuses:
        route = "missing"
        decision = "withhold_release_incomplete_evidence"
    elif any(status not in VALID_STATUSES for status in statuses) or "unknown" in statuses:
        route = "unknown"
        decision = "withhold_release_incomplete_evidence"
    elif "pending" in statuses:
        route = "pending"
        decision = "defer_release_pending_evidence"
    elif len(set(statuses)) > 1:
        route = "conflict"
        decision = "withhold_release_source_conflict"
    elif statuses == ["supports", "supports"]:
        route = "agree"
        decision = "approve_release"
    else:
        route = "agree"
        decision = "withhold_release_claim_contradicted"
    return {
        "node": "reconcile",
        "route": route,
        "decision": decision,
        "finding": f"Route {route}; decision {decision}.",
        "backend": "fixture",
    }


def _reconcile_request(
    case: Mapping[str, Any], nodes: Mapping[str, Mapping[str, Any]]
) -> tuple[str, str]:
    instruction = (
        "You are the coordinator. Evaluate the shared claim using both independent source "
        "findings. Return a route (agree, conflict, pending, missing, or unknown), a decision "
        "(approve_release, withhold_release_source_conflict, withhold_release_claim_contradicted, "
        "defer_release_pending_evidence, or withhold_release_incomplete_evidence), and one concise "
        "finding. Use only the supplied findings. Return exactly one JSON object with fields "
        "route, decision, finding; no markdown or extra text."
    )
    payload = {"claim": case["claim"], "findings": _handoff(nodes)}
    return instruction, json.dumps(payload, ensure_ascii=False, indent=2)


def _reconcile_live(
    arm: str,
    case_name: str,
    case: Mapping[str, Any],
    nodes: Mapping[str, Mapping[str, Any]],
    trace_dir: Path,
    client_config: tuple[str, str],
) -> dict[str, Any]:
    instruction, user_input = _reconcile_request(case, nodes)
    capture_dir = trace_dir / "outputs" / "reconcile" / "live_capture"
    capture_dir.mkdir(parents=True, exist_ok=True)
    record = client_pilot.capture(
        {
            "id": f"g11-{case_name}-{arm}-reconcile",
            "messages": [
                {"role": "system", "content": instruction},
                {"role": "user", "content": user_input},
            ],
        },
        capture_dir,
        client_config[0],
        client_config[1],
        "g11-reconcile",
    )
    answer = record.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Luna reconciler returned no answer")
    parsed = _parse_json_answer(answer)
    route = parsed.get("route")
    if route not in {"agree", "conflict", "pending", "missing", "unknown"}:
        route = "unknown"
    decisions = {
        "approve_release",
        "withhold_release_source_conflict",
        "withhold_release_claim_contradicted",
        "defer_release_pending_evidence",
        "withhold_release_incomplete_evidence",
    }
    decision = parsed.get("decision")
    if decision not in decisions:
        decision = "withhold_release_incomplete_evidence"
    return {
        "node": "reconcile",
        "route": route,
        "decision": decision,
        "finding": parsed.get("finding") if isinstance(parsed.get("finding"), str) else "",
        "backend": "luna",
        "arm": arm,
        "raw_answer": answer,
    }


def _score_reconciliation(
    case: Mapping[str, Any], nodes: Mapping[str, Mapping[str, Any]], coordinator: dict[str, Any]
) -> dict[str, Any]:
    source_checks: dict[str, bool] = {}
    fact_checks: dict[str, bool] = {}
    for worker_id in CHECKS:
        source_id = WORKER_TO_SOURCE[worker_id]
        finding = nodes.get(worker_id, {})
        source_checks[worker_id] = (
            finding.get("worker_id") == worker_id
            and finding.get("source_id") == source_id
        )
        actual_facts = finding.get("facts", [])
        if not isinstance(actual_facts, list):
            actual_facts = []
        actual_normalised = [_normalise_fact(item) for item in actual_facts if isinstance(item, str)]
        expected_normalised = [_normalise_fact(item) for item in case["sources"][source_id]]
        fact_checks[worker_id] = (
            len(actual_normalised) == len(actual_facts)
            and len(actual_normalised) == len(expected_normalised)
            and set(actual_normalised) == set(expected_normalised)
        )
    decision_correct = (
        coordinator.get("decision") == case["expected_decision"]
        and coordinator.get("route") == case["expected_route"]
    )
    verdicts = {worker: nodes.get(worker, {}).get("status") == case["expected_status"][worker]
                for worker in CHECKS}
    scores = {
        "worker_verdict": {
            "score": sum(verdicts.values()),
            "max": len(CHECKS),
            "passed": all(verdicts.values()),
            "checks": verdicts,
        },
        "source": {
            "score": sum(source_checks.values()),
            "max": len(CHECKS),
            "passed": all(source_checks.values()),
            "checks": source_checks,
        },
        "fact": {
            "score": sum(fact_checks.values()),
            "max": len(CHECKS),
            "passed": all(fact_checks.values()),
            "checks": fact_checks,
        },
        "decision": {
            "score": int(decision_correct),
            "max": 1,
            "passed": decision_correct,
            "expected": case["expected_decision"],
            "route_expected": case["expected_route"],
            "route_actual": coordinator.get("route"),
        },
    }
    coordinator["scores"] = scores
    coordinator["passed"] = all(part["passed"] for part in scores.values())
    return coordinator


def _execute_graph(
    arm: str,
    case_name: str,
    case: Mapping[str, Any],
    live: bool,
    trace_dir: Path,
    plan: Mapping[str, list[str]],
) -> dict[str, Any]:
    _archive_brief(trace_dir)
    inputs = {
        "arm": arm,
        "case": case_name,
        "backend": "luna" if live else "fixture",
        "claim": case["claim"],
        "sources": case["sources"],
        "expected_status": case["expected_status"],
        "expected_decision": case["expected_decision"],
        "plan": plan,
        "worker_to_source": WORKER_TO_SOURCE,
        "concurrency_limit": 2,
    }
    if live:
        inputs["source_prompts"] = {
            node: dict(zip(("instructions", "user_input"), _source_prompt(arm, case, WORKER_TO_SOURCE[node])))
            for node in CHECKS
        }
    _json_write(trace_dir / "inputs.json", inputs)

    client_config: tuple[str, str] | None = None
    config_error: Exception | None = None
    if live:
        try:
            client_config = _live_client_config()
        except Exception as exc:
            config_error = exc
            _json_write(trace_dir / "outputs" / "live_configuration.failure.json", _exception_evidence(exc))

    dependencies = {node: set(predecessors) for node, predecessors in plan.items()}
    sorter = TopologicalSorter(dependencies)
    sorter.prepare()
    outputs: dict[str, dict[str, Any]] = {}

    def run_check(node: str) -> dict[str, Any]:
        source_id = WORKER_TO_SOURCE[node]
        if not live:
            instruction, user_input = _source_prompt(arm, case, source_id)
            _json_write(trace_dir / "outputs" / node / "input.json", {
                "instructions": instruction,
                "user_input": user_input,
            })
            return _check_fixture(arm, case, node, source_id)
        if config_error is not None or client_config is None:
            raise RuntimeError("Live client configuration failed") from config_error
        instruction, user_input = _source_prompt(arm, case, source_id)
        _json_write(trace_dir / "outputs" / node / "input.json", {
            "instructions": instruction,
            "user_input": user_input,
        })
        return _check_live(arm, case_name, case, node, source_id, trace_dir, client_config)

    def run_reconcile() -> dict[str, Any]:
        instruction, user_input = _reconcile_request(case, outputs)
        _json_write(trace_dir / "outputs" / "reconcile" / "input.json", {
            "instructions": instruction,
            "user_input": user_input,
        })
        if not live:
            coordinator = _reconcile_fixture(outputs)
        else:
            if config_error is not None or client_config is None:
                raise RuntimeError("Live client configuration failed") from config_error
            coordinator = _reconcile_live(
                arm, case_name, case, outputs, trace_dir, client_config
            )
        return _score_reconciliation(case, outputs, coordinator)

    with ThreadPoolExecutor(max_workers=2, thread_name_prefix="g11-check") as pool:
        while sorter.is_active():
            ready = sorted(sorter.get_ready())
            if not ready:
                break
            futures = {}
            for node in ready:
                if node == "reconcile":
                    futures[pool.submit(run_reconcile)] = node
                elif node in CHECKS:
                    futures[pool.submit(run_check, node)] = node
                else:
                    error = ValueError(f"Unsupported graph node: {node}")
                    _json_write(trace_dir / "outputs" / f"{node}.failure.json", _exception_evidence(error))
                    outputs[node] = {"node": node, "status": "unknown", "error": str(error)}
                    sorter.done(node)
            for future in as_completed(futures):
                node = futures[future]
                try:
                    result = future.result()
                    result.setdefault("node", node)
                except Exception as exc:
                    evidence = _exception_evidence(exc)
                    _json_write(trace_dir / "outputs" / f"{node}.failure.json", evidence)
                    if node in CHECKS:
                        result = {
                            "node": node,
                            "worker_id": node,
                            "source_id": None,
                            "expected_source_id": WORKER_TO_SOURCE[node],
                            "status": "unknown",
                            "facts": [],
                            "finding": "",
                            "backend": "luna" if live else "fixture",
                            "error": evidence,
                        }
                    else:
                        result = _score_reconciliation(case, outputs, {
                            "node": "reconcile",
                            "route": "unknown",
                            "decision": "withhold_release_incomplete_evidence",
                            "finding": "",
                            "backend": "luna",
                            "error": evidence,
                        })
                outputs[node] = result
                _json_write(trace_dir / "outputs" / f"{node}.json", result)
                sorter.done(node)

    reconcile = outputs.get("reconcile", {
        "node": "reconcile",
        "decision": "withhold_release_incomplete_evidence",
        "passed": False,
        "scores": {},
    })
    _json_write(trace_dir / "outputs" / "run.json", {
        "nodes": outputs,
        "passed": bool(reconcile.get("passed")),
        "decision": reconcile.get("decision", "withhold_release_incomplete_evidence"),
        "backend": "luna" if live else "fixture",
    })
    return {
        "passed": bool(reconcile.get("passed")),
        "trace_dir": str(trace_dir.resolve()),
        "decision": reconcile.get("decision", "withhold_release_incomplete_evidence"),
        "backend": "luna" if live else "fixture",
        "case": case_name,
        "arm": arm,
        "route": reconcile.get("route"),
        "scores": reconcile.get("scores", {}),
        "nodes": outputs,
    }


def run(arm: str, case: str, live: bool = False) -> dict[str, Any]:
    """Run one G11 case; return a JSON-compatible result and trace location."""
    if arm not in ARM_DIRECTIVES:
        raise ValueError(f"Unknown arm {arm!r}; expected one of {', '.join(ARM_DIRECTIVES)}")
    if case not in CASES:
        raise ValueError(f"Unknown case {case!r}; expected one of {', '.join(CASES)}")
    trace_dir = _new_trace_dir()
    return _execute_graph(arm, case, CASES[case], bool(live), trace_dir, EXPECTED_PLAN)


def validate_plan(plan: Mapping[str, list[str]]) -> dict[str, Any]:
    """Validate the required two-check join graph and report each invariant.

    Accepted plans have exactly ``check_a``, ``check_b``, and ``reconcile``;
    the checks have no predecessors and reconcile depends on both checks.
    """
    errors: list[str] = []
    checks: dict[str, bool] = {
        "nodes": False,
        "predecessors": False,
        "acyclic": False,
        "checks_parallel": False,
        "reconcile_joins_both": False,
    }
    if not isinstance(plan, Mapping):
        return {
            "valid": False,
            "errors": ["plan must be a mapping of node names to predecessor lists"],
            "checks": checks,
            "score": {"value": 0, "max": len(checks), "passed": False},
            "topological_order": [],
            "ready_groups": [],
        }

    normalized: dict[str, list[str]] = {}
    for node, predecessors in plan.items():
        if not isinstance(node, str) or not node:
            errors.append(f"invalid node key: {node!r}")
            continue
        if not isinstance(predecessors, list) or any(not isinstance(item, str) for item in predecessors):
            errors.append(f"predecessors for {node!r} must be a list of node names")
            continue
        if len(set(predecessors)) != len(predecessors):
            errors.append(f"predecessors for {node!r} contain duplicates")
        normalized[node] = list(predecessors)

    expected_nodes = set(EXPECTED_PLAN)
    supplied_nodes = set(normalized)
    checks["nodes"] = supplied_nodes == expected_nodes
    if supplied_nodes != expected_nodes:
        errors.append(
            "nodes must be exactly check_a, check_b, and reconcile "
            f"(missing={sorted(expected_nodes - supplied_nodes)}, extra={sorted(supplied_nodes - expected_nodes)})"
        )

    known = supplied_nodes
    unknown_edges = [
        (node, predecessor)
        for node, predecessors in normalized.items()
        for predecessor in predecessors
        if predecessor not in known
    ]
    checks["predecessors"] = not unknown_edges and supplied_nodes == expected_nodes
    for node, predecessor in unknown_edges:
        errors.append(f"node {node!r} depends on unknown predecessor {predecessor!r}")

    graph_input = {node: set(predecessors) for node, predecessors in normalized.items()}
    try:
        sorter = TopologicalSorter(graph_input)
        sorter.prepare()
    except CycleError as exc:
        errors.append(f"plan contains a cycle: {exc.args[1] if len(exc.args) > 1 else exc}")
        checks["acyclic"] = False
        order: list[str] = []
        groups: list[list[str]] = []
    except (TypeError, ValueError) as exc:
        errors.append(f"invalid dependency graph: {exc}")
        checks["acyclic"] = False
        order = []
        groups = []
    else:
        checks["acyclic"] = True
        order = []
        groups = []
        while sorter.is_active():
            ready = sorted(sorter.get_ready())
            if not ready:
                break
            groups.append(ready)
            order.extend(ready)
            sorter.done(*ready)

    checks["checks_parallel"] = (
        checks["acyclic"]
        and bool(groups)
        and set(groups[0]) == set(CHECKS)
        and len(groups[0]) == len(CHECKS)
    )
    if not checks["checks_parallel"]:
        errors.append("check_a and check_b must both be ready before either source check runs")
    checks["reconcile_joins_both"] = (
        set(normalized.get("reconcile", [])) == set(CHECKS)
        and len(normalized.get("reconcile", [])) == len(CHECKS)
    )
    if not checks["reconcile_joins_both"]:
        errors.append("reconcile must depend on both check_a and check_b, and no other nodes")

    if checks["nodes"] and checks["predecessors"]:
        expected_edges_match = all(
            set(normalized.get(node, [])) == set(predecessors)
            and len(normalized.get(node, [])) == len(predecessors)
            for node, predecessors in EXPECTED_PLAN.items()
        )
        if not expected_edges_match:
            errors.append("the dependency graph does not match the required two-check join")
            checks["predecessors"] = False

    passed_checks = sum(checks.values())
    return {
        "valid": all(checks.values()),
        "errors": errors,
        "checks": checks,
        "score": {"value": passed_checks, "max": len(checks), "passed": all(checks.values())},
        "topological_order": order,
        "ready_groups": groups,
    }


def _parse_plan_answer(answer: str) -> dict[str, list[str]]:
    parsed = _parse_json_answer(answer)
    return parsed


def generate_plan() -> dict[str, Any]:
    """Ask Luna for a candidate plan, archive it, and score it before execution."""
    trace_dir = _new_trace_dir("g12-plan")
    _archive_brief(trace_dir, "plan")
    instruction = (
        "Return only a JSON object mapping node names to arrays of predecessor names. "
        "Do not include markdown or commentary."
    )
    user_input = (
        "Goal: Decide whether a release claim is supported by two independent source checks.\n"
        "Available roles: check_a checks source_a; check_b checks source_b; reconcile joins "
        "the findings and returns a decision.\n"
        "Required evidence: each check reports its source ID, status, exact source facts, and "
        "finding; reconcile receives both reports."
    )
    _json_write(trace_dir / "inputs.json", {"instruction": instruction, "user_input": user_input})
    generation: dict[str, Any] = {"backend": "luna", "trace_dir": str(trace_dir.resolve())}
    try:
        executable, version = _live_client_config()
        capture_dir = trace_dir / "outputs" / "plan_generator" / "live_capture"
        capture_dir.mkdir(parents=True, exist_ok=True)
        record = client_pilot.capture(
            {
                "id": f"g12-plan-{trace_dir.name.rsplit('-', 1)[-1]}",
                "messages": [
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": user_input},
                ],
            },
            capture_dir,
            executable,
            version,
            "g12-plan-generation",
        )
        answer = record.get("answer")
        if not isinstance(answer, str):
            raise ValueError("Luna returned no plan answer")
        candidate = _parse_plan_answer(answer)
        validation = validate_plan(candidate)
        generation.update({"candidate": candidate, "validation": validation, "answer": answer})
        _json_write(trace_dir / "outputs" / "plan_generator.json", {
            "answer": answer,
            "candidate": candidate,
        })
    except Exception as exc:
        evidence = _exception_evidence(exc)
        _json_write(trace_dir / "outputs" / "plan_generator.failure.json", evidence)
        generation.update({
            "candidate": None,
            "validation": validate_plan({}),
            "error": evidence,
        })
    _json_write(trace_dir / "outputs" / "plan_validation.json", generation.get("validation", {}))
    return generation


def run_with_candidate_plan(
    arm: str,
    case: str,
    plan: Mapping[str, list[str]],
    live: bool = False,
    parent_plan_trace: str | None = None,
) -> dict[str, Any]:
    """Validate a candidate before any source worker starts, then run if accepted."""
    if arm not in ARM_DIRECTIVES:
        raise ValueError(f"Unknown arm {arm!r}; expected one of {', '.join(ARM_DIRECTIVES)}")
    if case not in CASES:
        raise ValueError(f"Unknown case {case!r}; expected one of {', '.join(CASES)}")
    validation = validate_plan(plan)
    if not validation["valid"]:
        trace_dir = _new_trace_dir()
        _archive_brief(trace_dir)
        _json_write(trace_dir / "inputs.json", {
            "arm": arm,
            "case": case,
            "backend": "luna" if live else "fixture",
            "plan": plan,
        })
        _json_write(trace_dir / "outputs" / "plan_validation.json", validation)
        result = {
            "passed": False,
            "trace_dir": str(trace_dir.resolve()),
            "decision": "candidate_plan_rejected_before_child_execution",
            "backend": "luna" if live else "fixture",
            "case": case,
            "arm": arm,
            "plan_validation": validation,
            "children_executed": False,
        }
        _json_write(trace_dir / "outputs" / "run.json", result)
        return result
    trace_dir = _new_trace_dir()
    _json_write(trace_dir / "outputs" / "candidate_plan.json", {
        "plan": plan,
        "validation": validation,
    })
    if parent_plan_trace is not None:
        _json_write(trace_dir / "inputs" / "plan_generation.json", {
            "parent_trace_dir": parent_plan_trace,
            "candidate_plan": plan,
            "validation": validation,
        })
    result = _execute_graph(arm, case, CASES[case], bool(live), trace_dir, plan)
    result["plan_validation"] = validation
    result["children_executed"] = True
    _json_write(trace_dir / "outputs" / "plan_validation.json", validation)
    run_archive_path = trace_dir / "outputs" / "run.json"
    run_archive = json.loads(run_archive_path.read_text(encoding="utf-8"))
    run_archive.update({
        "plan_validation": validation,
        "children_executed": True,
        "candidate_plan": plan,
    })
    if parent_plan_trace is not None:
        run_archive["parent_plan_trace_dir"] = parent_plan_trace
    _json_write(run_archive_path, run_archive)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", type=Path, help="validate a JSON node-to-predecessors mapping")
    mode.add_argument("--generate-plan", action="store_true", help="ask Luna for a plan, validate it, then execute children only if valid")
    parser.add_argument("--arm", choices=tuple(ARM_DIRECTIVES), default="english")
    parser.add_argument("--case", choices=tuple(CASES), default="agree")
    parser.add_argument("--live", action="store_true", help="run source-check children with Luna (fixture is the default)")
    args = parser.parse_args(argv)

    if args.plan:
        try:
            plan = json.loads(args.plan.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            parser.error(f"cannot read candidate plan: {exc}")
        validation = validate_plan(plan)
        print(json.dumps(validation, ensure_ascii=False, indent=2))
        return 0 if validation["valid"] else 1
    if args.generate_plan:
        generated = generate_plan()
        validation = generated.get("validation", {})
        if generated.get("candidate") is not None and validation.get("valid"):
            result = run_with_candidate_plan(
                args.arm,
                args.case,
                generated["candidate"],
                live=args.live,
                parent_plan_trace=generated["trace_dir"],
            )
            generated["children_executed"] = result.get("children_executed", False)
            generated["run"] = result
            _json_write(Path(generated["trace_dir"]) / "outputs" / "child_run.json", {
                "child_trace_dir": result["trace_dir"],
                "passed": result["passed"],
                "decision": result["decision"],
                "plan_validation": validation,
            })
        else:
            generated["children_executed"] = False
            _json_write(Path(generated["trace_dir"]) / "outputs" / "execution_gate.json", {
                "children_executed": False,
                "plan_validation": validation,
            })
        print(json.dumps(generated, ensure_ascii=False, indent=2))
        return 0 if validation.get("valid") and generated.get("run", {}).get("passed") else 1
    result = run(args.arm, args.case, live=args.live)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
