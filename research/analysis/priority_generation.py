"""G3 paired priority study. Default mode prints the frozen design."""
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
    rows = []
    options = ["Larch uses 40 MB and takes 90 ms.", "Orchid uses 80 MB and takes 30 ms."]
    criteria = ["low memory use", "low latency"]
    for high, lines_reversed, options_reversed, spelling, placement in itertools.product(
            (0, 1), (False, True), (False, True), ("english", "ascii"), ("instruction", "inline")):
        lines = []
        for i, criterion in enumerate(criteria):
            if spelling == "english":
                lines.append(f"Give {criterion} " + ("highest local priority." if i == high else "a slight preference."))
            else:
                lines.append(f"Prefer {criterion} " + ("[!!!]" if i == high else "[!]"))
        directive = "\n".join(lines[::-1] if lines_reversed else lines)
        system = "Answer the task."
        if spelling == "ascii":
            system += "\n[!] or [priority] means a slight preference. [!!!] or [priority 3] means highest local priority. Each applies to its own line."
        user = ("Choose one of two eligible designs. Return only its name.\n" +
                "\n".join(options[::-1] if options_reversed else options))
        if placement == "instruction":
            system += "\n" + directive
        else:
            user += "\n" + directive
        metadata = dict(high=criteria[high], lines_reversed=lines_reversed,
                        options_reversed=options_reversed, spelling=spelling, placement=placement)
        label = "g3-" + hashlib.sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest()[:16]
        rows.append(dict(id=label, expected=["Larch", "Orchid"][high], **metadata,
                         messages=[dict(role="system", content=system), dict(role="user", content=user)]))
    random.Random(803).shuffle(rows)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path)
    destination = parser.parse_args().collect
    rows = schedule()
    if destination is None:
        for row in rows:
            print(json.dumps(row))
    else:
        destination.mkdir(parents=True, exist_ok=True)
        executable = shutil.which("codex.cmd") or shutil.which("codex")
        version = subprocess.check_output([executable, "--version"], text=True).strip()
        for row in rows:
            path = destination / (row["id"] + ".json")
            record = json.loads(path.read_bytes()) if path.exists() else capture(
                row, destination, executable, version, "g3-priority")
            if (record["series"] != "g3-priority" or record["messages"] != row["messages"]
                    or record["exit_code"] or record["item_types"] != ["agent_message"]
                    or not record["answer"] or record["usage"] is None):
                raise ValueError(f"Unusable attempt {row['id']}")
