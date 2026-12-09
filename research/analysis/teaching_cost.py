"""Pair observed client usage and adjudicated target scores across G1 arms."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_rows(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows):
        raise ValueError(f"duplicate id in {path}")
    return by_id


def analyze():
    data = ROOT / "data"
    key = load_rows(ROOT / "analysis/results/g1-preparation/private-key.jsonl")
    obs = load_rows(data / "g1-client-observations.jsonl")
    ratings = load_rows(data / "g1-client-ratings/judge1.jsonl")
    second = load_rows(data / "g1-client-ratings/judge2.jsonl")
    decisions = load_rows(data / "g1-client-ratings/adjudication.jsonl")
    if set(second) != set(ratings):
        raise ValueError("reviewer coverage differs")
    disagreements = {i for i in ratings if any(ratings[i][field] != second[i][field]
                                               for field in ("quality", "target"))}
    if disagreements != set(decisions):
        raise ValueError("unreconciled or extraneous adjudication")
    ratings.update(decisions)
    if set(obs) != set(ratings) or set(obs) != {i for i in key if key[i]["profile"] == "profile-1 (unfilled)"}:
        raise ValueError("unexpected enrollment or rating IDs")
    cells = {}
    for i, record in obs.items():
        usage = record["usage"]
        if usage.get("cache_write_input_tokens") != 0:
            raise ValueError(f"{i}: this analysis requires a known zero cache-write count")
        uncached = usage["input_tokens"] - usage["cached_input_tokens"]
        visible = usage["output_tokens"] - usage["reasoning_output_tokens"]
        if min(uncached, visible) < 0:
            raise ValueError(f"inconsistent token accounting for {i}")
        task = key[i]["task"]
        ceiling = {"cap": 12, "unresolved": 20}.get(task)
        satisfies_cap = ceiling is None or len(record["answer"].split()) <= ceiling
        cells[task, key[i]["arm"]] = dict(
            uncached_input=uncached, cached_input=usage["cached_input_tokens"],
            output=usage["output_tokens"], target=int(ratings[i]["target"] and satisfies_cap))
    tasks = sorted({task for task, _ in cells})
    contrasts = []
    for left, right in [("D", "D0"), ("D", "B"), ("C", "B"), ("E", "B")]:
        paired = {task: {field: value - cells[task, right][field]
                         for field, value in cells[task, left].items()} for task in tasks}
        totals = {field: sum(row[field] for row in paired.values()) for field in next(iter(paired.values()))}
        contrasts.append(dict(left=left, right=right, paired_deltas=paired, totals=totals))
    return contrasts


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2))
