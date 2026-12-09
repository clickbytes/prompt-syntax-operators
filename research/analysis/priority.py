"""Print coordinator assignments. Only instruction and prompt go to workers."""
from itertools import product
import json
import random


PACKETS = (
    ("headline", "Choose one headline: startup is faster or offline saves now survive restart.",
     ("startup speed", "offline reliability"), ("faster startup", "offline saves survive restart")),
    ("design", "Choose one eligible design: A uses 40 MB and takes 90 ms; B uses 80 MB and takes 30 ms.",
     ("low memory use", "low latency"), ("A", "B")),
    ("summary", "Report the release approval and exactly one optional fact: cost fell or coverage rose.",
     ("test coverage", "cost savings"), ("approval and higher coverage", "approval and lower cost")),
)


def schedule():
    rows = []
    for packet, high, reverse, spelling, profile in product(
            PACKETS, (0, 1), (False, True), ("English", "ASCII"), ("Luna-low", "Terra-medium")):
        task, base, criteria, keys = packet
        lines = []
        for i, criterion in enumerate(criteria):
            if spelling == "English":
                rank = "higher" if i == high else "lower"
                lines.append(f"Give {criterion} {rank} priority.")
            else:
                lines.append(f"Emphasize {criterion}" + ("!!!" if i == high else "!"))
        if reverse:
            lines.reverse()
        instruction = "Answer the supplied task directly using its information."
        if spelling == "ASCII":
            instruction += " A final ! marks a preference; !!! gives highest local priority."
        rows.append(dict(task=task, profile=profile, spelling=spelling, high=high,
                         reverse=reverse, expected=keys[high], instruction=instruction,
                         prompt="\n".join([base, *lines])))
    rng = random.Random(4805)
    rng.shuffle(rows)
    for row in rows:
        row["run"] = f"p-{rng.getrandbits(64):016x}"
    return rows


if __name__ == "__main__":
    for assignment in schedule():
        print(json.dumps(assignment))
