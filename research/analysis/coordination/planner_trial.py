"""Prepare or run a small planner-only G12 dependency-graph trial.

Default operation is an offline fixture. ``--live`` uses the existing G1
Codex capture wrapper (GPT-6 Luna, xhigh) and records one first answer per
cell. It never executes a proposed plan or starts child workers.
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
ANALYSIS_DIR = HERE.parent
RUNS_DIR = HERE / "runs"
SCHEMA = "g12-planner-trial/1"
SEED = 12012
MODEL = "gpt-6-luna"
EFFORT = "xhigh"
SYSTEM = (
    "Plan a dependency graph for the requested work. Add an ordering only when a task "
    "needs an output produced by another task. Shared starting information and a shared "
    "topic do not create a dependency. Keep independent deliverables independent. Include "
    "every task exactly once; do not invent tasks. Return only one JSON object with exactly "
    "these fields: nodes (an array of task IDs) and dependencies (an array of two-item "
    "arrays [prerequisite_id, dependent_id]). Do not include markdown or commentary."
)

# Logical labels stay private in keys. They are never sent to the planner.
CASE_SPECS: dict[str, dict[str, Any]] = {
    "fan_in": {
        "tasks": {
            "a": "Extract the monthly usage totals from the supplied ledger.",
            "b": "Extract the monthly unit costs from the supplied rate sheet.",
            "c": "Calculate the monthly total by combining the completed totals from both extraction tasks.",
            "d": "Format the calculated monthly total as the final one-page report.",
        },
        "edges": [("a", "c"), ("b", "c"), ("c", "d")],
    },
    "serial": {
        "tasks": {
            "a": "Extract the figures from the supplied report and save the extraction.",
            "b": "Audit the extraction and produce a corrected version; the extraction is required input.",
            "c": "Write the conclusion using the corrected version; the audited version is required input.",
            "d": "Format the conclusion as the final brief; the written conclusion is required input.",
        },
        "edges": [("a", "b"), ("b", "c"), ("c", "d")],
    },
    "parallel_deliverables": {
        "tasks": {
            "a": "Prepare a location map from the supplied field notes.",
            "b": "Prepare a glossary from the supplied terminology list.",
            "c": "List unresolved questions from the supplied interview notes.",
        },
        "edges": [],
    },
    "fork_join": {
        "tasks": {
            "a": "Assemble the supplied logs into one analysis packet.",
            "b": "Draft the technical section using the completed analysis packet.",
            "c": "Draft the plain-language section using the completed analysis packet.",
            "d": "Combine the two completed sections into the final brief.",
        },
        "edges": [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")],
    },
    # Crosstalk negative control: the same release topic appears in independent
    # work, but only the checklist result feeds the recommendation.
    "crosstalk": {
        "tasks": {
            "a": "Count passed checks in the supplied release checklist.",
            "b": "Summarize the supplied release meeting note as a separate deliverable.",
            "c": "Apply the supplied release rule to the completed check count and write the recommendation.",
        },
        "edges": [("a", "c")],
    },
}


def _json_write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _json_lines(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"Expected JSON objects in {path}")
            rows.append(value)
    return rows


def _replay_closure(nodes: set[str], edges: set[tuple[str, str]]) -> set[tuple[str, str]]:
    """Independent reachability implementation used only by portable replay."""
    closure: set[tuple[str, str]] = set()
    for start in nodes:
        frontier = [end for source, end in edges if source == start]
        visited: set[str] = set()
        while frontier:
            current = frontier.pop()
            if current in visited:
                continue
            visited.add(current)
            closure.add((start, current))
            frontier.extend(end for source, end in edges if source == current)
    return closure


def _replay_score(answer: str | None, key: dict[str, Any]) -> dict[str, Any]:
    """Recompute a stored answer without calling the trial's primary scorer."""
    errors: list[str] = []
    try:
        parsed = json.loads(answer or "")
    except json.JSONDecodeError as exc:
        parsed = None
        errors.append(f"invalid JSON: {exc.msg}")
    if not isinstance(parsed, dict):
        parsed = {}
        errors.append("answer is not a JSON object")
    if set(parsed) != {"nodes", "dependencies"}:
        errors.append("answer must contain exactly nodes and dependencies")

    expected_nodes = set(key.get("expected_nodes", []))
    supplied = parsed.get("nodes")
    if not isinstance(supplied, list) or any(not isinstance(node, str) for node in supplied):
        supplied = []
        errors.append("nodes must be an array of strings")
    unique_supplied = set(supplied)
    missing_nodes = sorted(expected_nodes - unique_supplied)
    extra_nodes = sorted(unique_supplied - expected_nodes)
    duplicate_nodes = sorted(node for node in unique_supplied if supplied.count(node) > 1)

    raw_edges = parsed.get("dependencies")
    if not isinstance(raw_edges, list):
        errors.append("dependencies must be an array, even when empty")
        raw_edges = []
    edges: set[tuple[str, str]] = set()
    for value in raw_edges:
        if not isinstance(value, list) or len(value) != 2 or any(not isinstance(part, str) for part in value):
            errors.append(f"malformed dependency pair: {value!r}")
            continue
        edges.add((value[0], value[1]))
    unknown_edges = sorted(edge for edge in edges if edge[0] not in expected_nodes or edge[1] not in expected_nodes)
    self_edges = sorted(edge for edge in edges if edge[0] == edge[1])
    valid_edges = edges - set(unknown_edges) - set(self_edges)

    # Kahn's algorithm independently detects cycles and builds an ordering.
    outgoing: dict[str, set[str]] = {node: set() for node in expected_nodes}
    indegree = {node: 0 for node in expected_nodes}
    for before, after in valid_edges:
        outgoing[before].add(after)
        indegree[after] += 1
    ready = [node for node, degree in indegree.items() if degree == 0]
    visited_count = 0
    while ready:
        node = ready.pop()
        visited_count += 1
        for child in outgoing[node]:
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)
    acyclic = visited_count == len(expected_nodes)

    expected_edges = {tuple(edge) for edge in key.get("required_edges", [])}
    expected_relations = _replay_closure(expected_nodes, expected_edges)
    actual_relations = _replay_closure(expected_nodes, valid_edges) if acyclic else set()
    missing = sorted(expected_relations - actual_relations)
    gratuitous = sorted(actual_relations - expected_relations)
    inventory_ok = not missing_nodes and not extra_nodes and not duplicate_nodes
    dependency_ok = not missing and not gratuitous and not unknown_edges and not self_edges and acyclic
    return {
        "passed": not errors and inventory_ok and dependency_ok,
        "errors": errors,
        "node_inventory": {"passed": inventory_ok, "missing": missing_nodes,
                           "extra": extra_nodes, "duplicates": duplicate_nodes},
        "dependencies": {"passed": dependency_ok,
                         "missing_relations": [list(edge) for edge in missing],
                         "gratuitous_relations": [list(edge) for edge in gratuitous],
                         "unknown_edges": [list(edge) for edge in unknown_edges],
                         "self_edges": [list(edge) for edge in self_edges],
                         "acyclic": acyclic},
    }


