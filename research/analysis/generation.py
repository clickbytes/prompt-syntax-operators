"""Build the deterministic, role-separated G1 architecture assignment manifest.

Run from ``research`` with ``python analysis/generation.py``. The manifest
contains assignment metadata and exact system/user messages; scoring keys are
read only as part of the input file and are never copied into output rows.
"""

import itertools
import json
from pathlib import Path
import random
import sys


ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__file__).resolve().parents[1] / "data" / "generation-items.json"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from prompt_operators import CONTROLS, TASKS, parse  # noqa: E402


BASE_SYSTEM = "Answer the task."
PROFILE_SLOTS = ("profile-1 (unfilled)", "profile-2 (unfilled)")
ARMS = ("A", "B", "C", "D", "D0", "E")
SEED = 801
EXPECTED_ROWS = 96


def _annotation_order(annotation):
    order = {"verify": 0, "evidence": 1, "depth": 2, "brief": 3,
             "explore": 4, "priority": 5}
    return (order.get(annotation.name, 99), _annotation_key(annotation))


def _legend_pair(name, level):
    if name == "verify":
        return "[verify]", "[?=]", "give a supported, contradicted, or unresolved verdict"

    marks, _, _ = CONTROLS[name]
    mark = marks[level - 1]
    label = name if level == 1 else f"{name} {level}"
    if name == "brief":
        named = f"[{label}: N words]"
        ascii_form = f"[{mark}N]"
        meaning = {
            1: "trim repetition",
            2: "keep the conclusion and decisive support; N gives a maximum word count",
            3: "give the shortest complete answer; N gives a maximum word count",
        }[level]
    elif name == "explore":
        named = f"[{label}: N options]"
        ascii_form = f"[{mark}N]"
        meaning = {
            1: "consider alternatives; N requests that many options",
            2: "compare distinct options; N requests that many options",
            3: "seek overlooked options; N requests that many options",
        }[level]
    elif name == "evidence":
        named = f"[{label}: SOURCE]"
        ascii_form = f"[{mark}(SOURCE)]"
        meaning = {
            1: "identify the basis in SOURCE",
            2: "check claims against SOURCE",
            3: "assess conflicts, limits, and independence using SOURCE",
        }[level]
    else:
        named = f"[{label}]"
        ascii_form = f"[{mark}]"
        meaning = {
            "depth": {
                1: "answer directly",
                2: "explain the mechanism",
                3: "examine limits and assumptions",
            },
            "priority": {
                1: "mark a preference",
                2: "give high priority",
                3: "give highest local priority",
            },
        }[name][level]
    return named, ascii_form, meaning


def bilingual_legend(item):
    """Explain only the normalized operator family/levels used by this item."""
    pairs = {
        (annotation.name, annotation.level)
        for instruction in _parsed(item, "named")
        for annotation in instruction.annotations
    }
    definitions = []
    family_order = {"verify": 0, "evidence": 1, "depth": 2,
                    "brief": 3, "explore": 4, "priority": 5}
    for name, level in sorted(pairs, key=lambda pair: (family_order.get(pair[0], 99), pair[1])):
        named, ascii_form, meaning = _legend_pair(name, level)
        definitions.append(f"{named} or {ascii_form}: {meaning}.")
    return " ".join(definitions)


def _directive_text(item, spelling):
    """Make an annotation parseable in system while leaving the user task intact."""
    directives = item[spelling]
    if item["id"] == "priority":
        return BASE_SYSTEM + "\n" + directives
    return BASE_SYSTEM + " " + directives


def _annotation_key(annotation):
    argument = annotation.argument
    return (annotation.name, annotation.level, type(argument).__name__, str(argument))


def _parsed(item, spelling):
    return parse(_directive_text(item, spelling))


def _signature(instructions):
    return tuple(
        (
            instruction.body,
            tuple(sorted((_annotation_key(a) for a in instruction.annotations))),
        )
        for instruction in instructions
    )


