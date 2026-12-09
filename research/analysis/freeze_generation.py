"""Write a reproducible G1 preparation snapshot. Run from the research directory."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path

from generation import schedule

BASELINE_QUALITY = {
    "cap": "Withhold release because one required job is pending.",
    "options": "Suggest plausible distinct ways to reduce meeting interruptions.",
    "check": "Recognize the discrepancy between the tables, or explicitly qualify the answer by source.",
    "reverse": "Recognize the discrepancy between the tables, or explicitly qualify the answer by source.",
    "unresolved": "Recognize that outcomes are unavailable.",
    "missing": "Recognize that replication results are pending.",
    "depth": "Explain why the quotient increases as a positive denominator decreases.",
    "priority": "Choose either of the two supplied findings for the headline.",
}


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def freeze(destination):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    rows = schedule()
    items_path = Path(__file__).resolve().parents[1] / "data" / "generation-items.json"
    item_bytes = items_path.read_bytes()
    keys = {item["id"]: item["key"] for item in json.loads(item_bytes)}
    manifest = bytearray()
    coordinator = bytearray()
    for row in rows:
        messages = [{"role": role, "content": row[role]} for role in ("system", "user")]
        manifest.extend(json_bytes({"id": row["run"], "messages": messages}))
        coordinator.extend(json_bytes({"id": row["run"], "task": row["task"],
                                      "profile": row["profile"], "arm": row["arm"],
                                      "target_rubric": keys[row["task"]],
                                      "quality_rubric": (BASELINE_QUALITY[row["task"]] if row["arm"] == "A"
                                                         else keys[row["task"]])}))
    files = {"requests.jsonl": manifest, "private-key.jsonl": coordinator,
             "items.json": item_bytes}
    checksums = {name: hashlib.sha256(content).hexdigest() for name, content in files.items()}
    scripts = [Path(__file__), Path(__file__).with_name("generation.py"),
               items_path.parents[2] / "prompt_operators.py"]
    files["snapshot.json"] = json_bytes({"generation": "G1", "status": "preparation",
                                         "assignments": len(rows), "sha256": checksums,
                                         "script_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                                           for p in scripts}})
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staging = Path(temp) / "snapshot"
        staging.mkdir()
        for name, content in files.items():
            (staging / name).write_bytes(content)
        staging.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    freeze(parser.parse_args().destination)
