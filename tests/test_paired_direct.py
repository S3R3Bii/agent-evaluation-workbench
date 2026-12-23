"""Synthetic counterexamples and actual stopped controls. The tests never start inference."""
import json
import tempfile
import unittest
from pathlib import Path

from aew.paired_analysis import analyze, examples
from aew.paired_cases import schema
from aew.paired_direct import CONFIG, PRIOR, design, replay, run
from aew.paired_study import replay as first_replay, sha
from aew.schema import digest
from scripts.run_paired_study import store


class Amendment(unittest.TestCase):
    def test_first_gate(self):
        old = first_replay(PRIOR)
        self.assertEqual((old["status"], old["at"], len(old["calls"])), ("failed_control", "C13", 13))
        self.assertEqual(old["calls"][-1]["error"], "ambiguous_channel")
        self.assertIsNone(old["calls"][-1]["final"])
        self.assertNotIn("methods", analyze(old))
        with self.assertRaisesRegex(ValueError, "record_overlap"):
            design(old["study"]["seed"])

    def fixture(self, missing=False):
        plan = design(9385)
        targets = {t["id"]: t["answer"] for t in plan["cases"]}
        calls = []

        def emit(req):
            slot = len(calls)+1
            self.assertEqual(req["grammar_sha256"], digest(schema(req["role"])))
            if req["phase"] == "control":
                v = plan["controls"][slot-1]["expected"]
            elif req["role"] in ("solve", "correct"):
                v = targets[req["key"].split("/")[0]]
                if req["role"] == "solve" and req["model"] == "qwen":
                    v = None if missing else v+1
            else:
                v = "approve"
            field = schema(req["role"])["required"][0]
            call = dict(request=req, slot=slot, seconds=1.5, elapsed_with_checks=1.6,
                        status="abstain" if v in (None, "abstain") else "valid",
                        value=v, error=None, final=json.dumps({field: v}), channel=False,
                        trace_sha256="1"*64, raw_sha256="2"*64, gpu_peak_mib=8000,
                        external_usd=0, input_tokens=None, output_tokens=None, total_cost_usd=None)
            calls.append(call)
            return call

        return dict(run(plan, emit), study=plan, calls=calls)

    def test_corrected_vs_prevented(self):
        fixture = self.fixture()
        self.assertEqual(len(examples(fixture)), 48)
        result = analyze(fixture)
        methods = result["methods"]
        self.assertEqual(result["resources"]["n"], 194)
        self.assertEqual(result["resources"]["seconds"], 291)
        self.assertEqual(methods["hybrid"]["block"], 16)
        self.assertEqual(methods["consensus"]["wrong"], 16)
        self.assertEqual(methods["iterative"]["right"], 32)
        self.assertEqual(methods["iterative"]["calls"], 48)
        self.assertEqual(result["fixed"], 16)
        self.assertEqual(result["veto"]["wrong_release"]["delta"], -1)
        self.assertEqual(result["veto"]["correct_release"]["delta"], 0)
        self.assertIsNone(result["generated_review"]["arms"]["qwen"]["brier"])
        self.assertEqual(result["controlled_review"]["arms"]["gpt_oss"]["false_approvals"], 8)
        self.assertEqual(result["generated_review"]["paired"]["agreement_n"], 32)

    def test_missing_drafts_are_in_workflow_denominators(self):
        report = analyze(self.fixture(True))
        self.assertEqual(report["generated_review"]["missing_drafts"], 16)
        self.assertEqual(report["generated_review"]["paired"]["n"], 16)
        self.assertIsNone(report["veto"]["wrong_release"]["delta"])
        for arm in report["methods"].values():
            self.assertEqual((arm["n"], arm["refer"], arm["right"]), (32, 16, 16))

    def test_replay_rejects_edits_even_with_new_manifest(self):
        data = self.fixture()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            store(folder/"plan.json", dict(study=data["study"], runtime=CONFIG))

            def write():
                content = "".join(json.dumps(r)+"\n" for r in data["calls"]).encode()
                (folder/"calls.jsonl").write_bytes(content)
                m = {"attempts": 194, "measured_seconds": 291, "wall_seconds": 350, "status": "complete",
                     "calls.jsonl": sha(content), "plan.json": sha((folder/"plan.json").read_bytes())}
                (folder/"manifest.json").write_bytes(json.dumps(m).encode())

            write()
            self.assertEqual(analyze(replay(folder)), analyze(data))
            data["calls"][-1]["request"]["grammar_sha256"] = None
            write()
            with self.assertRaisesRegex(ValueError, "call_order_or_payload"):
                replay(folder)
