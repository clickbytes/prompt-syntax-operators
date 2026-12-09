"""Print trial assignments. Only instruction and prompt go to participants."""
import itertools
import json
from pathlib import Path
import random

DATA = Path(__file__).resolve().parents[1] / "data" / "aliases.json"
LEGEND = """[brief 2] or [..]: keep the conclusion and decisive support; a numeric argument is a maximum word count. [explore 2] or [~~]: compare alternatives; a number requests that many options. [verify] or [?=]: give a supported, contradicted or unresolved verdict. [evidence 2: X] or [^^(X)]: check against X. Level 3 also assesses limitations. [depth 2] or [???]: explain the mechanism. [priority] or ! marks a preference; level 3 or !!! gives highest local priority. Each suffix applies to its own line."""


def schedule():
    tasks = json.loads(DATA.read_text(encoding="utf-8"))
    rows = []
    for task, profile, arm in itertools.product(tasks, ("Luna-low", "Terra-medium"),
                                                ("english", "named", "ascii", "ascii-cold")):
        spelling = "ascii" if arm == "ascii-cold" else arm
        sep = "\n" if task["id"] == "priority" else " "
        rows.append(dict(task=task["id"], profile=profile, arm=arm,
                         instruction=LEGEND if arm in ("ascii", "named") else "",
                         prompt=task["prompt"] + sep + task[spelling]))
    rng = random.Random(801)
    rng.shuffle(rows)
    for row in rows:
        row["run"] = f"a-{rng.getrandbits(64):016x}"
    return rows


if __name__ == "__main__":
    for row in schedule():
        print(json.dumps(row))
