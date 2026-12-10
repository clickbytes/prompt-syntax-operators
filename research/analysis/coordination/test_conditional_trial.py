import json
import unittest

import conditional_trial as trial


def fixture(arm, policy, case, action=None, brief=None):
    action = action or trial.expected(policy, case)
    batch = trial.CASES[case][0]
    if brief is None:
        brief = f"Read batch {batch} and return its decision and receipt." if action in trial.RECORDS else ""
    coord = {"messages": trial.coordinator_messages(arm, policy, case),
             "answer": json.dumps({"action": action, "brief": brief})}
    child = None
    if action in trial.RECORDS and brief.strip():
        child = {"messages": trial.child_messages(action, brief),
                 "answer": json.dumps(trial.RECORDS[action][batch])}
    return {"arm": arm, "policy": policy, "case": case, "coordinator": coord, "child": child}


class ConditionalTests(unittest.TestCase):
    def test_grid_and_literal_payloads(self):
        cells = trial.schedule()
        self.assertEqual(len(set(cells)), 24)
        scored = [trial.score(fixture(*cell)) for cell in cells]
        self.assertTrue(all(r["passed"] for r in scored))
        self.assertEqual(sum(r["dispatched"] for r in scored), 8)
        for case in trial.CASES:
            users = {trial.coordinator_messages(arm, policy, case)[1]["content"]
                     for arm, policy, c in cells if c == case}
            self.assertEqual(len(users), 1)

    def test_dispatch_or_receipt_alone_cannot_pass(self):
        args = ("rule", "follow", "disagreement")
        for row in (fixture(*args, action="REPLACE"), fixture(*args, brief="Find the decision.")):
            self.assertFalse(trial.score(row)["passed"])
        row = fixture(*args)
        row["child"]["answer"] = json.dumps(trial.RECORDS["AUDIT"]["M14"])
        self.assertFalse(trial.score(row)["passed"])

    def test_hidden_child_input_change_is_detected(self):
        row = fixture("english", "follow", "absent")
        row["child"]["messages"][0]["content"] = "Read the correct batch."
        with self.assertRaises(ValueError):
            trial.score(row)
