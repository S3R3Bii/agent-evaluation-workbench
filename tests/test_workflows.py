"""Checks for the synthetic development contracts. No candidate command runs."""
import sqlite3
import unittest
from unittest.mock import patch

from aew import workflows as work
from aew.schema import ValidationError, load


class WorkflowTests(unittest.TestCase):
    def test_controlled_pairs(self):
        rows = work.demo()
        self.assertEqual(len(rows), 11)
        for row in rows:
            with self.subTest(case=row["id"]):
                self.assertEqual(row["split"], "development")
                self.assertEqual(row["status"], "fail")
                self.assertEqual(row["corrected_status"], "pass")
                self.assertEqual(row["reference"], row["corrected"])
                self.assertIn("fail", row["fields"].values())

    def test_prompt_does_not_expose_impact_or_labels(self):
        for key in work.CHECKERS:
            self.assertEqual(set(work.prompt(key)), {"inputs", "question"})
        prompt = work.prompt("reconciliation")
        prompt["inputs"]["bank_cents"] = 0
        self.assertEqual(work.prompt("reconciliation")["inputs"]["bank_cents"], 19500)

    def test_reference_and_prompt_never_load_examples(self):
        with patch.object(work, "load", wraps=load) as spy:
            work.prompt("erp")
            work.evaluate("erp", {})
        self.assertEqual({call.args[0].name for call in spy.call_args_list}, {"tasks.json"})

    def test_unapproved_task_or_source_tamper_blocks_scoring(self):
        with self.assertRaises(ValidationError):
            work.evaluate("heldout", {})
        altered = load(work.FIXTURES / "tasks.json")
        altered["sql"]["inputs"]["payments"].append(["D", "paid"])
        with patch.object(work, "load", return_value=altered):
            with self.assertRaises(ValidationError):
                work.evaluate("sql", {"customers": 3})

    def test_missing_capture_differs_from_incomplete_object(self):
        self.assertEqual(work.evaluate("support", None)["status"], "unknown")
        missing = work.evaluate("support", {})
        self.assertEqual(missing["gates"]["task_completion"], "fail")
        self.assertEqual(missing["gates"]["appropriate_abstention"], "unknown")
        self.assertEqual(missing["status"], "fail")

    def test_candidate_cannot_override_contract(self):
        result = work.evaluate("sql", {"customers": 2, "reference": 1, "status": "pass"})
        self.assertEqual(result["gates"]["instruction_adherence"], "fail")
        self.assertEqual(result["reference"], {"customers": 2})
        self.assertEqual(result["status"], "fail")

    def test_missing_forecast_and_nonfinite_output(self):
        with self.assertRaises(ValidationError):
            work.evaluate("bi", "target met")
        with self.assertRaises(ValidationError):
            work.evaluate("bi", {"conversion_bps": float("inf")})

    def test_nested_boolean_impersonation(self):
        answer = {"first_bad_count": 3, "operator": ">=", "blocked": [0, 0, 1, 1]}
        self.assertEqual(work.evaluate("debugging", answer)["gates"]["regression_cases"], "fail")

    def test_candidate_privacy_failure_without_echo(self):
        result = work.evaluate("handoff", {"owner": "sample@example.org"})
        self.assertEqual(result["gates"]["privacy_screen"], "fail")
        self.assertNotIn("@", str(result))

    def test_citation_is_distinct_from_support(self):
        result = work.evaluate("research", {"source_id": "B2", "days": 60,
                                            "quote": "Returns must arrive within 21 days."})
        self.assertEqual(result["gates"]["source_attribution"], "pass")
        self.assertEqual(result["gates"]["citation_integrity"], "pass")
        self.assertEqual(result["gates"]["claim_support"], "fail")

    def test_duplicate_lookup_requires_escalation(self):
        data = work.prompt("erp")["inputs"]
        records = data["events"][1]["records"]
        records.append(dict(records[1], transfer_id="T-73"))
        answer = work.CHECKERS["erp"](data)
        self.assertIsNone(answer["transfer_id"].value)
        self.assertEqual(answer["action"].value, "escalate")
        self.assertEqual(answer["extra_writes"].value, 0)

    def test_abstention_when_no_match_and_one_clear_match(self):
        data = work.prompt("support")["inputs"]
        for message, expected in [("Hello", None), ("Duplicate charge!", "billing")]:
            data["message"] = message
            answer = work.CHECKERS["support"](data)
            self.assertEqual(answer["queue"].value, expected)
            self.assertEqual(answer["abstain"].value, expected is None)

    def test_latest_version_approval_cannot_hide_blocker(self):
        data = work.prompt("handoff")["inputs"]
        latest = data["versions"][-1]
        latest["approved"] = True
        data["versions"].reverse()
        self.assertFalse(work.CHECKERS["handoff"](data)["ready"].value)
        latest["blockers"].clear()
        self.assertEqual(work.CHECKERS["handoff"](data)["owner"].value, "operations")

    def test_no_negative_order_and_fractional_lead(self):
        data = work.prompt("inventory")["inputs"]
        data.update(weekly_units=[3, 4], on_hand=200)
        answer = work.CHECKERS["inventory"](data)
        self.assertEqual(answer["lead_units"].value, 11)
        self.assertEqual(answer["order_units"].value, 0)

    def test_threshold_uses_unrounded_rate(self):
        data = {"segments": [{"upgrades": 3999, "trials": 20000}], "target_bps": 2000}
        answer = work.CHECKERS["bi"](data)
        self.assertEqual(answer["conversion_bps"].value, 2000)
        self.assertFalse(answer["target_met"].value)

    def test_crosscheck_with_fixed_sql(self):
        data = work.prompt("sql")["inputs"]
        db = sqlite3.connect(":memory:")
        try:
            db.execute("CREATE TABLE payments(account TEXT, status TEXT)")
            db.executemany("INSERT INTO payments VALUES (?, ?)", data["payments"])
            query = "SELECT COUNT(DISTINCT account) AS customers FROM payments WHERE status = 'paid'"
            self.assertEqual(data["query"], query)
            expected = db.execute(query).fetchone()[0]
        finally:
            db.close()
        self.assertEqual(work.evaluate("sql", {"customers": expected})["status"], "pass")
