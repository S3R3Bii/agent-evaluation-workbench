"""Constructed fixtures for decision counts, paired estimands and planning."""
from dataclasses import replace
from math import comb
from unittest import TestCase

from aew.statistics_lab import (
    Observation, nested_veto_size, paired, paired_sample_size, stratify, summarize, v4_rows,
)


class DecisionMetrics(TestCase):
    def test_counts_probability_and_missing_cost(self):
        rows = [
            Observation("a", "pass", "pass", probability=.8, seconds=2, external_usd=.10),
            Observation("b", "pass", "fail", probability=.4, seconds=3),
            Observation("c", "fail", "pass", probability=1.0, seconds=9),
            Observation("d", "fail", "pass", error="denominator"),
            Observation("e", "fail", "fail"),
            Observation("f", "unknown", "pass", probability=.9),
        ]
        s = summarize(rows)
        self.assertEqual((s["n"], s["known"], s["decisions"]), (6, 5, 5))
        self.assertEqual((s["accuracy"], s["precision"], s["recall"], s["f1"]),
                         (2 / 5, 1 / 3, 1 / 2, 2 / 5))
        self.assertEqual((s["false_approval_rate"], s["false_rejection_rate"]), (2 / 3, .5))
        self.assertEqual(s["errors"], {"denominator": 1})
        self.assertAlmostEqual(s["brier"], (.04 + .36 + 1) / 3)
        self.assertEqual([b["n"] for b in s["bins"]], [0, 0, 1, 0, 2])
        self.assertEqual(s["bins"][-1]["observed_frequency"], .5)
        self.assertEqual((s["timed_n"], s["median_seconds"], s["cost_n"]), (3, 3, 1))
        self.assertIsNone(s["external_usd"])

    def test_no_valid_reviews_give_no_reviewer_score(self):
        rows = [Observation(str(i // 3), "fail" if i < 20 else "unknown", "invalid",
                            attempt=str(i)) for i in range(24)]
        s = summarize(rows)
        self.assertEqual((s["tasks"], s["invalid"], s["abstentions"], s["coverage"]), (8, 24, 0, 0))
        for metric in ("accuracy", "precision", "recall", "f1", "brier",
                       "false_approval_rate", "false_rejection_rate"):
            self.assertIsNone(s[metric])
        self.assertIsNone(paired(rows, rows)["delta"])
        self.assertIsNone(paired(rows, rows)["kappa"])

    def test_abstention_is_separate_and_conditional_rate_differs_from_release(self):
        rows = [Observation("a", "fail", "pass", complexity="simple", external_usd=0),
                Observation("b", "fail", "abstain", complexity="dependent", external_usd=0),
                Observation("c", "fail", "invalid", external_usd=0)]
        s = summarize(rows)
        self.assertEqual((s["coverage"], s["false_approval_rate"], s["wrong_release_rate"]),
                         (1 / 3, 1, 1 / 3))
        self.assertEqual((s["abstentions"], s["invalid"], s["external_usd"]), (1, 1, 0))
        self.assertEqual(set(stratify(rows)), {"simple", "dependent", None})
        self.assertEqual(stratify(rows)["dependent"]["abstentions"], 1)

    def test_bad_fields_cannot_change_denominators(self):
        for bad in ({"probability": float("nan")}, {"probability": True}, {"probability": 1.1},
                    {"seconds": -2}, {"external_usd": float("inf")}, {"attempt": ""}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Observation("a", "pass", "pass", **bad)
        with self.assertRaises(ValueError):
            Observation("a", "pass", "abstain", probability=0)
        with self.assertRaises(ValueError):
            Observation("a", "pass", "unknown")

    def test_import_separates_arms(self):
        row = dict(condition="left", status="completed", judgment={}, label="pass",
                   prediction="pass", forecast=.9, kind="a", case_id="1", runtime_ms=1500)
        self.assertEqual(v4_rows([row])[0].seconds, 1.5)
        with self.assertRaises(ValueError):
            v4_rows([row, dict(row, condition="right")])


class MatchedAnalysis(TestCase):
    def test_unbalanced_repeats_do_not_outvote_other_tasks(self):
        left = [Observation("a", "pass", "fail", attempt=str(i), family="f") for i in range(3)]
        left.append(Observation("b", "pass", "pass", family="g"))
        right = [replace(x, verdict="pass" if x.task == "a" else "fail") for x in left]
        p = paired(left, reversed(right), cluster="family")
        self.assertEqual((p["n"], p["tasks"], p["clusters"]), (4, 2, 2))
        self.assertEqual((p["left_only_correct"], p["right_only_correct"]), (1, 3))
        self.assertEqual(p["accuracy_delta"], 0)
        self.assertEqual(p["leave_one_out"], {"f": -1, "g": 1})
        self.assertIsNone(p["interval_95"])
        self.assertEqual(p["agreement"], 0)
        self.assertEqual(p["kappa"], -3 / 5)
        # In this two-cluster fixture both extremes have probability 1/4.
        boot = paired(left, right, cluster="family", infer=True, draws=1000)
        self.assertEqual(boot["interval_95"], [-1, 1])

    def test_both_arms_must_retain_invalid_slots(self):
        left = [Observation("a", "fail", "pass"), Observation("b", "pass", "pass")]
        right = [replace(left[0], verdict="abstain"), replace(left[1], verdict="invalid")]
        self.assertEqual(paired(left, right)["n"], 0)
        self.assertEqual(paired(left, right, endpoint="wrong_release")["delta"], -1)
        self.assertEqual(paired(left, right, endpoint="correct_release")["delta"], -1)
        with self.assertRaises(ValueError):
            paired(left, right[1:])

    def test_constant_arms_have_no_kappa(self):
        rows = [Observation("a", "fail", "fail")]
        self.assertEqual(paired(rows, rows)["agreement"], 1)
        self.assertIsNone(paired(rows, rows)["kappa"])
        with self.assertRaises(ValueError):
            paired(rows, rows, infer=True)

    def test_duplicate_or_incompatible_slots_rejected(self):
        row = Observation("a", "fail", "pass")
        with self.assertRaises(ValueError):
            summarize([row, row])
        with self.assertRaises(ValueError):
            paired([row], [replace(row, truth="pass")])
        with self.assertRaises(ValueError):
            paired([row], [row], cluster="family")
        with self.assertRaises(ValueError):
            stratify([row, replace(row, attempt="2", family="other")])


class Planning(TestCase):
    def test_normal_approximation_and_domain(self):
        self.assertEqual([paired_sample_size(.10, q) for q in (.2, .3, .4)], [155, 234, 312])
        with self.assertRaises(ValueError):
            paired_sample_size(.2, .1)

    def test_exact_n_checked_against_direct_binomial_tail(self):
        def power(n):
            return 1 - sum(comb(n, k) * .1**k * .9**(n - k) for k in range(6))
        n = nested_veto_size()
        self.assertLess(power(n - 1), .8)
        self.assertGreaterEqual(power(n), .8)
        self.assertEqual(n, 78)
        self.assertEqual(nested_veto_size(1), 6)