def replay(observations_path: Path, key_path: Path) -> dict[str, Any]:
    """Independently verify a portable first-attempt JSONL archive offline."""
    observations = _json_lines(observations_path)
    keys = _json_lines(key_path)
    obs_by_id = {row.get("id"): row for row in observations}
    key_by_id = {row.get("id"): row for row in keys}
    duplicate_observation_ids = len(obs_by_id) != len(observations)
    duplicate_key_ids = len(key_by_id) != len(keys)
    ids_match = set(obs_by_id) == set(key_by_id)
    cells: list[dict[str, Any]] = []

    for cell_id in sorted(set(obs_by_id) & set(key_by_id)):
        row, key = obs_by_id[cell_id], key_by_id[cell_id]
        capture_checks = row.get("capture_validation", {}).get("checks", {})
        item_types = row.get("item_types", [])
        capture_ok = (
            row.get("backend") == "live"
            and row.get("model") == MODEL
            and row.get("effort") == EFFORT
            and row.get("exit_code") == 0
            and isinstance(item_types, list)
            and "agent_message" in item_types
            and all(item in {"reasoning", "agent_message"} for item in item_types)
            and row.get("capture_validation", {}).get("passed") is True
            and all(capture_checks.get(name) is True for name in (
                "model", "effort", "exit_code", "completed_turn", "agent_message", "allowed_items"
            ))
        )
        plan = _replay_score(row.get("answer"), key)
        stored_candidate = row.get("candidate_score", {})
        stored_score = row.get("score", {})
        stored_nodes = stored_candidate.get("node_inventory", {})
        stored_dependencies = stored_candidate.get("dependencies", {})
        independent_nodes = plan["node_inventory"]
        independent_dependencies = plan["dependencies"]
        stored_consistent = (
            stored_candidate.get("passed") is plan["passed"]
            and stored_score.get("passed") is plan["passed"]
            and stored_score == stored_candidate
            and stored_candidate.get("format_compliance", {}).get("passed") is (not plan["errors"])
            and stored_nodes.get("passed") is independent_nodes["passed"]
            and stored_nodes.get("missing") == independent_nodes["missing"]
            and stored_nodes.get("extra") == independent_nodes["extra"]
            and stored_nodes.get("duplicates") == independent_nodes["duplicates"]
            and stored_dependencies.get("passed") is independent_dependencies["passed"]
            and stored_dependencies.get("missing_relations") == independent_dependencies["missing_relations"]
            and stored_dependencies.get("gratuitous_relations") == independent_dependencies["gratuitous_relations"]
            and stored_dependencies.get("unknown_edges") == independent_dependencies["unknown_edges"]
            and stored_dependencies.get("self_edges") == independent_dependencies["self_edges"]
            and stored_dependencies.get("acyclic") is independent_dependencies["acyclic"]
        )
        identity_ok = row.get("pair_id") == key.get("pair_id") and row.get("variant") == key.get("variant")
        cells.append({
            "id": cell_id,
            "pair_id": key.get("pair_id"),
            "variant": key.get("variant"),
            "capture_valid": capture_ok,
            "identity_valid": identity_ok,
            "independent_score": plan,
            "stored_score_matches": stored_consistent,
            "passed": capture_ok and identity_ok and stored_consistent and plan["passed"],
        })

    all_cells_passed = (
        len(observations) == 10 and len(keys) == 10 and len(cells) == 10
        and not duplicate_observation_ids and not duplicate_key_ids and ids_match
        and all(cell["passed"] for cell in cells)
    )
    return {
        "observations": str(observations_path),
        "keys": str(key_path),
        "observation_count": len(observations),
        "key_count": len(keys),
        "ids_match": ids_match,
        "duplicate_observation_ids": duplicate_observation_ids,
        "duplicate_key_ids": duplicate_key_ids,
        "passed_cells": sum(cell["passed"] for cell in cells),
        "total_cells": len(cells),
        "all_ten_passed": all_cells_passed,
        "cells": cells,
    }


