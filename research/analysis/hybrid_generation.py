"""G5 source reversal and redundant English expansion."""
import argparse
import hashlib
import itertools
import json
import random
import shutil
import subprocess
from pathlib import Path

from client_pilot import capture


def schedule():
    packets = [
        ("build", "A build may ship only with zero failed tests.", "failed tests",
         [("Cedar", 2), ("Birch", 0)]),
        ("route", "A route may open only with zero closed segments.", "closed segments",
         [("West", 0), ("East", 3)]),
    ]
    rows = []
    for (task, rule, unit, reports), index, arm in itertools.product(packets, (0, 1), ("raw", "expanded", "hybrid")):
        target, count = reports[index]
        base = "Return GO or HOLD followed by a space and the decisive count from the designated report."
        raw = f"Assess eligibility. [^^({target})]\n[evidence 2: X] or [^^(X)] means check claims against X."
        expansion = f"Assess eligibility. Check claims against {target}."
        system = base + "\n" + {"raw": raw, "expanded": expansion, "hybrid": raw+"\n"+expansion}[arm]
        user = rule + "\n" + "\n".join(f"{name}: {n} {unit}." for name,n in reports)
        digest = hashlib.sha256(f"{task}/{target}/{arm}".encode()).hexdigest()[:16]
        rows.append(dict(id="g5-"+digest, task=task, target=target, arm=arm,
                         expected=("HOLD" if count else "GO") + f" {count}",
                         messages=[dict(role="system",content=system),dict(role="user",content=user)]))
    random.Random(805).shuffle(rows)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    dest = parser.parse_args().collect
    if dest is not None:
        dest.mkdir(parents=True, exist_ok=True)
        exe = shutil.which("codex.cmd") or shutil.which("codex")
        version = subprocess.check_output([exe, "--version"], text=True).strip()
    for cell in schedule():
        if dest is None:
            print(json.dumps(cell))
            continue
        path = dest / (cell["id"]+".json")
        r = json.loads(path.read_bytes()) if path.exists() else capture(cell,dest,exe,version,"g5-hybrid")
        if (r["messages"] != cell["messages"] or r["series"] != "g5-hybrid" or r["exit_code"]
                or r["item_types"] != ["agent_message"] or not r["answer"]):
            raise ValueError(f"Unusable return {cell['id']}")
