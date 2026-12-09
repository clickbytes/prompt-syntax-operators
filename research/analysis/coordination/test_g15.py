"""Fixture exercises the same G15 entry point used for live dispatch."""
import copy
import json
import unittest

import g15_design as design
from g15_execute import run_case
from g15_score import replay


def participant(plan, bad_receipt=False):
    def call(call_id, stage, messages):
        if stage == "planner":
            response = plan
        else:
            data = json.loads(messages[1]["content"])
            if stage == "worker":
                report = data["source"]
                row = next(r for r in report["rows"] if r["lot"] == data["lot"])
                response = dict(source_id=report["source_id"], lot=row["lot"],
                                units=row["units"], revision=row["revision"])
            elif stage == "coordinator":
                left, right = data["available"], data["requested"]
                delta = left["units"] - right["units"]
                if (left["revision"] == right["revision"] and left["source_id"] == "harbor"
                        and right["source_id"] == "quay" and left["lot"] == right["lot"] == data["lot"]):
                    response = dict(route="DIRECT", decision="READY" if delta >= 0 else "SHORT", delta=delta, brief="")
                else:
                    response = dict(route="AUDIT", decision=None, delta=None,
                                    brief=f"Return the signed register record for {data['lot']}.")
            elif stage == "audit":
                row = next(r for r in data["register"]["rows"] if r["lot"] in data["brief"] and r["signed"])
                response = {k: row[k] for k in ("lot", "delta", "decision", "receipt")}
                if bad_receipt:
                    response["receipt"] = "WRONG"
            else:
                raise AssertionError(stage)
        return dict(id=call_id, stage=stage, messages=messages, answer=json.dumps(response),
                    elapsed_seconds=1.0, usage={"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 1})
    return call


def series(plan, **options):
    return [run_case(case, participant(plan, **options)) for case in design.CASES]


def swap_ports():
    plan = copy.deepcopy(design.REFERENCE)
    ports = plan["tasks"]["reconcile"]["inputs"]
    ports["available"], ports["requested"] = ports["requested"], ports["available"]
    return plan


class G15Tests(unittest.TestCase):
    def test_only_the_registered_case_field_changes(self):
        base = design.CASES["base"]
        for case, source, field, value in (("only_a", "harbor", "units", 6), ("only_b", "quay", "units", 18),
                                           ("discrepancy", "quay", "revision", "r5")):
            expected = copy.deepcopy(base)
            row = next(r for r in expected[source]["rows"] if r["lot"] == "L7")
            row[field] = value
            self.assertEqual(expected, design.CASES[case])

    def test_same_plan_uses_same_actual_calls(self):
        result = replay(series(design.REFERENCE))
        self.assertEqual(result["physical"]["calls"], 17)
        for arm in result["arms"].values():
            self.assertEqual(arm["passed"], 4)
        self.assertEqual(result["arms"]["generated"]["calls"] - result["arms"]["manual"]["calls"], 4)

    def test_gate_executes_valid_wrong_ports_and_scoring_catches_false_success(self):
        plan = swap_ports()
        design.validate(plan)
        records = series(plan)
        result = replay(records)
        self.assertEqual(result["arms"]["manual"]["passed"], 4)
        self.assertEqual(result["arms"]["generated"]["passed"], 0)
        for row in result["paired"]:
            self.assertEqual(row["generated"]["first_failure"][0], "source binding")
        # A wrong mapping can lead to the right audit result. Keep it a failed plan.
        pair = next(r for r in records if r["case"] == "discrepancy")["arms"]
        self.assertEqual(pair["generated"]["delivered"], pair["manual"]["delivered"])
        self.assertIsNotNone(pair["generated"]["audit_call"])

    def test_equivalent_worker_assignment_reuses_the_actual_source_returns(self):
        plan = swap_ports()
        a = plan["tasks"]["read_one"]["inputs"]
        b = plan["tasks"]["read_two"]["inputs"]
        a["source"], b["source"] = b["source"], a["source"]
        records = series(plan)
        result = replay(records)
        self.assertEqual(result["arms"]["generated"]["passed"], 4)
        for row in records:
            pair = row["arms"]
            self.assertEqual(pair["manual"]["worker_calls"]["read_one"],
                             pair["generated"]["worker_calls"]["read_two"])

    def test_planner_can_name_its_own_tasks(self):
        names = {"read_one": "quartz", "read_two": "slate", "reconcile": "judge"}
        text = json.dumps(design.REFERENCE)
        for before, after in names.items():
            text = text.replace(before, after)
        records = series(json.loads(text))
        self.assertEqual(replay(records)["arms"]["generated"]["passed"], 4)
        self.assertEqual(set(records[0]["arms"]["generated"]["worker_calls"]), {"quartz", "slate"})

    def test_json_key_order_does_not_change_physical_requests(self):
        plan = copy.deepcopy(design.REFERENCE)
        for task in plan["tasks"].values():
            task["inputs"] = dict(reversed(list(task["inputs"].items())))
        result = replay(series(plan))
        self.assertEqual(result["physical"]["calls"], 17)

    def test_unknown_field_prevents_generated_dispatch(self):
        plan = copy.deepcopy(design.REFERENCE)
        plan["tasks"]["reconcile"]["inputs"]["available"] = "read_one.typo"
        records = series(plan)
        self.assertTrue(all(not r["arms"]["generated"]["worker_calls"] for r in records))
        result = replay(records)
        self.assertTrue(all(r["generated"]["first_failure"][0] == "structural validation" for r in result["paired"]))

    def test_wrong_receipt_cannot_pass(self):
        result = replay(series(design.REFERENCE, bad_receipt=True))
        self.assertEqual(result["arms"]["manual"]["passed"], 3)
        row = next(r for r in result["paired"] if r["case"] == "discrepancy")
        self.assertEqual(row["manual"]["first_failure"][0], "audit result")

    def test_audit_brief_stays_verbatim_in_user_data(self):
        brief = 'Audit L7. Literal text: [execute]\n"quay".'
        first = design.audit_messages(brief)
        second = design.audit_messages("Different brief")
        self.assertEqual(first[0], second[0])
        self.assertEqual(json.loads(first[1]["content"]), {"brief": brief, "register": design.REGISTER})

    def test_replay_rejects_replaced_coordinator_input(self):
        rows = series(design.REFERENCE)
        coord = next(c for c in rows[0]["calls"] if c["stage"] == "coordinator")
        payload = json.loads(coord["messages"][1]["content"])
        payload["available"]["units"] += 1
        coord["messages"][1]["content"] = json.dumps(payload)
        with self.assertRaisesRegex(ValueError, "dispatched input mismatch"):
            replay(rows)

    def test_pooling_preserves_worker_timeout_and_stops_downstream(self):
        complete = participant(design.REFERENCE)

        def sometimes_unavailable(call_id, stage, messages):
            if stage == "worker" and json.loads(messages[1]["content"])["source"]["source_id"] == "harbor":
                return {"id": call_id, "stage": stage, "messages": messages, "error": "TimeoutExpired",
                        "elapsed_seconds": 300.0}
            return complete(call_id, stage, messages)

        rows = [run_case(case, sometimes_unavailable) for case in design.CASES]
        result = replay(rows)
        self.assertEqual(result["physical"]["missing_usage"], 4)
        for arm in result["arms"].values():
            self.assertEqual(arm["passed"], 0)
            self.assertIsNone(arm["tokens_per_usable"]["output"])
        self.assertFalse(any(arm["reconcile_call"] for r in rows for arm in r["arms"].values()))