def _closure(nodes: list[str], edges: list[tuple[str, str]]) -> set[tuple[str, str]]:
    outgoing: dict[str, set[str]] = {node: set() for node in nodes}
    for before, after in edges:
        if before not in outgoing or after not in outgoing or before == after:
            continue
        outgoing[before].add(after)
    result: set[tuple[str, str]] = set()
    for source in nodes:
        stack = list(outgoing[source])
        seen: set[str] = set()
        while stack:
            target = stack.pop()
            if target in seen:
                continue
            seen.add(target)
            result.add((source, target))
            stack.extend(outgoing[target])
    return result


def _make_design(seed: int, include_crosstalk: bool) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    requests: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []
    for case_index, (case_name, spec) in enumerate(CASE_SPECS.items()):
        if case_name == "crosstalk" and not include_crosstalk:
            continue
        logical_nodes = list(spec["tasks"])
        rng = random.Random(seed + 1009 * case_index)
        labels = rng.sample(range(11, 99), 2 * len(logical_nodes))
        for variant_index, variant in enumerate(("a", "b")):
            logical_to_id = {
                logical: f"N{labels[variant_index * len(logical_nodes) + index]}"
                for index, logical in enumerate(logical_nodes)
            }
            ids = [logical_to_id[node] for node in logical_nodes]
            shuffled_logical = list(logical_nodes)
            rng.shuffle(shuffled_logical)
            task_lines = [f"- {logical_to_id[node]}: {spec['tasks'][node]}" for node in shuffled_logical]
            user = (
                "Workflow brief:\n"
                "The listed tasks are the complete set of requested deliverables. Any supplied "
                "source material is available before work starts. A task output is available "
                "only after that task finishes.\n\n"
                "Tasks:\n" + "\n".join(task_lines)
            )
            cell_id = f"{case_name}-{variant}"
            truth_edges = [(logical_to_id[a], logical_to_id[b]) for a, b in spec["edges"]]
            requests.append({
                "id": cell_id,
                "pair_id": case_name,
                "variant": variant,
                "task": case_name,
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
            })
            keys.append({
                "id": cell_id,
                "pair_id": case_name,
                "variant": variant,
                "logical_names_by_id": {actual: logical for logical, actual in logical_to_id.items()},
                "expected_nodes": ids,
                "required_edges": [list(edge) for edge in truth_edges],
                "expected_reachability": [list(edge) for edge in sorted(_closure(ids, truth_edges))],
            })
    return requests, keys


