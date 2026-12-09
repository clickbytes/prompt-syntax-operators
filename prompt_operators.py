"""Read trailing annotations on each instruction. Parsing has no side effects."""
from dataclasses import dataclass

# Name, three compact levels, optional argument kind, intended behavior.
CONTROLS = {
    "brief": ((".", "..", "..."), "words", "Trim repetition / keep decisive support / give shortest complete answer."),
    "priority": (("!", "!!", "!!!"), None, "Prefer / give high priority / give highest local priority."),
    "depth": (("??", "???", "????"), None, "Answer directly / explain the mechanism / examine limits and assumptions."),
    "explore": (("~", "~~", "~~~"), "options", "Consider alternatives / compare distinct options / seek overlooked options."),
    "evidence": (("^", "^^", "^^^"), "source", "Identify basis / check claims against evidence / assess limits and independence."),
}
TASKS = {
    "polish": "Improve diction and grammar.", "paraphrase": "Recast the same claims and qualifications.",
    "adapt": "Fit a stated audience or purpose.", "summarize": "Condense source material.",
    "sources": "Find a set of relevant sources.", "verify": "Assess a claim and return a qualified verdict.",
    "compare": "Compare alternatives against criteria.", "ideas": "Generate distinct candidates.",
    "draft": "Produce a first artifact.", "plan": "Order steps and dependencies.",
    "recommend": "Choose an option and give the deciding reason.", "execute": "Perform authorized work.",
    "research-plan": "Design a research protocol and decision gates.", "work-breakdown": "Define assignable work packages.",
    "assign": "Match tasks to agents and write briefs.", "adjudicate": "Identify evidence that discriminates between explanations.",
    "coordinate": "Manage eligible work within resource limits.", "action": "Emphasize a usable result.",
}
TASK_ALIASES = {"?=": "verify"}
NAMES = frozenset(CONTROLS) | TASKS.keys()


@dataclass(frozen=True)
class Annotation:
    name: str
    level: int = 1
    argument: int | str | None = None


@dataclass(frozen=True)
class Instruction:
    body: str
    depth: int = 0
    importance: int = 0
    brevity: int = 0
    names: frozenset[str] = frozenset()
    annotations: frozenset[Annotation] = frozenset()


def quantity(value):
    if not value.isascii() or not value.isdecimal() or int(value) < 1:
        raise ValueError(f"Expected a positive integer, got {value!r}")
    return int(value)


def annotation(token):
    name = TASK_ALIASES.get(token, token)
    if name in TASKS:
        return Annotation(name)
    for name, (marks, unit, _) in CONTROLS.items():
        for level, mark in reversed(list(enumerate(marks, 1))):
            label = name if level == 1 else f"{name} {level}"
            if token in (mark, label):
                return Annotation(name, level)
            if token.startswith(mark):
                arg = token[len(mark):]
                if unit in ("words", "options") and arg.isdecimal():
                    return Annotation(name, level, quantity(arg))
                if unit == "source" and arg.startswith("(") and arg.endswith(")"):
                    source = arg[1:-1].strip()
                    if source and "(" not in source and ")" not in source:
                        return Annotation(name, level, source)
            if token.startswith(label + ": "):
                arg = token[len(label) + 2:].strip()
                if unit == "source" and arg:
                    return Annotation(name, level, arg)
                if unit in ("words", "options") and arg.endswith(" " + unit):
                    return Annotation(name, level, quantity(arg[:-(len(unit)+1)]))
    raise ValueError(f"Unknown or malformed suffix [{token}]")


def parse_line(line: str) -> Instruction:
    rest = line.rstrip()
    found = set()
    while rest:
        glyph = rest[-1]
        if glyph == "]":
            start = rest.rfind("[")
            if start < 0:
                break
            found.add(annotation(rest[start + 1:-1]))
            rest = rest[:start].rstrip()
        elif glyph in "!?":
            prefix = rest.rstrip(glyph)
            count = len(rest) - len(prefix)
            if glyph == "?" and count == 1:
                break
            found.add(Annotation("depth" if glyph == "?" else "priority",
                                 min(3, count - int(glyph == "?"))))
            rest = prefix.rstrip()
        else:
            break
    if not found:
        return Instruction(line)
    if not rest:
        raise ValueError("An operator needs an instruction on the same line")
    merged = set()
    levels = {}
    for name in {a.name for a in found}:
        group = [a for a in found if a.name == name]
        levels[name] = max(a.level for a in group)
        args = {a.argument for a in group if a.argument is not None}
        if name == "evidence":
            for ref in {a.argument for a in group}:
                merged.add(Annotation(name, max(a.level for a in group if a.argument == ref), ref))
        else:
            if name == "explore" and len(args) > 1:
                raise ValueError("Conflicting requested option counts")
            merged.add(Annotation(name, levels[name], min(args) if args else None))
    names = frozenset(levels.keys() - {"depth", "priority", "brief"})
    return Instruction(rest, levels.get("depth", 0), levels.get("priority", 0),
                       levels.get("brief", 0), names, frozenset(merged))


def parse(text: str) -> tuple[Instruction, ...]:
    return tuple(parse_line(line) for line in text.splitlines())
