"""Verify and score the 32 prespecified G3 choices from raw or archived observations."""
import argparse
import itertools
import json
from pathlib import Path

from priority_generation import schedule


def score(path):
    observations = ([json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
                    if path.is_file() else [json.loads(p.read_bytes()) for p in path.glob("*.json")])
    by_id = {r["id"]: r for r in observations}
    design = schedule()
    if len(observations) != 32 or set(by_id) != {r["id"] for r in design}:
        raise ValueError("Expected one observation for each of the 32 scheduled cells")
    for cell in design:
        r = by_id[cell["id"]]
        if (r["messages"] != cell["messages"] or r["series"] != "g3-priority" or r["exit_code"]
                or r["item_types"] != ["agent_message"] or not r["answer"] or r["usage"] is None):
            raise ValueError(f"Unusable return {r['id']}")
        choice = r["answer"].strip().casefold()
        cell["valid"] = choice in ("larch", "orchid")
        cell["correct"] = choice == cell["expected"].casefold()
    groups = []
    for spelling, placement in itertools.product(("english", "ascii"), ("instruction", "inline")):
        cells = [r for r in design if (r["spelling"], r["placement"]) == (spelling, placement)]
        swaps = []
        for line_order, option_order in itertools.product((False, True), repeat=2):
            pair = [r for r in cells if (r["lines_reversed"], r["options_reversed"]) ==
                    (line_order, option_order)]
            swaps.append(all(r["correct"] for r in pair))
        groups.append(dict(spelling=spelling, placement=placement, scheduled=len(cells),
                           correct=sum(r["correct"] for r in cells),
                           format_errors=sum(not r["valid"] for r in cells),
                           rank_swaps_passed=sum(swaps), rank_swaps=len(swaps),
                           errors=[r["id"] for r in cells if not r["correct"]]))
    return groups


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    print(json.dumps(score(parser.parse_args().observations), indent=2))
