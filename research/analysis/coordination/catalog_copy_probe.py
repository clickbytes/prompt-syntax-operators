"""G14 follow-up: compare a shape example to a literal catalog-copy instruction."""
import argparse
import json
import random
from pathlib import Path

from binding_trial import compact_call, messages
from runner import _live_client_config, _parse_json_answer


PORTS = ("observed", "baseline")
CATALOG = ["maple.low", "maple.high", "cedar.low", "cedar.high"]
PACKETS = (
    ("Compare Maple's low reading to Cedar's high reading, with the latter as baseline.",
     ("maple.low", "cedar.high")),
    ("Use Maple's low reading as the baseline for Cedar's high reading.",
     ("cedar.high", "maple.low")),
    ("Use Cedar's low reading as the baseline for its high reading.",
     ("cedar.high", "cedar.low")),
    ("Compare Cedar's low reading to its high reading, using the latter as baseline.",
     ("cedar.low", "cedar.high")),
)
WORDING = {
    "shape": "each containing an exact catalog path written as report.field.",
    "copy": "each containing one entry copied verbatim from available_paths.",
}


def schedule():
    cells = [(arm, i) for arm in WORDING for i in range(len(PACKETS))]
    random.Random(1415).shuffle(cells)
    return cells


def request(arm, i):
    instructions = ("Fill both inputs for the next worker. Return only a JSON object with observed and baseline, "
                    + WORDING[arm] + "\n" + PACKETS[i][0])
    return messages(instructions, {"available_paths": CATALOG})


def grade(record, key):
    try:
        obj = _parse_json_answer(record.get("answer", ""))
    except (ValueError, TypeError):
        obj = {}
    return obj == dict(zip(PORTS, key))


def collect(directory, archive):
    if archive.exists():
        raise FileExistsError(archive)
    directory.mkdir(parents=True, exist_ok=False)
    client = _live_client_config()
    with archive.open("x", encoding="utf-8") as out:
        for arm, i in schedule():
            cap = compact_call(f"g14b-{arm}-{i}", request(arm, i), directory, client)
            out.write(json.dumps({"arm": arm, "packet": i, "capture": cap}) + "\n")
            out.flush()
            print(arm, i, grade(cap, PACKETS[i][1]), flush=True)


def replay(archive):
    rows = [json.loads(line) for line in archive.read_text(encoding="utf-8").splitlines()]
    if [(r["arm"], r["packet"]) for r in rows] != schedule():
        raise ValueError("Incomplete or unexpected trial grid")
    reports = {}
    for r in rows:
        arm, i, cap = r["arm"], r["packet"], r["capture"]
        if cap["messages"] != request(arm, i) or cap["id"] != f"g14b-{arm}-{i}":
            raise ValueError("Wrong assignment")
        if not cap.get("error") and (cap["model"], cap["effort"], cap["exit_code"]) != ("gpt-6-luna", "xhigh", 0):
            raise ValueError("Unexpected client profile")
        reports.setdefault(arm, {})[i] = grade(cap, PACKETS[i][1])
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--collect", metavar="NEW_TRACE_DIRECTORY", type=Path)
    args = parser.parse_args()
    if args.collect:
        collect(args.collect, args.archive)
    print(json.dumps(replay(args.archive)))
