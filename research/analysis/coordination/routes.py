"""Route the two validated G11 source findings through LangGraph.

Each source document has ``worker_id``, ``source_id``, ``status``, ``facts`` and
``finding`` fields. Status is relative to the shared claim: ``supports``,
``contradicts``, ``pending``, ``missing`` or ``unknown``. No participant is
started here.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any, TypedDict


WORKER_TO_SOURCE = {"check_a": "source_a", "check_b": "source_b"}
ROUTES = ("agree", "conflict", "pending", "missing-worker", "missing", "unknown")
STATUSES = {"supports", "contradicts", "pending", "missing", "unknown"}


class RouteState(TypedDict, total=False):
    findings_by_source: dict[str, Any]
    route: str
    reason: str
    blockers: list[dict[str, Any]]
    findings: list[dict[str, Any]]
    worker_statuses: dict[str, str]
    agreed_status: str
    trace: list[str]


def _classify(findings_by_source: Mapping[str, Any]) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    blockers: list[dict[str, Any]] = []
    statuses: dict[str, str] = {}

    if not isinstance(findings_by_source, Mapping):
        raise TypeError("findings_by_source must be a mapping keyed by source ID")

    for worker_id, source_id in WORKER_TO_SOURCE.items():
        document = findings_by_source.get(source_id)
        if document is None:
            blockers.append({"type": "missing-worker", "worker_id": worker_id, "source_id": source_id})
            continue
        if not isinstance(document, Mapping):
            blockers.append({"type": "unknown", "worker_id": worker_id, "source_id": source_id,
                             "detail": "Worker output is not a document object."})
            continue

        record = dict(document)
        findings.append(record)
        if record.get("worker_id") != worker_id or record.get("source_id") != source_id:
            blockers.append({"type": "unknown", "worker_id": worker_id, "source_id": source_id,
                             "detail": "Worker or source ID does not match the G11 assignment."})
            continue

        raw_status = record.get("status")
        status = raw_status.strip().lower() if isinstance(raw_status, str) else ""
        record["status"] = status
        statuses[worker_id] = status
        if status not in STATUSES:
            blockers.append({"type": "unknown", "worker_id": worker_id, "source_id": source_id,
                             "detail": f"Unrecognized status: {raw_status!r}."})
        elif status in {"missing", "unknown", "pending"}:
            blockers.append({"type": status, "worker_id": worker_id, "source_id": source_id})

    extra_sources = sorted(set(findings_by_source) - set(WORKER_TO_SOURCE.values()))
    for source_id in extra_sources:
        blockers.append({"type": "unknown", "source_id": source_id, "detail": "Unexpected source ID."})

    blocker_types = {blocker["type"] for blocker in blockers}
    if "missing-worker" in blocker_types:
        route, reason = "missing-worker", "An expected G11 worker output is absent."
    elif "missing" in blocker_types:
        route, reason = "missing", "A worker explicitly reported missing source evidence."
    elif "unknown" in blocker_types:
        route, reason = "unknown", "A source or worker result is unknown or malformed."
    elif "pending" in blocker_types:
        route, reason = "pending", "At least one source check is still pending."
    elif len(statuses) != len(WORKER_TO_SOURCE):
        route, reason = "unknown", "Both expected worker statuses could not be established."
        blockers.append({"type": "unknown", "detail": reason})
    elif len(set(statuses.values())) > 1:
        route, reason = "conflict", "The source workers disagree about the shared claim."
        blockers.append({"type": "conflict", "worker_statuses": statuses})
    else:
        route, reason = "agree", "The source workers agree about the shared claim."

    result: dict[str, Any] = {
        "route": route,
        "reason": reason,
        "blockers": blockers,
        "findings": findings,
        "worker_statuses": statuses,
    }
    if route == "agree" and statuses:
        result["agreed_status"] = next(iter(statuses.values()))
    return result


@lru_cache(maxsize=1)
def build_graph() -> Any:
    """Compile a LangGraph whose conditional edges select the route node."""
    try:
        from langgraph.graph import END, START, StateGraph
    except ImportError as exc:
        raise RuntimeError(
            "LangGraph is required; install the pinned coordination requirements first."
        ) from exc

    graph = StateGraph(RouteState)
    graph.add_node("classify", lambda state: {**_classify(state["findings_by_source"]), "trace": ["classify"]})
    for route in ROUTES:
        graph.add_node(route, lambda state, selected=route: {"trace": [*state["trace"], selected]})
        graph.add_edge(route, END)
    graph.add_edge(START, "classify")
    graph.add_conditional_edges("classify", lambda state: state["route"], {route: route for route in ROUTES})
    return graph.compile()


def route_findings(
    findings_by_source: Mapping[str, Any],
    expected_workers: Sequence[str] = tuple(WORKER_TO_SOURCE),
    expected_sources: Sequence[str] = tuple(WORKER_TO_SOURCE.values()),
    worker_to_source: Mapping[str, str] = WORKER_TO_SOURCE,
) -> dict[str, Any]:
    """Route the fixed G11 check_a/check_b findings using LangGraph edges.

    The optional assignment arguments keep the runner call explicit, but G11's
    two worker/source assignments are fixed and other assignments are refused.
    A consensus that contradicts the shared claim has route ``agree`` with
    ``agreed_status == "contradicts"``; only ``supports`` approves the claim.
    """
    if (
        tuple(expected_workers) != tuple(WORKER_TO_SOURCE)
        or tuple(expected_sources) != tuple(WORKER_TO_SOURCE.values())
        or dict(worker_to_source) != WORKER_TO_SOURCE
    ):
        raise ValueError("G11 routing requires check_a→source_a and check_b→source_b")
    if not isinstance(findings_by_source, Mapping):
        raise TypeError("findings_by_source must be a mapping keyed by source ID")

    state = build_graph().invoke({"findings_by_source": dict(findings_by_source)})
    return {key: state[key] for key in (
        "route", "reason", "blockers", "findings", "worker_statuses", "trace"
    )} | {"agreed_status": state.get("agreed_status")}


def _doc(worker_id: str, source_id: str, status: str) -> dict[str, Any]:
    return {
        "worker_id": worker_id,
        "source_id": source_id,
        "status": status,
        "facts": [f"Fixture observation from {source_id}."],
        "finding": f"Fixture result for {source_id}.",
    }


FIXTURES = {
    "agree": {"source_a": _doc("check_a", "source_a", "supports"),
              "source_b": _doc("check_b", "source_b", "supports")},
    "conflict": {"source_a": _doc("check_a", "source_a", "supports"),
                 "source_b": _doc("check_b", "source_b", "contradicts")},
    "pending": {"source_a": _doc("check_a", "source_a", "supports"),
                "source_b": _doc("check_b", "source_b", "pending")},
    "missing-worker": {"source_a": _doc("check_a", "source_a", "supports")},
    "missing": {"source_a": _doc("check_a", "source_a", "supports"),
                "source_b": _doc("check_b", "source_b", "missing")},
    "unknown": {"source_a": _doc("check_a", "source_a", "supports"),
                "source_b": _doc("check_b", "source_b", "unknown")},
}


def _g11_findings(payload: Any) -> Mapping[str, Any]:
    """Read source documents from either a coordinator input or G11 run.json."""
    if not isinstance(payload, Mapping):
        raise ValueError("input JSON must be an object")
    if "findings_by_source" in payload:
        findings = payload["findings_by_source"]
        if isinstance(findings, Mapping):
            return findings
        raise ValueError("findings_by_source must be an object")
    if "nodes" in payload and isinstance(payload["nodes"], Mapping):
        nodes = payload["nodes"]
        return {
            source_id: nodes[worker_id]
            for worker_id, source_id in WORKER_TO_SOURCE.items()
            if isinstance(nodes.get(worker_id), Mapping)
        }
    # Also accept a bare per-source coordinator object or the worker-keyed
    # object used in the runner's in-memory node map.
    if set(WORKER_TO_SOURCE).intersection(payload):
        return {
            source_id: payload[worker_id]
            for worker_id, source_id in WORKER_TO_SOURCE.items()
            if worker_id in payload
        }
    return payload


def _read_json(path: str) -> Any:
    if path == "-":
        return json.load(sys.stdin)
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fixture", choices=(*FIXTURES, "all"), help="Run credential-free route fixtures.")
    group.add_argument("--input", metavar="PATH", help="Load coordinator JSON or a G11 outputs/run.json file.")
    args = parser.parse_args(argv)
    try:
        if args.fixture == "all":
            result = {name: route_findings(documents) for name, documents in FIXTURES.items()}
        elif args.fixture:
            result = route_findings(FIXTURES[args.fixture])
        else:
            result = route_findings(_g11_findings(_read_json(args.input)))
    except (OSError, json.JSONDecodeError, TypeError, ValueError, RuntimeError) as exc:
        print(f"routes: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
