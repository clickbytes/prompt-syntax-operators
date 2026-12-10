import json
import unittest

import binding_trial as trial


class BindingTests(unittest.TestCase):
    def test_parser_and_all_reversal_keys(self):
        for case, (_, raw, paths, delta) in trial.CASES.items():
            mapping = trial.compile_bindings(raw)
            self.assertEqual(mapping, dict(zip(trial.PORTS, paths)))
            values = trial.bound_values(mapping)
            self.assertEqual(values["observed"] - values["baseline"], delta)
            inputs = trial.messages(trial.CONSUMER, values)
            result = {"messages": inputs, "answer": json.dumps({"delta": delta})}
            self.assertTrue(trial.score(dict(arm="host", case=case, binder=None, consumer=result))["passed"])

    def test_invalid_assignments_cannot_dispatch(self):
        for raw in ("[bind observed <- opal.east]", "[bind observed <- opal.east]\n[bind observed <- amber.west]",
                    "[bind observed <- missing.path]\n[bind baseline <- amber.west]"):
            with self.assertRaises(ValueError):
                trial.compile_bindings(raw)

    def test_wrong_map_cannot_pass_even_with_lucky_final_answer(self):
        case = "cross_fwd"
        wrong = trial.compile_bindings(trial.CASES["cross_rev"][1])
        binder = {"messages": trial.binder_messages("notation", case), "answer": json.dumps(wrong)}
        consumer = {"messages": trial.messages(trial.CONSUMER, trial.bound_values(wrong)),
                    "answer": '{"delta":-13}'}
        result = trial.score(dict(arm="notation", case=case, binder=binder, consumer=consumer))
        self.assertTrue(result["result_ok"])
        self.assertFalse(result["passed"])