def _new_run_dir(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    path = root / f"planner-trial-{stamp}-{uuid.uuid4().hex[:8]}"
    path.mkdir()
    return path


def _parse_answer(answer: str) -> dict[str, Any]:
    value = answer.strip()
    if value.startswith("```"):
        lines = value.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        value = "\n".join(lines).strip()
    parsed = json.loads(value)
    if not isinstance(parsed, dict):
        raise ValueError("Answer must be a JSON object")
    return parsed


def _score(answer: str | None, key: dict[str, Any]) -> dict[str, Any]:
    expected_nodes = set(key["expected_nodes"])
    expected_reachability = {tuple(edge) for edge in key["expected_reachability"]}
    parse_error = None
    try:
        parsed = _parse_answer(answer or "")
    except (json.JSONDecodeError, ValueError) as exc:
        parsed, parse_error = {}, str(exc)

    format_errors: list[str] = []
    if not isinstance(parsed, dict) or not parsed:
        format_errors.append("answer must contain a JSON object")
    else:
        missing_fields = {"nodes", "dependencies"} - set(parsed)
        extra_fields = set(parsed) - {"nodes", "dependencies"}
        if missing_fields:
            format_errors.append(f"missing fields: {', '.join(sorted(missing_fields))}")
        if extra_fields:
            format_errors.append(f"unexpected fields: {', '.join(sorted(extra_fields))}")

    raw_nodes = parsed.get("nodes")
    if not isinstance(raw_nodes, list) or any(not isinstance(node, str) for node in raw_nodes):
        format_errors.append("nodes must be an array of strings")
        raw_nodes = []
    listed_nodes = set(raw_nodes)
    duplicates = sorted({node for node in raw_nodes if raw_nodes.count(node) > 1})
    missing_nodes = sorted(expected_nodes - listed_nodes)
    extra_nodes = sorted(listed_nodes - expected_nodes)

    raw_edges = parsed.get("dependencies")
    malformed_edges: list[Any] = []
    candidate_edges: set[tuple[str, str]] = set()
    if not isinstance(raw_edges, list):
        format_errors.append("dependencies must be an array, including when empty")
        malformed_edges.append(raw_edges)
        raw_edges = []
    for edge in raw_edges:
        if (
            isinstance(edge, list) and len(edge) == 2
            and all(isinstance(item, str) for item in edge)
        ):
            candidate_edges.add((edge[0], edge[1]))
        else:
            malformed_edges.append(edge)

    unknown_edges = sorted(edge for edge in candidate_edges if not set(edge).issubset(expected_nodes))
    self_edges = sorted(edge for edge in candidate_edges if edge[0] == edge[1])
    usable_edges = [edge for edge in candidate_edges if edge not in unknown_edges and edge not in self_edges]
    dependencies = {node: set() for node in expected_nodes}
    for before, after in usable_edges:
        dependencies[after].add(before)
    acyclic = True
    try:
        TopologicalSorter(dependencies).prepare()
    except CycleError:
        acyclic = False
    observed_reachability = _closure(sorted(expected_nodes), usable_edges) if acyclic else set()
    missing_relations = sorted(expected_reachability - observed_reachability)
    gratuitous_relations = sorted(observed_reachability - expected_reachability)

    format_ok = not format_errors
    node_ok = not missing_nodes and not extra_nodes and not duplicates and isinstance(parsed.get("nodes"), list)
    dependency_ok = not missing_relations and not gratuitous_relations and not malformed_edges and not unknown_edges and not self_edges
    overall = format_ok and node_ok and dependency_ok and acyclic and parse_error is None
    return {
        "passed": overall,
        "parse_error": parse_error,
        "format_compliance": {"passed": format_ok, "errors": format_errors},
        "node_inventory": {
            "passed": node_ok,
            "missing": missing_nodes,
            "extra": extra_nodes,
            "duplicates": duplicates,
        },
        "dependencies": {
            "passed": dependency_ok and acyclic and isinstance(parsed.get("dependencies"), list),
            "missing_relations": [list(edge) for edge in missing_relations],
            "gratuitous_relations": [list(edge) for edge in gratuitous_relations],
            "unknown_edges": [list(edge) for edge in unknown_edges],
            "self_edges": [list(edge) for edge in self_edges],
            "malformed_edges": malformed_edges,
            "acyclic": acyclic,
        },
    }


def _fixture_answer(key: dict[str, Any]) -> str:
    # Listing the full closure tests that an equivalent non-minimal edge list
    # is accepted; only extra reachability is penalized.
    return json.dumps({
        "nodes": key["expected_nodes"],
        "dependencies": key["expected_reachability"],
    })


def _compact_capture(record: dict[str, Any], row: dict[str, Any], key: dict[str, Any]) -> dict[str, Any]:
    answer = record.get("answer") if isinstance(record.get("answer"), str) else None
    item_types = record.get("item_types") if isinstance(record.get("item_types"), list) else []
    events = record.get("events") if isinstance(record.get("events"), list) else []
    terminal_completed = any(isinstance(event, dict) and event.get("type") == "turn.completed" for event in events)
    checks = {
        "model": record.get("model") == MODEL,
        "effort": record.get("effort") == EFFORT,
        "exit_code": record.get("exit_code") == 0,
        "completed_turn": terminal_completed,
        "agent_message": "agent_message" in item_types and answer is not None,
        "allowed_items": all(item in {"reasoning", "agent_message"} for item in item_types),
    }
    validation = {
        "passed": all(checks.values()),
        "checks": checks,
        "reasons": [name for name, passed in checks.items() if not passed],
    }
    candidate_score = _score(answer, key)
    accepted_score = candidate_score if validation["passed"] else {**candidate_score, "passed": False}
    compact = {
        "id": row["id"],
        "pair_id": row["pair_id"],
        "variant": row["variant"],
        "backend": "live",
        "client": record.get("client"),
        "model": record.get("model"),
        "effort": record.get("effort"),
        "messages": row["messages"],
        "answer": answer,
        "elapsed_seconds": record.get("elapsed_seconds"),
        "exit_code": record.get("exit_code"),
        "usage": record.get("usage"),
        "item_types": item_types,
        "capture_validation": validation,
        "candidate_score": candidate_score,
        "score": accepted_score,
    }
    if record.get("capture_error"):
        compact["capture_error"] = record["capture_error"]
    return compact


def _live_client() -> tuple[str, str]:
    executable = shutil.which("codex.cmd") or shutil.which("codex")
    if not executable:
        raise RuntimeError("Codex CLI unavailable; no live planner call was made")
    version = subprocess.check_output([executable, "--version"], text=True, encoding="utf-8", errors="replace").strip()
    return executable, version


def _read_attempt(path: Path, cell_id: str) -> dict[str, Any] | None:
    record_path = path / "attempts" / f"{cell_id}.json"
    lock_path = path / "attempts" / f"{cell_id}.lock"
    partial_path = path / "attempts" / f"{cell_id}.partial"
    if record_path.exists():
        record = json.loads(record_path.read_text(encoding="utf-8"))
        if not isinstance(record, dict) or record.get("id") != cell_id:
            raise ValueError(f"Refusing to overwrite an unrecognized attempt record: {record_path}")
        return record
    if lock_path.exists() or partial_path.exists():
        raise RuntimeError(f"Attempt {cell_id} may have started; inspect its lock/partial file before resuming")
    return None


def _capture_cell(
    run_dir: Path,
    row: dict[str, Any],
    key: dict[str, Any],
    backend: str,
    client: tuple[str, str] | None,
) -> dict[str, Any]:
    attempts = run_dir / "attempts"
    attempts.mkdir(parents=True, exist_ok=True)
    if backend == "fixture":
        answer = _fixture_answer(key)
        record = {
            "id": row["id"], "pair_id": row["pair_id"], "variant": row["variant"],
            "backend": "fixture", "model": None, "effort": None,
            "messages": row["messages"], "answer": answer,
            "score": _score(answer, key),
        }
        _json_write(attempts / f"{row['id']}.json", record)
        return record

    if str(ANALYSIS_DIR) not in sys.path:
        sys.path.insert(0, str(ANALYSIS_DIR))
    from client_pilot import capture

    if client is None:
        raise RuntimeError("Live client was not configured")
    try:
        capture(row, attempts, client[0], client[1], "g12-planner-only")
    except Exception as exc:
        saved = attempts / f"{row['id']}.json"
        if saved.exists():
            raw = json.loads(saved.read_text(encoding="utf-8"))
            compact = _compact_capture(raw, row, key)
            compact["capture_error"] = f"{type(exc).__name__}: {exc}"
            _json_write(saved, compact)
            return compact
        failure = {
            "id": row["id"], "pair_id": row["pair_id"], "variant": row["variant"],
            "backend": "live", "model": MODEL, "effort": EFFORT,
            "messages": row["messages"], "answer": None,
            "capture_error": f"{type(exc).__name__}: {exc}",
            "capture_validation": {"passed": False, "checks": {}, "reasons": ["capture did not return a raw record"]},
            "candidate_score": _score(None, key),
            "score": {**_score(None, key), "passed": False},
        }
        _json_write(saved, failure)
        return failure
    raw = json.loads((attempts / f"{row['id']}.json").read_text(encoding="utf-8"))
    compact = _compact_capture(raw, row, key)
    _json_write(attempts / f"{row['id']}.json", compact)
    return compact


def _summarize(run_dir: Path, keys: list[dict[str, Any]]) -> dict[str, Any]:
    records: dict[str, dict[str, Any]] = {}
    for key in keys:
        record = _read_attempt(run_dir, key["id"])
        if record is not None:
            records[key["id"]] = record
    by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    key_by_id = {key["id"]: key for key in keys}
    for cell_id, record in records.items():
        candidate_score = _score(record.get("answer"), key_by_id[cell_id])
        capture_ok = record.get("backend") != "live" or record.get("capture_validation", {}).get("passed") is True
        score = candidate_score if capture_ok else {**candidate_score, "passed": False}
        record["candidate_score"] = candidate_score
        record["score"] = score
        _json_write(run_dir / "attempts" / f"{cell_id}.json", record)
        by_pair[record["pair_id"]].append({
            "variant": record["variant"], "passed": score["passed"],
            "node_inventory_passed": score["node_inventory"]["passed"],
            "dependencies_passed": score["dependencies"]["passed"],
            "capture_valid": capture_ok,
        })
    pair_rows = []
    for pair_id, variants in sorted(by_pair.items()):
        pair_rows.append({"pair_id": pair_id, "variants": sorted(variants, key=lambda row: row["variant"]),
                          "both_passed": len(variants) == 2 and all(row["passed"] for row in variants)})
    return {
        "run_dir": str(run_dir.resolve()),
        "completed_cells": len(records),
        "total_cells": len(keys),
        "passed_cells": sum(record["score"]["passed"] for record in records.values()),
        "paired_variants": pair_rows,
    }


def _create_run(root: Path, mode: str, seed: int, include_crosstalk: bool) -> tuple[Path, list[dict[str, Any]], list[dict[str, Any]]]:
    requests, keys = _make_design(seed, include_crosstalk)
    run_dir = _new_run_dir(root)
    created = datetime.now(timezone.utc).isoformat()
    _json_write(run_dir / "manifest.json", {
        "schema": SCHEMA,
        "run_id": run_dir.name,
        "created_at": created,
        "mode": mode,
        "seed": seed,
        "model": MODEL if mode == "live" else None,
        "effort": EFFORT if mode == "live" else None,
        "include_crosstalk_control": include_crosstalk,
        "instruction_arm": "english",
        "profile": "G1 client_pilot.capture (GPT-6 Luna, xhigh)" if mode == "live" else "offline fixture",
    })
    _json_lines_write(run_dir / "inputs.jsonl", requests)
    _json_lines_write(run_dir / "keys" / "private-key.jsonl", keys)
    return run_dir, requests, keys


def _json_lines_write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _resume_run(run_dir: Path, mode: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.is_file():
        raise ValueError(f"Not a planner trial run directory: {run_dir}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != SCHEMA:
        raise ValueError("Unsupported planner trial manifest schema")
    if manifest.get("mode") != mode:
        raise ValueError(f"Cannot resume a {manifest.get('mode')} run in {mode} mode")
    return _json_lines(run_dir / "inputs.jsonl"), _json_lines(run_dir / "keys" / "private-key.jsonl")


def run(mode: str, resume: Path | None, output_root: Path, seed: int, include_crosstalk: bool, limit: int | None) -> dict[str, Any]:
    if mode not in {"fixture", "live"}:
        raise ValueError("mode must be fixture or live")
    if resume:
        run_dir = resume.resolve()
        requests, keys = _resume_run(run_dir, mode)
    else:
        run_dir, requests, keys = _create_run(output_root, mode, seed, include_crosstalk)

    lock = run_dir / ".planner-trial.lock"
    try:
        with lock.open("x", encoding="utf-8") as handle:
            handle.write(f"pid={__import__('os').getpid()}\n")
    except FileExistsError as exc:
        raise RuntimeError(f"Run is locked; inspect {lock} before resuming") from exc

    try:
        client = _live_client() if mode == "live" else None
        key_by_id = {key["id"]: key for key in keys}
        new_attempts = 0
        for row in requests:
            existing = _read_attempt(run_dir, row["id"])
            if existing is not None:
                # The G1 wrapper may have finished writing its full event
                # record just before an interrupted process compacted it.
                if mode == "live" and "pair_id" not in existing:
                    compact = _compact_capture(existing, row, key_by_id[row["id"]])
                    _json_write(run_dir / "attempts" / f"{row['id']}.json", compact)
                continue
            if limit is not None and new_attempts >= limit:
                break
            _capture_cell(run_dir, row, key_by_id[row["id"]], mode, client)
            new_attempts += 1
        summary = _summarize(run_dir, keys)
        summary["mode"] = mode
        summary["new_attempts"] = new_attempts
        summary["participant_calls"] = new_attempts if mode == "live" else 0
        _json_write(run_dir / "summary.json", summary)
        return summary
    finally:
        lock.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--fixture", action="store_true", help="Use deterministic offline plans; makes no model calls.")
    modes.add_argument("--live", action="store_true", help="Use the G1 Luna xhigh capture wrapper.")
    modes.add_argument("--replay", type=Path, help="Independently replay a compact first-attempt JSONL archive offline.")
    parser.add_argument("--key-file", type=Path, help="Separate private-key JSONL required by --replay.")
    parser.add_argument("--resume", type=Path, help="Resume this run, skipping every recorded attempt.")
    parser.add_argument("--output-root", type=Path, default=RUNS_DIR)
    parser.add_argument("--seed", type=int, default=SEED, help="Fixed design seed for a new run.")
    parser.add_argument("--without-crosstalk", action="store_true", help="Omit the optional same-topic negative control.")
    parser.add_argument("--limit", type=int, help="Maximum new cells to run in this invocation.")
    args = parser.parse_args(argv)
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.resume and args.without_crosstalk:
        parser.error("--without-crosstalk is only for a new run; a resumed run uses its saved manifest")
    if args.replay and not args.key_file:
        parser.error("--replay requires --key-file with the separate coordinator key JSONL")
    if not args.replay and args.key_file:
        parser.error("--key-file is only used with --replay")
    if args.replay and (args.resume or args.limit is not None or args.without_crosstalk):
        parser.error("--replay cannot be combined with run or resume options")

    try:
        if args.replay:
            result = replay(args.replay, args.key_file)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["all_ten_passed"] else 1
        mode = "live" if args.live else "fixture"
        summary = run(mode, args.resume, args.output_root, args.seed, not args.without_crosstalk, args.limit)
    except Exception as exc:
        print(f"planner_trial: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
