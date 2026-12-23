"""The self-contained reader must match the checked records and illustrative calls."""
from html.parser import HTMLParser
import json
import unittest

from aew.schema import ROOT
from scripts.build_explorer import build, snapshot


class OfflineAssets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.policy = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy":
            self.policy = attrs["content"]
        self.links += [v for k, v in attributes if k in ("href", "src", "srcset", "action")]


class Reader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = snapshot()

    def test_rebuild_matches_exact_archive(self):
        artifact = (ROOT/"dashboard"/"index.html").read_bytes()
        self.assertEqual(build().encode(), artifact)
        tags = OfflineAssets()
        tags.feed(artifact.decode())
        self.assertEqual(tags.links, [])
        self.assertIn("default-src 'none'", tags.policy)

    def test_no_internal_transcripts_or_performance_for_stopped_run(self):
        paired = self.data["paired"]
        self.assertEqual(paired["examples"], [])
        self.assertNotIn("methods", paired["report"])
        self.assertNotIn("accuracy", paired["report"])
        self.assertNotIn("stdout", json.dumps(paired))
        self.assertIsNone(self.data["v5"]["reviewer"]["accuracy"])

    def test_scripted_graph_and_actual_records_are_distinct(self):
        methods = self.data["methods"]
        self.assertEqual(len(methods), 8)
        self.assertEqual(len(self.data["exercises"]), 11)
        self.assertEqual(len(self.data["routing"]["policies"]), 7)
        self.assertEqual(len(self.data["routing"]["rows"]), 12)
        for m in methods.values():
            self.assertNotIn("transport_seconds", m)
            self.assertEqual(len(m["calls"]), len(m["steps"]))
            self.assertEqual(m["steps"][0]["answer"]["net_usd"], 142)
        votes = [s["verdict"] for s in methods["consensus"]["steps"][1:]]
        self.assertEqual(votes, ["pass", "fail", "pass"])
        self.assertTrue(methods["consensus"]["false_approval"])
        self.assertEqual(methods["iterative"]["steps"][-1]["answer"]["net_usd"], 118)
        self.assertFalse(methods["iterative"]["false_approval"])

    def test_gate_order(self):
        trial = self.data["paired"]
        for n, records in [(13, trial["old"]["controls"]), (14, trial["controls"])]:
            self.assertEqual([x["slot"] for x in records], list(range(1, n+1)))
            self.assertTrue(all(x["expected"] == x["observed"] and not x["error"]
                                for x in records[:-1]))
            self.assertNotEqual(records[-1]["expected"], records[-1]["observed"])
