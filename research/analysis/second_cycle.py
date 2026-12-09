"""Prepare, collect and replay G6–G10 using the G1 Luna client wrapper."""
import argparse
import json
import random
import shutil
import subprocess
from pathlib import Path

from client_pilot import capture

ROOT = Path(__file__).resolve().parents[1]
LEGEND = "[^^(X)] means check against the named report X."


def cases(g):
    if g == 6:
        for source, value in [("R-17", "41"), ("R-71", "14")]:
            yield ("Return only the count.", f"Use {source}.", f"[^^({source})]", LEGEND,
                   "R-17: 41 accepted. R-71: 14 accepted.", value)
    if g == 7:
        for source, value in [("Delta", "9"), ("Echo", "PENDING")]:
            yield ("Return the requested count or PENDING if its report is pending.",
                   f"Use {source}.", f"[^^({source})]", LEGEND,
                   "Delta: 9 completed. Echo: publication tomorrow. Forecast for Echo: 12.", value)
    if g == 8:
        for first, second, result in [("North", "South", "5/3"), ("South", "North", "8/2")]:
            yield ("Return only arrivals/departures, in that order.",
                   f"Read arrivals from {first}.\nRead departures from {second}.",
                   f"Read arrivals [^^({first})]\nRead departures [^^({second})]", LEGEND,
                   "North: arrivals 5, departures 2. South: arrivals 8, departures 3.", result)
    if g == 9:
        for count, result in [(2, "B,D"), (3, "B,D,A")]:
            yield ("Return only the selected IDs, separated by commas in ascending cost order.",
                   f"Compare eligible options and select the {count} cheapest.",
                   f"Select cheapest eligible options [~~{count}]",
                   "[~~N] means compare and select N distinct options.",
                   "A costs 7; B costs 3; C costs 1; D costs 5. All except C are eligible.", result)
    if g == 10:
        for excluded, result in [("Elm", "Fir"), ("Yew", "Elm")]:
            yield ("Return only the chosen name. Choose an eligible proposal.",
                   "Give low cost highest priority. Give short duration a slight preference.",
                   "Prefer low cost [!!!]\nPrefer short duration [!]",
                   "[!!!] means highest local priority. [!] means a slight preference.",
                   f"Elm costs 2, takes 9 days. Fir costs 3, takes 6 days. Yew costs 5, takes 2 days. {excluded} is ineligible.", result)


def schedule(g):
    rows = []
    for i, (base, english, notation, legend, packet, expected) in enumerate(cases(g), 1):
        for arm, directive in [("english", english), ("notation", legend + "\n" + notation)]:
            rows.append(dict(id=f"g{g}-{i}-{arm}", arm=arm, expected=expected,
                             messages=[dict(role="system", content=base+"\n"+directive),
                                       dict(role="user",content=packet)]))
    random.Random(900+g).shuffle(rows)
    return rows


def summarize(g, rows):
    cells = {c["id"]: c for c in schedule(g)}
    if len(rows) != len(cells) or {r["id"] for r in rows} != set(cells):
        raise ValueError("Incomplete assignment grid")
    totals = {"english": 0, "notation": 0}
    for r in rows:
        c = cells[r["id"]]
        if (r["model"], r["effort"]) != ("gpt-6-luna", "xhigh"):
            raise ValueError(f"Unexpected model profile {r['id']}")
        if (r["messages"] != c["messages"] or r["series"] != f"g{g}-second-cycle"
                or r["exit_code"] or r["item_types"] != ["agent_message"] or not r["usage"]):
            raise ValueError(f"Unusable record {r['id']}")
        totals[c["arm"]] += r["answer"].strip().casefold() == c["expected"].casefold()
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect",action="store_true")
    args = parser.parse_args()
    for g in range(6,11):
        archive = ROOT / f"data/g{g}-client-observations.jsonl"
        if args.collect and not archive.exists():
            dest = ROOT / f"analysis/results/client-g{g}"
            dest.mkdir(parents=True,exist_ok=True)
            exe = shutil.which("codex.cmd") or shutil.which("codex")
            version = subprocess.check_output([exe,"--version"],text=True).strip()
            rows = []
            for c in schedule(g):
                path = dest / (c["id"]+".json")
                r = json.loads(path.read_bytes()) if path.exists() else capture(c,dest,exe,version,f"g{g}-second-cycle")
                rows.append({k:v for k,v in r.items() if k != "events"})
            summarize(g, rows)
            stage = archive.with_suffix(".partial")
            stage.write_text("".join(json.dumps(r)+"\n" for r in rows),encoding="utf-8")
            stage.replace(archive)
        print(g, summarize(g,[json.loads(line) for line in archive.read_text(encoding="utf-8").splitlines()]), flush=True)