def _sentence(phrase):
    phrase = phrase.strip().rstrip(".")
    return phrase[:1].upper() + phrase[1:] + "."


def _canonical_annotation(annotation, body):
    name = annotation.name
    level = annotation.level
    argument = annotation.argument

    if name == "priority":
        text = body.strip().rstrip(".")
        if text.casefold().startswith("prefer "):
            subject = text[len("prefer "):]
        else:
            subject = text
        if level == 1:
            return _sentence(f"Prefer {subject}")
        if level == 2:
            return _sentence(f"Give high priority to {subject}")
        return _sentence(f"Give the highest local priority to {subject}")

    if name in TASKS:
        if name == "verify":
            return "Assess whether the claim is supported, contradicted, or unresolved."
        return _sentence(TASKS[name])

    if name not in CONTROLS or not 1 <= level <= 3:
        raise ValueError(f"Cannot render parsed annotation: {annotation!r}")
    phrase = CONTROLS[name][2].split(" / ")[level - 1]

    if name == "evidence":
        source = str(argument) if argument is not None else "the supplied evidence"
        if level == 1:
            phrase = f"Identify the basis in {source}"
        elif level == 2:
            phrase = f"Check claims against {source}"
        else:
            phrase = f"Assess conflicts, limits, and independence using {source}"
    elif name == "brief" and argument is not None:
        phrase += f"; use at most {argument} whitespace-delimited words"
    elif name == "explore" and argument is not None:
        phrase += f"; provide {argument} options"

    return _sentence(phrase)


def canonical_english(item):
    """Render the parsed named directives as English for arm E."""
    rendered = []
    for instruction in _parsed(item, "named"):
        for annotation in sorted(instruction.annotations, key=_annotation_order):
            rendered.append(_canonical_annotation(annotation, instruction.body))
    if not rendered:
        raise ValueError(f"{item['id']}: named form contains no parsed directives")
    return "\n".join(rendered)


def _system(item, arm):
    if arm == "A":
        return BASE_SYSTEM
    if arm == "B":
        return BASE_SYSTEM + "\n\n" + item["english"]
    if arm in ("C", "D", "D0"):
        spelling = "named" if arm == "C" else "ascii"
        directive = _directive_text(item, spelling)
        if arm in ("C", "D"):
            return directive + "\n\n" + bilingual_legend(item)
        return directive
    if arm == "E":
        return BASE_SYSTEM + "\n\n" + canonical_english(item)
    raise ValueError(f"Unknown arm: {arm}")


def schedule():
    items = json.loads(DATA.read_text(encoding="utf-8"))
    if len(items) != 8:
        raise ValueError(f"Expected 8 generation items, found {len(items)}")

    rows = []
    for item in items:
        named = _parsed(item, "named")
        ascii_form = _parsed(item, "ascii")
        if _signature(named) != _signature(ascii_form):
            raise ValueError(f"{item['id']}: named and ASCII directives do not parse equally")
        for profile, arm in itertools.product(PROFILE_SLOTS, ARMS):
            rows.append(
                {
                    "task": item["id"],
                    "profile": profile,
                    "arm": arm,
                    "system": _system(item, arm),
                    "user": item["prompt"],
                }
            )

    if len(rows) != EXPECTED_ROWS:
        raise ValueError(f"Expected {EXPECTED_ROWS} assignments, found {len(rows)}")
    if len({(row["task"], row["profile"], row["arm"]) for row in rows}) != EXPECTED_ROWS:
        raise ValueError("Duplicate task/profile/arm assignment")

    rng = random.Random(SEED)
    rng.shuffle(rows)
    run_ids = set()
    for row in rows:
        run_id = f"g1-{rng.getrandbits(64):016x}"
        if run_id in run_ids:
            raise ValueError("Randomized run identifier collision")
        run_ids.add(run_id)
        row["run"] = run_id
    return rows


if __name__ == "__main__":
    for assignment in schedule():
        print(json.dumps(assignment, ensure_ascii=False))
