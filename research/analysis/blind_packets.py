"""Prepare reviewer inputs from a validated snapshot and client response records."""
import argparse
import hashlib
import json
from pathlib import Path

from check_snapshot import audit, read_lines


def packets(snapshot, results):
    audit(snapshot)
    keys = {row["id"]: row for row in read_lines(snapshot / "private-key.jsonl")}
    requests = {row["id"]: row for row in read_lines(snapshot / "requests.jsonl")}
    packets = []
    for path in results.glob("*.json"):
        record = json.loads(path.read_bytes())
        run = record["id"]
        if record["messages"] != requests[run]["messages"] or path.stem != run:
            raise ValueError(f"request mismatch in {path}")
        if not record["answer"]:
            continue
        key = keys[run]
        packets.append(dict(id=run, task=record["messages"][1]["content"],
                            answer=record["answer"], quality=key["quality_rubric"],
                            target=key["target_rubric"]))
    return sorted(packets, key=lambda row: hashlib.sha256(row["id"].encode()).digest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    for packet in packets(args.snapshot, args.results):
        print(json.dumps(packet))
