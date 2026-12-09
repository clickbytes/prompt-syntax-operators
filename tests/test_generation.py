import json
import re
from pathlib import Path
import unittest

from research.analysis.generation import schedule


DATA = Path(__file__).resolve().parents[1] / "research" / "data" / "generation-items.json"
ARMS = ("A", "B", "C", "D", "D0", "E")

# Independent meaning checks for the operator levels used in generation-items.json.
LEGEND_MEANING = {
    ("brief", 2): ("keep the conclusion", "decisive support", "maximum word count"),
    ("explore", 2): ("compare distinct options", "requests that many options"),
    ("verify", 1): ("supported", "contradicted", "unresolved", "verdict"),
    ("evidence", 2): ("check claims against",),
    ("evidence", 3): ("conflicts", "limits", "independence"),
    ("depth", 2): ("mechanism",),
    ("priority", 1): ("preference",),
    ("priority", 3): ("highest local priority",),
}
UNUSED_SIGNATURE = {
    ("brief", 1): "trim repetition",
    ("brief", 2): "maximum word count",
    ("brief", 3): "shortest complete answer",
    ("explore", 1): "consider alternatives",
    ("explore", 2): "compare distinct options",
    ("explore", 3): "overlooked options",
    ("verify", 1): "supported contradicted unresolved verdict",
    ("evidence", 1): "identify the basis",
    ("evidence", 2): "check claims against",
    ("evidence", 3): "conflicts limits independence",
    ("depth", 1): "answer directly",
    ("depth", 2): "mechanism",
    ("depth", 3): "limits and assumptions",
    ("priority", 1): "preference",
    ("priority", 2): "high priority",
    ("priority", 3): "highest local priority",
}

CANONICAL_MEANING = {
    "cap": ("decisive support", "12", "word"),
    "options": ("compare", "distinct", "2", "options"),
    "check": ("supported", "contradicted", "unresolved", "table a"),
    "reverse": ("supported", "contradicted", "unresolved", "table b"),
    "unresolved": ("supported", "contradicted", "unresolved", "summary", "20", "word"),
    "missing": ("conflicts", "limits", "independence", "replication result"),
    "depth": ("mechanism", "decisive support"),
    "priority": ("speed", "reliability", "highest local priority"),
}


def _semantic(text):
    """Normalize layout and punctuation while preserving the words."""
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


class GenerationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = json.loads(DATA.read_text(encoding="utf-8"))
        cls.item_by_id = {item["id"]: item for item in cls.items}
        cls.rows = schedule()
        cls.profiles = tuple(sorted({row["profile"] for row in cls.rows}))
        cls.by_assignment = {
            (row["task"], row["profile"], row["arm"]): row for row in cls.rows
        }

    def test_schedule_has_the_complete_task_profile_arm_grid(self):
        expected = {
            (item["id"], profile, arm)
            for item in self.items
            for profile in self.profiles
            for arm in ARMS
        }
        self.assertEqual(len(self.items), 8)
        self.assertEqual(len(self.profiles), 2)
        self.assertEqual(len(self.rows), 96)
        self.assertEqual(len(self.by_assignment), 96)
        self.assertEqual(set(self.by_assignment), expected)
        for row in self.rows:
            self.assertTrue({"task", "profile", "arm", "system", "user"} <= row.keys())
            self.assertIsInstance(row["system"], str)
            self.assertIsInstance(row["user"], str)

    def test_user_payload_is_paired_and_private_keys_stay_out_of_messages(self):
        for item in self.items:
            for profile in self.profiles:
                rows = [self.by_assignment[(item["id"], profile, arm)] for arm in ARMS]
                for row in rows:
                    self.assertEqual(row["user"], item["prompt"])
                    messages = row["system"] + "\n" + row["user"]
                    self.assertNotIn(item["key"], messages)
                    self.assertNotRegex(messages, r"(?im)^\s*(?:key|arm|run)\s*[:=]")
                    if row.get("run"):
                        self.assertNotIn(str(row["run"]), messages)

    def test_directives_are_in_system_and_ascii_payloads_are_exact(self):
        source_fields = {"B": "english", "C": "named", "D": "ascii", "D0": "ascii"}
        for item in self.items:
            for profile in self.profiles:
                arms = {
                    arm: self.by_assignment[(item["id"], profile, arm)]
                    for arm in ARMS
                }
                for arm, field in source_fields.items():
                    self.assertIn(item[field], arms[arm]["system"])
                self.assertEqual(arms["A"]["system"], "Answer the task.")

    def test_legends_include_only_definitions_used_by_the_item(self):
        for item in self.items:
            used = {
                (match.group(1).casefold(), int(match.group(2) or 1))
                for match in re.finditer(r"\[\s*([a-z]+)(?:\s+(\d+))?\b", item["named"], re.IGNORECASE)
                if (match.group(1).casefold(), int(match.group(2) or 1)) in LEGEND_MEANING
            }
            for profile in self.profiles:
                arms = {
                    arm: self.by_assignment[(item["id"], profile, arm)]
                    for arm in ARMS
                }
                for arm in ("C", "D"):
                    text = _semantic(arms[arm]["system"])
                    for definition_key in used:
                        for definition in LEGEND_MEANING[definition_key]:
                            self.assertIn(_semantic(definition), text)
                    for definition_key, signature in UNUSED_SIGNATURE.items():
                        if definition_key not in used:
                            self.assertNotIn(_semantic(signature), text)
                self.assertIn(item["ascii"], arms["D"]["system"])
                self.assertIn(item["ascii"], arms["D0"]["system"])
                cold = _semantic(arms["D0"]["system"])
                for definition_key in used:
                    for definition in LEGEND_MEANING[definition_key]:
                        self.assertNotIn(_semantic(definition), cold)

    def test_e_contains_canonical_task_meaning(self):
        for item in self.items:
            for profile in self.profiles:
                system = _semantic(self.by_assignment[(item["id"], profile, "E")]["system"])
                for expectation in CANONICAL_MEANING[item["id"]]:
                    self.assertIn(_semantic(expectation), system)
                e_system = self.by_assignment[(item["id"], profile, "E")]["system"]
                self.assertNotIn(item["named"], e_system)
                self.assertNotIn(item["ascii"], e_system)

    def test_priority_and_source_reversal_survive_pairing(self):
        priority = self.item_by_id["priority"]
        self.assertIn("Speed:", priority["prompt"])
        self.assertIn("Reliability:", priority["prompt"])
        self.assertIn("speed [priority]", priority["named"].casefold())
        self.assertIn("reliability [priority 3]", priority["named"].casefold())
        self.assertIn("speed [!]", priority["ascii"].casefold())
        self.assertIn("reliability [!!!]", priority["ascii"].casefold())

        check = self.item_by_id["check"]
        reverse = self.item_by_id["reverse"]
        self.assertEqual(_semantic(check["prompt"]), _semantic(reverse["prompt"]))
        self.assertNotEqual(_semantic(check["key"]), _semantic(reverse["key"]))
        for profile in self.profiles:
            for arm in ARMS:
                check_row = self.by_assignment[("check", profile, arm)]
                reverse_row = self.by_assignment[("reverse", profile, arm)]
                self.assertEqual(check_row["user"], reverse_row["user"])
                if arm != "A":
                    self.assertIn("Table A", check_row["system"])
                    self.assertIn("Table B", reverse_row["system"])


if __name__ == "__main__":
    unittest.main()
