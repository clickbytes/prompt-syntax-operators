"""Audit a frozen G1 preparation snapshot without importing its generator."""
import argparse
import hashlib
import json
from itertools import product
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def audit(directory):
    directory = Path(directory)
    snapshot = json.loads((directory / "snapshot.json").read_bytes())
    names = {"requests.jsonl", "private-key.jsonl", "items.json"}
    require(set(snapshot["sha256"]) == names, "incomplete checksum inventory")
    for name in names:
        digest = hashlib.sha256((directory / name).read_bytes()).hexdigest()
        require(digest == snapshot["sha256"][name], f"checksum mismatch for {name}")
    requests = read_lines(directory / "requests.jsonl")
    assignments = read_lines(directory / "private-key.jsonl")
    items = {item["id"]: item for item in json.loads((directory / "items.json").read_bytes())}
    profiles = {row["profile"] for row in assignments}
    cells = {(row["task"], row["profile"], row["arm"]) for row in assignments}
    arms = ("A", "B", "C", "D", "D0", "E")
    require(len(items) == 8 and len(profiles) == 2, "wrong task or profile count")
    require(cells == set(product(items, profiles, arms)), "incomplete assignment grid")
    size = len(cells)
    require(size == len(requests) == len(assignments) == snapshot["assignments"], "wrong row count")
    key = {row["id"]: row for row in assignments}
    require(len(key) == size and {row["id"] for row in requests} == set(key), "incorrect run IDs")
    for request in requests:
        row = key[request["id"]]
        item = items[row["task"]]
        require(set(request) == {"id", "messages"}, "unexpected dispatch field")
        messages = request["messages"]
        require([m["role"] for m in messages] == ["system", "user"], "unexpected roles")
        require(all(set(m) == {"role", "content"} for m in messages), "unexpected message field")
        require(messages[1]["content"] == item["prompt"], "payload drift")
        require(row["target_rubric"] == item["key"], "mismatched target rubric")
        require(bool(row["quality_rubric"]), "missing quality rubric")
        if row["arm"] != "A":
            require(row["quality_rubric"] == item["key"], "mismatched instructed quality rubric")
        require(all(item["key"] not in m["content"] for m in messages), "rubric in message")
    return size


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(f"Verified {audit(parser.parse_args().directory)} assignments.")
