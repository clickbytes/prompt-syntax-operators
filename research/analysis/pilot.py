"""Emit a deterministic operator-only dispatch manifest as JSON Lines."""
import itertools
import json
from pathlib import Path
import random

TASKS = Path(__file__).resolve().parents[1] / "data" / "pilot.json"
GUIDANCE = "Be concise. Keep every fact, decision, and caveat needed to answer the task."
PROFILES = ("P1", "P2", "P3")


def schedule():
    tasks = json.loads(TASKS.read_text(encoding="utf-8"))
    rows = []
    for task, profile, condition in itertools.product(tasks, PROFILES, "ABCD"):
        suffix = {"A": "", "B": " " + GUIDANCE, "C": " [..]", "D": " [..]"}[condition]
        legend = "The trailing [..] means: " + GUIDANCE if condition == "C" else ""
        rows.append(dict(task=task["id"], profile=profile, condition=condition,
                         instruction=legend, prompt=task["prompt"] + suffix))
    rng = random.Random(2903)
    rng.shuffle(rows)
    for row in rows:
        row["run"] = f"{rng.getrandbits(64):016x}"
    return rows


if __name__ == "__main__":
    for row in schedule():
        print(json.dumps(row, ensure_ascii=True))
