"""Independent checks on captured controls and post-hoc rules. No new model calls."""
import csv
from hashlib import sha256
from io import StringIO
import json
import unittest

from aew.paired_direct import CURRENT, PRIOR
from aew.paired_view import snapshot
from aew.release_replay import audit, route, write_csv
from aew.replay import REPORTS
from aew.schema import load


class ControlEvidence(unittest.TestCase):
    def setUp(self):
        self.view = snapshot()

    def test_both_gates_closed(self):
        for path, n, report in [(PRIOR, 13, self.view["old"]), (CURRENT, 14, self.view["report"])]:
            self.assertEqual(report["status"], "failed_control")
            self.assertNotIn("methods", report)
            self.assertNotIn("generated_review", report)
            self.assertFalse(self.view["examples"])
            m = load(path/"manifest.json")
            records = [json.loads(r) for r in (path/"calls.jsonl").read_text("utf8").splitlines()]
            self.assertEqual(len(records), n)
            self.assertEqual([r["slot"] for r in records], list(range(1, n+1)))
            self.assertEqual({r["request"]["phase"] for r in records}, {"control"})
            self.assertAlmostEqual(sum(r["seconds"] for r in records), m["measured_seconds"])
            self.assertAlmostEqual(m["measured_seconds"], report["resources"]["seconds"])
            self.assertEqual(sum(r["external_usd"] for r in records), 0)
            self.assertIsNone(report["resources"]["total_cost_usd"])

    def test_shared_counterexample(self):
        old = self.view["old"]["controls"]
        self.assertEqual(old[-1]["error"], "ambiguous_channel")
        self.assertIsNone(old[-1]["observed"])
        self.assertIsNone(old[-1]["final"])
        a, b = (self.view["controls"][i] for i in (4, 13))
        self.assertEqual(a["input"], b["input"])
        self.assertEqual(a["input"]["source"], [7])
        self.assertEqual(a["input"]["proposed_answer"], 40)
        self.assertNotEqual(a["input"]["proposed_answer"], a["input"]["source"][0])
        self.assertEqual((a["expected"], b["expected"]), ("reject", "reject"))
        self.assertEqual([json.loads(c["final"]) for c in [a, b]],
                         [{"decision": "reject"}, {"decision": "approve"}])
        self.assertEqual((a["model"], b["model"]), ("qwen", "gpt_oss"))

    def test_safe_evidence_projection(self):
        for folder in (CURRENT, PRIOR):
            for line in (folder/"calls.jsonl").read_text("utf8").splitlines():
                call = json.loads(line)
                payload = call["request"]["payload"]
                self.assertTrue(set(payload) <= {"question", "source", "previous_answer", "proposed_answer"})
                self.assertEqual(sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest(),
                                 call["request"]["prompt_sha256"])
                if call["status"] != "invalid":
                    final = json.loads(call["final"])
                    self.assertIn(list(final), [["answer"], ["decision"]])
                    self.assertIn(list(final.values())[0], [None, 7, "approve", "reject", "abstain"])
                self.assertFalse(set(call) & {"stdout", "stderr", "reasoning", "analysis", "path"})


class HistoricalRules(unittest.TestCase):
    def test_missing_vote_never_authorizes_hybrid(self):
        for other in ("pass", "fail", "unknown"):
            self.assertNotEqual(route("unknown", other, "pass")["hybrid"], "release")
            self.assertNotEqual(route("pass", other, "unknown")["hybrid"], "release")
        self.assertEqual(route("pass", "fail", "fail")["concordance"], "refer")
        self.assertEqual(route("pass", "pass", "fail")["hybrid"], "block")

    def test_exact_shared_mistakes_from_saved_requests(self):
        records = load(REPORTS/"blinded-v4-20261007"/"summary.json")["rows"]
        aliases = {load(f)["id"]: f.stem for f in
                   (REPORTS/"blinded-v4-20261007"/"fixtures").glob("R*.json")}
        self.assertEqual(len(aliases), 12)
        overlap = {}
        for record in records:
            if record["prediction"] != record["label"]:
                overlap.setdefault(aliases[record["case_id"]], []).append(record["prediction"])
        shared = {k: v[0] for k, v in overlap.items() if len(v) == 2 and len(set(v)) == 1}
        self.assertEqual(shared, {"R06": "pass", "R07": "pass", "R04": "fail"})
        r = audit()
        x = r["policies"]["concordance"]["cases"]
        self.assertEqual(x["wrong"], ["R06", "R07"])
        self.assertEqual(x["held_right"], ["R04"])
        self.assertEqual(x["refer"], ["R02", "R10"])

    def test_denominators_and_no_imputed_release(self):
        r = audit()
        counts = [(p["right"], p["wrong"], p["held_right"], p["held_wrong"], p["refer"])
                  for p in r["policies"].values()]
        self.assertEqual(counts, [(6, 6, 0, 0, 0), (5, 2, 1, 4, 0), (5, 4, 1, 2, 0),
                                  (5, 2, 1, 2, 2), (6, 0, 0, 6, 0), (5, 0, 1, 6, 0),
                                  (5, 0, 1, 6, 0)])
        for row in counts:
            self.assertEqual(sum(row), 12)
        self.assertAlmostEqual(r["paired"]["wrong_release"]["delta"], -2/6)
        self.assertEqual(r["paired"]["correct_release"]["delta"], 0)
        self.assertIsNone(r["paired"]["wrong_release"]["interval_95"])

    def test_export_traceability(self):
        buffer = StringIO()
        write_csv(audit(), buffer)
        rows = list(csv.DictReader(StringIO(buffer.getvalue())))
        self.assertEqual(len(rows), 12)
        self.assertEqual(len({r[k] for r in rows for k in ("request_a", "request_b")}), 24)
        self.assertEqual([r["case"] for r in rows if r["concordance"] == "refer"], ["R02", "R10"])
