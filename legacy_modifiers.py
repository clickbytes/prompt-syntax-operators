"""A small, composable set of prompt operators.

This reference reader recognizes only suffix operators. It makes no claim that
a language model will follow them without separate behavioral evaluation.
"""

from __future__ import annotations

from dataclasses import dataclass


_AXES = {
    "?": "depth",
    "!": "care",
    "~": "exploration",
    ">": "action",
    "^": "evidence",
}


@dataclass(frozen=True)
class PromptIntent:
    body: str
    depth: int = 0
    care: int = 0
    brevity: int = 0
    exploration: int = 0
    action: int = 0
    evidence: int = 0

    def guidance(self) -> str:
        """Produce a compact description of the requested response profile."""
        parts = []
        if self.depth:
            parts.append(f"Investigate and explain with depth {self.depth}/3.")
        if self.care:
            parts.append(f"Check key claims, constraints, and uncertainty with care {self.care}/3.")
        if self.brevity:
            parts.append(f"Keep the final answer concise at brevity {self.brevity}/3.")
        if self.exploration:
            parts.append(f"Consider alternatives at exploration {self.exploration}/3.")
        if self.action:
            parts.append(f"Focus on a usable result or next step at action {self.action}/3.")
        if self.evidence:
            parts.append(f"Support material claims with evidence at level {self.evidence}/3.")
        return " ".join(parts)


def parse(text: str) -> PromptIntent:
    """Read operator runs from right to left, without a pattern language.

    Two to four repeated glyphs activate an axis; longer runs saturate at 3.
    The brevity family uses one to three dots inside square brackets.
    Whitespace between tokens and their order do not affect the result.
    """
    source = text.rstrip()
    position = len(source)
    levels = {axis: 0 for axis in (*_AXES.values(), "brevity")}
    found = False

    while position:
        end = position
        while position and source[position - 1].isspace():
            position -= 1
        if not position:
            break

        if source[position - 1] == "]":
            token_end = position
            cursor = position - 1
            while cursor and source[cursor - 1] == ".":
                cursor -= 1
            dots = position - 1 - cursor
            if not (1 <= dots <= 3 and cursor and source[cursor - 1] == "["):
                position = end
                break
            position = cursor - 1
            levels["brevity"] = max(levels["brevity"], dots)
            found = True
            continue

        glyph = source[position - 1]
        if glyph not in _AXES:
            position = end
            break
        cursor = position
        while cursor and source[cursor - 1] == glyph:
            cursor -= 1
        count = position - cursor
        if count < 2:
            position = end
            break
        position = cursor
        axis = _AXES[glyph]
        levels[axis] = max(levels[axis], min(3, count - 1))
        found = True

    body = source[:position].rstrip() if found else source
    return PromptIntent(body=body, **levels)
