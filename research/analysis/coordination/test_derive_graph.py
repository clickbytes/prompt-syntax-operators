import json
import unittest
from graphlib import CycleError
from pathlib import Path

from derive_graph import derive, resolve_inputs


class BoundPlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(Path(__file__).with_name("bound-plan.json").read_bytes())

    def test_graph_matches_existing_g11_scheduler(self):
        reference = json.loads(Path(__file__).with_name("reference-plan.json").read_bytes())
        result = derive(self.plan)
        self.assertEqual(result["predecessors"], reference)
        self.assertEqual(result["parallel_waves"], [["check_a", "check_b"], ["reconcile"]])

    def test_an_extra_input_dependency_changes_ready_order(self):
        self.plan["tasks"]["check_b"]["inputs"]["previous"] = "check_a.finding"
        self.assertEqual(derive(self.plan)["parallel_waves"], [["check_a"], ["check_b"], ["reconcile"]])

    def test_swapping_ports_preserves_graph_but_changes_the_handoff(self):
        baseline = derive(self.plan)
        bindings = self.plan["tasks"]["reconcile"]["inputs"]
        results = {"packet": {"claim": "ready"}, "check_a": {"finding": 12}, "check_b": {"finding": 5}}
        self.assertEqual(resolve_inputs(bindings, results)["left"], 12)
        bindings["left"], bindings["right"] = bindings["right"], bindings["left"]
        self.assertEqual(derive(self.plan), baseline)
        self.assertEqual(resolve_inputs(bindings, results)["left"], 5)

    def test_unavailable_fields_and_cycles_stop_planning(self):
        self.plan["tasks"]["check_a"]["inputs"]["evidence"] = "check_b.typo"
        with self.assertRaises(ValueError):
            derive(self.plan)
        self.plan["tasks"]["check_a"]["inputs"]["evidence"] = "reconcile.decision"
        with self.assertRaises(CycleError):
            derive(self.plan)
