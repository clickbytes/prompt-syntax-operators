"""Collect the preregistered G2 client series and its conditional repairs."""
import argparse
import hashlib
import json
import random
import shutil
import subprocess
from pathlib import Path

from client_pilot import capture


DATA = Path(__file__).resolve().parents[1] / "data/g2-word-budgets.json"


def observe(destination, label, messages, executable, version):
    row = {"id": label, "messages": messages}
    path = destination / (label + ".json")
    if path.exists():
        record = json.loads(path.read_bytes())
    else:
        record = capture(row, destination, executable, version, "g2-word-budget")
    if (record["messages"] != messages or record["series"] != "g2-word-budget"
            or record["exit_code"] or not record["answer"]
            or record["item_types"] != ["agent_message"] or record["usage"] is None):
        raise ValueError(f"Unusable attempt {label}; reconcile before resuming.")
    return record


def collect(destination):
    destination.mkdir(parents=True, exist_ok=True)
    executable = shutil.which("codex.cmd") or shutil.which("codex")
    if not executable:
        raise RuntimeError("Codex client unavailable")
    version = subprocess.check_output([executable, "--version"], text=True).strip()
    items = json.loads(DATA.read_bytes())
    if len(items) != 4 or len({i["id"] for i in items}) != 4:
        raise ValueError("Four unique development tasks required")
    cells = [(item, arm) for item in items for arm in ("english", "ascii")]
    random.Random(802).shuffle(cells)
    for item, arm in cells:
        ceiling = item["ceiling_words"]
        if arm == "english":
            system = "Answer the task.\n\n" + item["english"]
        else:
            system = ("Answer the task. " + item["ascii"] +
                      "\n\n[brief 2: N words] or [..N]: keep the conclusion and decisive support; "
                      "N is the maximum word count.")
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": item["prompt"]}]
        label = "g2-" + hashlib.sha256((item["id"] + "/" + arm).encode()).hexdigest()[:16]
        first = observe(destination, label, messages, executable, version)
        count = len(first["answer"].split())
        if count > ceiling:
            revision = system + (f"\nRevise the previous answer. It had {count} words. "
                                 f"Return at most {ceiling} words, retaining the decision and decisive fact.")
            repair_messages = [{"role": "system", "content": revision},
                               {"role": "user", "content": item["prompt"] +
                                "\n\nPrevious answer:\n" + first["answer"]}]
            observe(destination, label + "-revision", repair_messages, executable, version)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    collect(parser.parse_args().destination)
