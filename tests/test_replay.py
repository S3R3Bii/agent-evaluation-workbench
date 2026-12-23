import unittest
from unittest.mock import patch
from aew.development import replay
from aew.replay import ARMS, v4, v5c
from scripts.compact_review import parse


class CapturedEvidenceTests(unittest.TestCase):
    def test_controlled_cases(self):
        d = v4()
        self.assertEqual([d["arms"][k]["matches"] for k in ARMS], [9, 7])
        self.assertEqual([d["arms"][k]["false_approvals"] for k in ARMS], [2, 4])
        self.assertEqual([d["arms"][k]["false_rejections"] for k in ARMS], [1, 1])
        self.assertAlmostEqual(d["paired"]["kappa"], 7/11)
        self.assertAlmostEqual(d["seconds"], 170.8366051)

    def test_invalid_is_not_abstention(self):
        study = v5c()
        scores = study["reviewer"]
        self.assertEqual(study["solver_counts"], {"fail": 10, "unknown": 2})
        self.assertEqual((scores["tasks"], scores["n"], scores["invalid"]), (8, 24, 24))
        self.assertEqual((scores["decisions"], scores["abstentions"]), (0, 0))
        self.assertIsNone(scores["accuracy"])
        self.assertIsNone(scores["brier"])
        self.assertEqual(study["framing"], {"empty_think_prefix": 24, "repeated_probability_lines": 10})

    @patch("subprocess.Popen", side_effect=AssertionError("Inference forbidden in replay"))
    def test_new_false_approval(self, _):
        dev = replay()
        self.assertEqual(dev["check"]["status"], "fail")
        self.assertEqual(dev["check"]["expected"]["net_usd"], 35 - 2)
        self.assertEqual(dev["draft"]["answer"]["net_usd"], 31)
        self.assertEqual(dev["self_review"], "invalid")
        self.assertEqual([x["decision"] for x in dev["votes"]],
                         ["approve", "reject", "abstain", "approve", None])
        self.assertEqual(dev["calls"], 7)

    def test_compact_rejects_ambiguous_votes(self):
        for text in ('{"decision":"reject","decision":"approve"}', '{"decision":true}',
                     '{"decision":"approve","extra":0}', '<think></think>{"decision":"approve"}'):
            with self.assertRaises(ValueError):
                parse(text)
