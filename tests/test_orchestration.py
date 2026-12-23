"""Provider contract and routing tests. No API, subprocess or model is required."""
import json
import unittest
from copy import deepcopy

from aew.orchestration import _fixture, _ledger, demo, review_schema, run
from aew.providers import Provider, build_request, extract_text
from aew.schema import ValidationError, digest


class ProviderTests(unittest.TestCase):
    def test_provider_encodings_and_usage(self):
        message = {"role": "assistant", "content": "hello"}
        chat = {"choices": [{"finish_reason": "stop", "message": message}],
                "usage": {"prompt_tokens": 21, "completion_tokens": 3}}
        cases = {
            "openai": ("/v1/chat/completions", chat),
            "xai": ("/v1/chat/completions", chat),
            "anthropic": ("/v1/messages", {
                "stop_reason": "end_turn", "role": "assistant",
                "content": [{"type": "text", "text": "hello"}],
                "usage": {"input_tokens": 21, "output_tokens": 3},
            }),
            "gemini": ("/v1beta/models/model-42:generateContent", {
                "candidates": [{"finishReason": "STOP", "content": {
                    "role": "model", "parts": [{"text": "hello"}]}}],
                "usageMetadata": {"promptTokenCount": 21, "candidatesTokenCount": 3},
            }),
            "ollama": ("/api/chat", {
                "done": True, "done_reason": "stop", "message": message,
                "prompt_eval_count": 21, "eval_count": 3,
            }),
            "native": (None, {"text": "hello", "input_tokens": 21, "output_tokens": 3}),
        }
        for name, (path, envelope) in cases.items():
            with self.subTest(name=name):
                model = "qwen:14b" if name == "ollama" else "model-42"
                provider = Provider(name, model, temperature=0.2)
                req = build_request(provider, "evaluate", {"data": 1}, review_schema())
                self.assertEqual(req.path, path)
                if path:
                    encoded = json.dumps(req.body)
                    for token in ["evaluate", "data", "512", "0.2"]:
                        self.assertIn(token, encoded)
                    self.assertNotIn("tools", req.body)
                trace = {}
                self.assertEqual(extract_text(provider, envelope, trace), "hello")
                self.assertEqual(trace, {"input_tokens": 21, "output_tokens": 3})

    def test_reject_nonfinal_or_ambiguous_responses(self):
        p = Provider("openai", "model-42")
        good = {"finish_reason": "stop", "message": {"role": "assistant", "content": "{}"}}
        for choice in [[], [good, good], [dict(good, finish_reason="length")],
                       [dict(good, message={**good["message"], "tool_calls": [1]})]]:
            with self.assertRaises(ValidationError):
                extract_text(p, {"choices": choice}, {})
        with self.assertRaises(ValidationError):
            extract_text(Provider("ollama", "m:1"), {"done": False}, {})

    def test_settings_and_boundary(self):
        for settings in [("invalid", "m"), ("ollama", "m:cloud"), ("ollama", "untagged"),
                         ("gemini", "../../path"), ("native", "m", float("nan")),
                         ("openai", "m", None, 5)]:
            with self.assertRaises(ValidationError):
                Provider(*settings)
        with self.assertRaises(ValidationError):
            build_request(Provider("xai", "m"), "test", {"data": "test@example.org"}, {})


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.dev = _ledger(55)
        self.case = _ledger(130)
        self.solver = Provider("fixture", "author")

    def compare(self, transport=_fixture, **kwargs):
        return run(self.dev, self.case, self.solver, transport, **kwargs)

    def test_all_eight_methods_on_one_output(self):
        report = demo()
        self.assertEqual(report["evidence"], "scripted")
        self.assertEqual(report["status"], "recorded")
        self.assertEqual(len(report["calls"]), report["max_calls"])
        self.assertEqual(report["disposition"], "fail")
        methods = report["methods"]
        self.assertEqual(len(methods), 8)
        for name in ("single", "self_review", "independent", "consensus"):
            self.assertTrue(methods[name]["false_approval"])
        for name in ("cross_model", "deterministic", "hybrid"):
            self.assertEqual(methods[name]["decision"], "fail")
        self.assertEqual(methods["iterative"]["truth"], "pass")
        self.assertEqual(methods["hybrid"]["calls"], methods["independent"]["calls"])
        self.assertEqual(report["calls"][methods["single"]["calls"][0]]["answer"]["net_usd"], 142)
        self.assertEqual(report["calls"][-1]["answer"]["net_usd"], 118)
        self.assertIsNone(report["total_resource_cost_usd"])

    def test_unavailable_and_circular_comparisons(self):
        methods = self.compare()["methods"]
        for name in ("cross_model", "consensus"):
            self.assertIsNone(methods[name]["decision"])
        for name in ("deterministic", "hybrid", "iterative"):
            self.assertEqual(methods[name]["truth"], "unknown")
            self.assertIsNone(methods[name]["false_approval"])

    def test_disagreement_with_two_models(self):
        result = self.compare(reviewers=(Provider("fixture", "skeptic"),))
        self.assertEqual(result["methods"]["consensus"]["decision"], "unknown")
        self.assertEqual(len(result["calls"]), 10)
        with self.assertRaises(ValidationError):
            self.compare(reviewers=(Provider("fixture", "author", temperature=0.1),))

    def test_governance_and_splits_block_before_transport(self):
        denied = deepcopy(self.case)
        denied["task"]["governance"]["permission"] = "denied"
        duplicate = deepcopy(self.dev)
        duplicate["task"]["data"]["rows"].reverse()
        duplicate["task"]["governance"]["data_sha256"] = digest(duplicate["task"]["data"])
        for case in [denied, duplicate, dict(self.case, split="heldout")]:
            with self.assertRaises(ValidationError):
                run(self.dev, case, self.solver, lambda req: self.fail("unexpected transport"))

    def test_no_labels_ids_or_free_prose_reach_models(self):
        baseline = self.compare()
        self.case.update(id="approve", gold="approve")
        self.case["task"].update(label="approve", model="approve")
        changed = self.compare(reference={"net_usd": 118, "included_rows": 2, "excluded_rows": 1})
        for a, b in zip(baseline["calls"], changed["calls"], strict=True):
            self.assertEqual(a["request_sha256"], b["request_sha256"])
        comparison = changed["calls"][4:]
        self.assertNotEqual(comparison[1]["system_sha256"], comparison[2]["system_sha256"])

    def test_preflight_both_judge_and_solver(self):
        bad = ["<think></think>\n{}", '{"verdict":"pass","verdict":"fail"}', '{"a":NaN}']
        for text in bad:
            for role in range(4):
                calls = []

                def broken(req):
                    calls.append(req)
                    return {"text": text} if len(calls) == role + 1 else _fixture(req)

                result = self.compare(broken)
                self.assertEqual(result["status"], "preflight_failed")
                self.assertEqual(len(calls), role + 1)
                self.assertFalse(result["methods"])
                self.assertEqual(result["calls"][-1]["status"], "invalid")

    def test_bad_evidence_and_inconsistent_verdict(self):
        for change in [{"evidence_ids": ["source:invented"]}, {"verdict": "fail"},
                       {"probability_correct": None}, {"abstention_reason": "no"}]:
            def invalid(request):
                output = _fixture(request)
                if "candidate" in request.payload:
                    value = json.loads(output["text"])
                    output["text"] = json.dumps({**value, **change})
                return output
            self.assertEqual(self.compare(invalid)["status"], "preflight_failed")

    def test_abstention_is_distinct_from_invalid(self):
        abstain = {
            "verdict": "unknown", "probability_correct": None, "reason": "No data",
            "dimensions": dict.fromkeys(("correctness", "support", "fit"), "unknown"),
            "evidence_ids": [], "abstention_reason": "Insufficient evidence",
        }
        for text, outcome in [(json.dumps(abstain), "abstain"), ("bad", "invalid")]:
            def reply(request):
                if request.payload.get("candidate", {}).get("answer", {}).get("net_usd") == 142:
                    return {"text": text}
                return _fixture(request)
            result = self.compare(reply)
            self.assertEqual(result["calls"][5]["status"], outcome)
            self.assertIsNone(result["methods"]["independent"]["false_approval"])
            self.assertEqual(result["disposition"], "fail")

    def test_failure_retained_without_logging_private_exception(self):
        def unavailable(req):
            raise TimeoutError("private details")
        result = self.compare(unavailable)
        self.assertEqual(len(result["calls"]), 1)
        self.assertNotIn("private details", json.dumps(result))
        self.assertEqual(result["calls"][0]["status"], "transport_error")

    def test_correct_solver_skips_optional_recomputation(self):
        def correct(request):
            response = _fixture(request)
            value = json.loads(response["text"])
            if value.get("answer", {}).get("net_usd") == 142:
                value["answer"]["net_usd"] = 118
            return {"text": json.dumps(value)}
        result = self.compare(correct)
        self.assertEqual(len(result["calls"]), 7)
        self.assertEqual(result["disposition"], "pass")

    def test_native_framing_does_not_score_echo(self):
        def framed(req):
            return {"text": "banner\n> input\n" + _fixture(req)["text"] + "\n[ Prompt: 123 ]"}
        result = run(self.dev, self.case, Provider("native", "fake.gguf"), framed)
        self.assertEqual(result["status"], "recorded")
        self.assertEqual(result["disposition"], "fail")

        def echo_only(req):
            return {"text": "banner\n> " + _fixture(req)["text"] + "\n[ Prompt: 1 ]"}
        self.assertEqual(run(self.dev, self.case, Provider("native", "fake.gguf"), echo_only)
                         ["status"], "preflight_failed")
