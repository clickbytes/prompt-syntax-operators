"""Run the Luna xhigh client-profile development series, one process at a time."""
import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from check_snapshot import audit, read_lines


def capture(row, destination, executable, version, series):
    run = row["id"]
    claim = destination / (run + ".lock")
    claim.touch(exist_ok=False)
    messages = row["messages"]
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        instruction = folder / "instructions.txt"
        instruction_text = ("Answer the user directly in English. Use no tools. "
                            "Return only your answer to the task.\n\n" + messages[0]["content"])
        instruction.write_text(instruction_text, encoding="utf-8")
        args = [executable, "exec", "--ignore-user-config", "--ephemeral",
                "--disable", "shell_tool", "--disable", "unified_exec",
                "--skip-git-repo-check", "-s", "read-only", "-m", "gpt-6-luna",
                "-c", "model_reasoning_effort=xhigh", "-c",
                "model_instructions_file=" + json.dumps(instruction.as_posix()),
                "--json", "-"]
        start = time.monotonic()
        result = subprocess.run(args, cwd=folder, input=messages[1]["content"],
                                text=True, encoding="utf-8", errors="replace",
                                capture_output=True, timeout=300)
        events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        items = [e["item"] for e in events if e.get("type") == "item.completed"]
        answers = [i["text"] for i in items if i["type"] == "agent_message"]
        terminal = [e for e in events if e.get("type") == "turn.completed"]
        record = dict(id=run, client=version, model="gpt-6-luna", effort="xhigh",
                      series=series, messages=messages,
                      instruction_file_text=instruction_text,
                      elapsed_seconds=time.monotonic()-start, exit_code=result.returncode,
                      events=events, answer=answers[-1] if answers else None,
                      usage=terminal[-1].get("usage") if terminal else None,
                      item_types=[i["type"] for i in items])
        stage = destination / (run + ".partial")
        stage.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
        stage.rename(destination / (run + ".json"))
    claim.unlink()
    if result.returncode or not answers or not terminal:
        raise RuntimeError(f"Recorded unsuccessful attempt {run}")
    if any(i["type"] not in ("reasoning", "agent_message") for i in items):
        raise RuntimeError(f"Recorded unexpected client activity in {run}")
    return record


def collect(snapshot, destination, limit):
    audit(snapshot)
    key = read_lines(snapshot / "private-key.jsonl")
    selected = {r["id"] for r in key if r["profile"] == "profile-1 (unfilled)"}
    if len(selected) != 48:
        raise ValueError("Expected 48 paired client-profile assignments")
    destination.mkdir(parents=True, exist_ok=True)
    executable = shutil.which("codex.cmd") or shutil.which("codex")
    if not executable:
        raise RuntimeError("Codex CLI unavailable")
    version = subprocess.check_output([executable, "--version"], text=True).strip()
    completed = 0
    for row in read_lines(snapshot / "requests.jsonl"):
        run = row["id"]
        if run not in selected or (destination / (run + ".json")).exists():
            continue
        capture(row, destination, executable, version, "client-direct-answer")
        completed += 1
        if completed >= limit:
            break
    return completed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--limit", type=int, default=1)
    options = parser.parse_args()
    if options.limit < 1:
        parser.error("limit must be positive")
    print(collect(options.snapshot, options.destination, options.limit))
