"""Reproduce the G1–G5 recorded outcomes offline using tracked artifacts."""
import json
import subprocess
import sys
from pathlib import Path

from check_snapshot import audit, read_lines, require
from hybrid_generation import schedule as hybrid_schedule
from score_priority_generation import score as score_priority
from source_material_generation import schedule as material_schedule

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def reviewed_caps(observations, reviews):
    rows = read_lines(DATA / observations)
    ratings = json.loads((DATA / reviews).read_bytes())
    ids = {r["id"] for r in rows}
    require(len(rows) == len(ids), "duplicate observation")
    require(set(ratings) == {"1", "2"}, "missing independent scores")
    for judge in ratings.values():
        require(len(judge) == len(ids) and {r["id"] for r in judge} == ids, "review mismatch")
    return sum(len(row["answer"].split()) <= row["ceiling"] and
               all(any(r["id"] == row["id"] and r["pass"] is True for r in judge)
                   for judge in ratings.values()) for row in rows), len(rows)


def choices(design, filename):
    rows = read_lines(DATA / filename)
    by_id = {r["id"]: r for r in rows}
    require(len(by_id) == len(rows) == len(design) and set(by_id) == {c["id"] for c in design},
            "choice grid mismatch")
    passed = 0
    for c in design:
        r = by_id[c["id"]]
        require(r["messages"] == c["messages"] and r["exit_code"] == 0 and
                r["item_types"] == ["agent_message"], "unexpected input or tool activity")
        passed += r["answer"].strip().upper() == c["expected"]
    return passed, len(rows)


def reproduce():
    snapshot = ROOT / "analysis/results/g1-preparation"
    audit(snapshot)
    scorer = ROOT / "analysis/score_client.py"
    judges = DATA / "g1-client-ratings"
    result = json.loads(subprocess.check_output([sys.executable, scorer, snapshot,
        DATA / "g1-client-observations.jsonl", judges / "judge1.jsonl", judges / "judge2.jsonl",
        "--adjudication", judges / "adjudication.jsonl"]))
    require(result == json.loads((DATA / "g1-client-summary.json").read_bytes()), "G1 summary drift")
    g3 = score_priority(DATA / "g3-client-observations.jsonl")
    require(g3 == json.loads((DATA / "g3-client-summary.json").read_bytes()), "G3 summary drift")
    return {"g1_target": {r["arm"]: r["target"]["passes"] for r in result["by_arm"]},
            "g2_usable": reviewed_caps("g2-client-observations.jsonl", "g2-client-ratings.json"),
            "selected_g1_repairs": reviewed_caps("g1-retrospective-repairs.jsonl", "g1-repair-ratings.json"),
            "g3_correct": [r["correct"] for r in g3],
            "g4_correct": choices(material_schedule(), "g4-client-observations.jsonl"),
            "g5_correct": choices(hybrid_schedule(), "g5-client-observations.jsonl")}


if __name__ == "__main__":
    print(json.dumps(reproduce(), indent=2))
