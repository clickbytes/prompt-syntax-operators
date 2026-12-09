import json
from pathlib import Path
import unittest

from prompt_operators import Annotation, CONTROLS, TASKS, parse
from research.analysis.aliases import DATA, schedule


class AliasTests(unittest.TestCase):
    def test_all_levels_and_names(self):
        for name, (marks, _, _) in CONTROLS.items():
            for n, mark in enumerate(marks, 1):
                label = name if n == 1 else f"{name} {n}"
                self.assertEqual(parse(f"Task [{mark}]"), parse(f"Task [{label}]"))
        for name in TASKS:
            self.assertIn(name, parse(f"Task [{name}]")[0].names)

    def test_scoped_merge(self):
        item, = parse("Assess [^(A)][^^^(B)][^^(A)][.12][..30]")
        self.assertEqual(item.annotations, {Annotation("evidence", 2, "A"),
                         Annotation("evidence", 3, "B"), Annotation("brief", 2, 12)})
        for bad in ("[~~2][~~3]", "[..0]", "[^^()]", "[??30]"):
            with self.assertRaises(ValueError):
                parse("Test " + bad)

    def test_dispatch_pairs_and_balance(self):
        for task in json.loads(DATA.read_text(encoding="utf-8")):
            self.assertEqual(parse(task["prompt"] + "\n" + task["named"])
                             if task["id"] == "priority" else parse(task["prompt"] + task["named"]),
                             parse(task["prompt"] + "\n" + task["ascii"])
                             if task["id"] == "priority" else parse(task["prompt"] + task["ascii"]))
        rows = schedule()
        self.assertEqual(rows, schedule())
        self.assertEqual(len({(r["task"], r["profile"], r["arm"]) for r in rows}), 64)
        self.assertEqual(len({r["run"] for r in rows}), len(rows))
        self.assertTrue(all("key" not in r for r in rows))
