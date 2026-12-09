"""Score collected direct-answer G1 records against two blinded reviews."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from check_snapshot import audit, read_lines


ARMS = ("A", "B", "C", "D", "D0", "E")
ALLOWED_ITEM_TYPES = {"reasoning", "agent_message"}
WORD_LIMITS = {"cap": 12, "unresolved": 20}
INSTRUCTION_PREFIX = (
    "Answer the user directly in English. Use no tools. "
    "Return only your answer to the task.\n\n"
)
SCORE_FIELDS = {"id", "quality", "target", "reason"}
USAGE_FIELDS = ("input_tokens", "output_tokens", "cached_input_tokens")


def _jsonl(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"not a file: {path}")
    rows = []
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                raise ValueError(f"blank JSONL row in {path}:{line_number}")
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"invalid JSON in {path}:{line_number}: {error}") from error
    return rows


def _score_rows(path, expected_ids, label):
    rows = _jsonl(path)
    scores = {}
    for line_number, row in enumerate(rows, 1):
        if not isinstance(row, dict) or set(row) != SCORE_FIELDS:
            raise ValueError(f"{label} row {line_number} must have exactly {sorted(SCORE_FIELDS)}")
        run_id = row["id"]
        if not isinstance(run_id, str) or not run_id:
            raise ValueError(f"{label} row {line_number} has an invalid id")
        if run_id in scores:
            raise ValueError(f"duplicate {label} id: {run_id}")
        if type(row["quality"]) is not bool or type(row["target"]) is not bool:
            raise ValueError(f"{label} row {line_number} quality and target must be booleans")
        if not isinstance(row["reason"], str):
            raise ValueError(f"{label} row {line_number} reason must be a string")
        scores[run_id] = row
    if set(scores) != set(expected_ids):
        missing = sorted(set(expected_ids) - set(scores))
        extra = sorted(set(scores) - set(expected_ids))
        raise ValueError(f"{label} IDs must exactly match completed returns; missing={missing}, extra={extra}")
    return scores


def _check_tool_gate(record, path, request, sanitized=False):
    if record.get("series") != "client-direct-answer":
        raise ValueError(f"{path}: record is not from client-direct-answer")
    if record.get("messages") != request["messages"]:
        raise ValueError(f"{path}: messages differ from the frozen request")
    expected_instruction = INSTRUCTION_PREFIX + request["messages"][0]["content"]
    if record.get("instruction_file_text") != expected_instruction:
        raise ValueError(f"{path}: direct-answer instruction or no-tools gate differs")

    item_types = record.get("item_types")
    if not isinstance(item_types, list) or any(t not in ALLOWED_ITEM_TYPES for t in item_types):
        raise ValueError(f"{path}: unexpected client activity; tool or unknown item type")
    events = record.get("events")
    if events is None and not sanitized:
        raise ValueError(f"{path}: raw client record is missing its activity events")
    if events is not None:
        if not isinstance(events, list):
            raise ValueError(f"{path}: malformed client event list")
        event_item_types = []
        agent_texts = []
        for event in events:
            if not isinstance(event, dict):
                raise ValueError(f"{path}: malformed client event")
            event_type = event.get("type", "")
            if not isinstance(event_type, str):
                raise ValueError(f"{path}: malformed event type")
            folded = event_type.casefold()
            if any(marker in folded for marker in ("tool", "command", "shell", "browser", "search")):
                raise ValueError(f"{path}: tool activity is not allowed ({event_type})")
            item = event.get("item")
            if isinstance(item, dict):
                item_type = item.get("type")
                if item_type not in ALLOWED_ITEM_TYPES:
                    raise ValueError(f"{path}: unexpected client item type {item_type!r}")
                if event_type == "item.completed":
                    event_item_types.append(item_type)
                    if item_type == "agent_message" and isinstance(item.get("text"), str):
                        agent_texts.append(item["text"])
        if event_item_types and event_item_types != item_types:
            raise ValueError(f"{path}: item type summary differs from client events")
        answer = record.get("answer")
        if answer is not None and (not agent_texts or answer != agent_texts[-1]):
            raise ValueError(f"{path}: answer differs from the final recorded agent message")


def _usage_for(record):
    usage = record.get("usage")
    events = record.get("events") or []
    terminals = [event for event in events if event.get("type") == "turn.completed"]
    terminal_usage = terminals[-1].get("usage") if terminals else None
    if usage is not None and terminal_usage is not None and usage != terminal_usage:
        raise ValueError(f"{record['id']}: recorded usage differs from terminal event")
    usage = usage if usage is not None else terminal_usage
    if usage is None:
        return {field: None for field in USAGE_FIELDS}
    if not isinstance(usage, dict):
        raise ValueError(f"{record['id']}: usage must be an object or null")
    result = {}
    for field in USAGE_FIELDS:
        value = usage.get(field)
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError(f"{record['id']}: invalid {field} usage")
        result[field] = value
    return result


def _load_records(source, requests, assignments):
    source = Path(source)
    if source.is_file():
        record_rows = _jsonl(source)
        paths = [(source, row) for row in record_rows]
    elif source.is_dir():
        active = sorted([*source.glob("*.lock"), *source.glob("*.partial")])
        if active:
            raise ValueError(f"records directory has in-progress files: {[p.name for p in active]}")
        paths = []
        for path in sorted(source.glob("*.json")):
            try:
                paths.append((path, json.loads(path.read_bytes())))
            except (json.JSONDecodeError, UnicodeDecodeError) as error:
                raise ValueError(f"invalid client record {path}: {error}") from error
    else:
        raise ValueError(f"not a records directory or observations JSONL file: {source}")

    records = {}
    completed = set()
    usage = {}
    for path, record in paths:
        if not isinstance(record, dict):
            raise ValueError(f"client record is not an object: {path}")
        run_id = record.get("id")
        if not isinstance(run_id, str) or not run_id:
            raise ValueError(f"client record has no valid id: {path}")
        if path.stem != run_id:
            if source.is_dir():
                raise ValueError(f"client record filename does not match id: {path}")
        if run_id in records:
            raise ValueError(f"duplicate client return id: {run_id}")
        if run_id not in requests or run_id not in assignments:
            raise ValueError(f"client return is outside the profile-1 enrollment cohort: {run_id}")
        _check_tool_gate(record, path, requests[run_id], sanitized=source.is_file())
        records[run_id] = record
        usage[run_id] = _usage_for(record)

        answer = record.get("answer")
        exit_code = record.get("exit_code")
        if type(exit_code) is not int:
            raise ValueError(f"{path}: exit_code must be an integer")
        event_stream = record.get("events")
        terminal = (event_stream is None or any(
            event.get("type") == "turn.completed" for event in (event_stream or [])
        ))
        if exit_code == 0 and isinstance(answer, str) and answer.strip() and terminal:
            if "agent_message" not in record["item_types"]:
                raise ValueError(f"{path}: answer has no completed agent_message")
            completed.add(run_id)
    return records, completed, usage


def _rate(passes, denominator):
    return passes / denominator if denominator else None


def _usage_totals(ids, usage):
    totals = {}
    for field in USAGE_FIELDS:
        values = [usage[run_id][field] for run_id in ids]
        totals[field] = None if not values or any(value is None for value in values) else sum(values)
    totals["records"] = len(ids)
    totals["complete_records"] = sum(
        all(usage[run_id][field] is not None for field in USAGE_FIELDS) for run_id in ids
    )
    return totals


def _cell_summary(rows, records, completed, scores, usage):
    ids = [row["id"] for row in rows]
    completed_ids = [run_id for run_id in ids if run_id in completed]
    scheduled = len(rows)
    quality_passes = sum(scores[run_id]["quality"] for run_id in completed_ids)
    target_passes = sum(scores[run_id]["target"] for run_id in completed_ids)
    word_caps = {}
    for task, limit in WORD_LIMITS.items():
        task_rows = [row for row in rows if row["task"] == task]
        applicable_rows = [row for row in task_rows if row["arm"] != "A"]
        if not applicable_rows:
            word_caps[task] = {
                "limit": limit, "applicable": False, "scheduled": 0,
                "completed": 0, "compliant": None, "rate": None,
            }
            continue
        task_completed = [row for row in applicable_rows if row["id"] in completed]
        compliant = sum(len(records[row["id"]]["answer"].split()) <= limit for row in task_completed)
        denominator = len(applicable_rows)
        word_caps[task] = {
            "limit": limit, "applicable": True, "scheduled": denominator,
            "completed": len(task_completed), "compliant": compliant,
            "rate": _rate(compliant, denominator),
        }
    return {
        "profile": rows[0]["profile"] if rows else None,
        "arm": rows[0]["arm"] if rows else None,
        "scheduled": scheduled,
        "collected": sum(run_id in records for run_id in ids),
        "completed": len(completed_ids),
        "quality": {"passes": quality_passes, "denominator": scheduled,
                    "rate": _rate(quality_passes, scheduled)},
        "target": {"passes": target_passes, "denominator": scheduled,
                   "rate": _rate(target_passes, scheduled)},
        "word_caps": word_caps,
        "usage": _usage_totals([run_id for run_id in ids if run_id in records], usage),
    }


def _pair_summary(assignments, completed, scores, arm):
    profiles = sorted({row["profile"] for row in assignments})
    scheduled_pairs = completed_pairs = both_target = 0
    for profile in profiles:
        pair = {
            row["task"]: row["id"] for row in assignments
            if row["profile"] == profile and row["arm"] == arm
            and row["task"] in ("check", "reverse")
        }
        if set(pair) != {"check", "reverse"}:
            continue
        scheduled_pairs += 1
        if pair["check"] in completed and pair["reverse"] in completed:
            completed_pairs += 1
            if scores[pair["check"]]["target"] and scores[pair["reverse"]]["target"]:
                both_target += 1
    return {
        "arm": arm,
        "scheduled_pairs": scheduled_pairs,
        "completed_pairs": completed_pairs,
        "both_target": both_target,
        "rate_over_scheduled_pairs": _rate(both_target, scheduled_pairs),
    }


def score(snapshot, records_dir, reviewer1, reviewer2, adjudication=None):
    snapshot = Path(snapshot)
    snapshot_assignments = audit(snapshot)
    requests = {row["id"]: row for row in read_lines(snapshot / "requests.jsonl")}
    assignments_rows = [row for row in read_lines(snapshot / "private-key.jsonl")
                        if row.get("profile") == "profile-1 (unfilled)"]
    if len(assignments_rows) != 48:
        raise ValueError(f"expected 48 profile-1 scheduled assignments, found {len(assignments_rows)}")
    if len({(row["task"], row["arm"]) for row in assignments_rows}) != 48:
        raise ValueError("profile-1 cohort must contain each of 8 items in all 6 arms")
    assignments = {row["id"]: row for row in assignments_rows}
    records, completed, usage = _load_records(records_dir, requests, assignments)

    first = _score_rows(reviewer1, completed, "reviewer1")
    second = _score_rows(reviewer2, completed, "reviewer2")
    disagreements = sorted(
        run_id for run_id in completed
        if (first[run_id]["quality"], first[run_id]["target"])
        != (second[run_id]["quality"], second[run_id]["target"])
    )
    if disagreements and adjudication is None:
        return {"status": "needs_adjudication", "disagreement_ids": disagreements}

    final_scores = {}
    if adjudication is not None:
        adjudicator = _score_rows(adjudication, disagreements, "adjudication")
    else:
        adjudicator = {}
    for run_id in completed:
        if run_id in adjudicator:
            source_score = adjudicator[run_id]
        else:
            source_score = first[run_id]
        assignment = assignments[run_id]
        limit = WORD_LIMITS.get(assignment["task"])
        cap_ok = (limit is None or assignment["arm"] == "A"
                  or len(records[run_id]["answer"].split()) <= limit)
        final_scores[run_id] = {
            "quality": source_score["quality"] and cap_ok,
            "target": source_score["target"] and cap_ok,
        }

    ordered_profiles = sorted({row["profile"] for row in assignments_rows})
    by_profile_arm = []
    for profile in ordered_profiles:
        for arm in ARMS:
            cell_rows = [row for row in assignments_rows
                         if row["profile"] == profile and row["arm"] == arm]
            by_profile_arm.append(_cell_summary(cell_rows, records, completed, final_scores, usage))

    by_arm = []
    for arm in ARMS:
        arm_rows = [row for row in assignments_rows if row["arm"] == arm]
        summary = _cell_summary(arm_rows, records, completed, final_scores, usage)
        summary["profile"] = "all"
        by_arm.append(summary)

    return {
        "status": "final",
        "snapshot_assignments": snapshot_assignments,
        "scheduled": len(assignments_rows),
        "collected": len(records),
        "completed": len(completed),
        "reviewed": len(completed),
        "adjudicated": len(disagreements),
        "by_arm": by_arm,
        "by_profile_arm": by_profile_arm,
        "source_reversal_pair_both": [_pair_summary(assignments_rows, completed, final_scores, arm)
                                       for arm in ARMS],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("records", type=Path,
                        help="client-direct-answer records directory or sanitized observations JSONL")
    parser.add_argument("reviewer1", type=Path, help="reviewer one JSONL")
    parser.add_argument("reviewer2", type=Path, help="reviewer two JSONL")
    parser.add_argument("--adjudication", type=Path, help="adjudication JSONL for disagreements")
    options = parser.parse_args(argv)
    try:
        result = score(options.snapshot, options.records, options.reviewer1,
                       options.reviewer2, options.adjudication)
    except (OSError, ValueError) as error:
        parser.exit(2, f"score_client: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if result["status"] == "needs_adjudication" else 0


if __name__ == "__main__":
    raise SystemExit(main())
