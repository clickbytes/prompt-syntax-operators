"""Offline regression checks for the study's channel and plan boundaries."""
import json
import unittest
from pathlib import Path

from runner import CASES, _normalise_fact, _source_prompt, validate_plan


class CoordinationTests(unittest.TestCase):
    def test_source_list_marker_leaves_fact_unchanged(self):
        fact = "11 of 12 required checks passed."
        self.assertEqual(_normalise_fact("- " + fact), _normalise_fact(fact))
        self.assertNotEqual(_normalise_fact("-12"), _normalise_fact("12"))

    def test_literal_payload_is_identical_across_arms(self):
        prompts = [_source_prompt(arm, CASES["conflict"], "source_b")
                   for arm in ("english", "named", "ascii")]
        self.assertEqual(len({user for _, user in prompts}), 1)
        self.assertEqual(len({system for system, _ in prompts}), 3)

    def test_plan_requires_both_sources_and_no_cycle(self):
        reference = Path(__file__).with_name("reference-plan.json")
        plan = json.loads(reference.read_text(encoding="utf-8"))
        self.assertTrue(validate_plan(plan)["valid"])
        self.assertFalse(validate_plan(dict(plan, reconcile=["check_a"]))["valid"])
        self.assertFalse(validate_plan(dict(plan, check_a=["reconcile"]))["valid"])


if __name__ == "__main__":
    unittest.main()
