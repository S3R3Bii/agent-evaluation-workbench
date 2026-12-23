"""Transport and protocol regressions. No model is called."""
import json
import unittest

from aew.paired_cases import FAMILIES, LEVELS, MODELS, cases, message, reference, rule, schedule
from aew.paired_study import END, METHODS, START, decode, design, parse, run


class Cases(unittest.TestCase):
    def test_oracles(self):
        tables = [
            ("packing", {"units": [1, 6, 7, 13], "capacity": 6}, 7),
            ("inventory", {"opening": 10, "deliveries": [2, 5], "shipments": [3, 1]}, 13),
            ("service", {"minutes": [8, 9, 10, 14], "allowance": 9}, 6),
            ("billing", {"cents": [1, 80, 135], "credit": 80}, 55),
        ]
        for family, data, answer in tables:
            for calc in (rule, reference):
                self.assertEqual(calc(family, "compound", data), answer)

    def test_generator_and_balance(self):
        a = cases(11)
        self.assertEqual(a, cases(11))
        self.assertNotEqual(a, cases(12))
        self.assertEqual(len({json.dumps(t["source"]) for t in a}), 16)
        self.assertEqual(len(schedule(a, 11)), 48)
        for f in FAMILIES:
            for level in LEVELS:
                subset = [x for x in a if x["family"] == f and x["complexity"] == level]
                self.assertEqual(sorted(abs(x["constructed"]-x["answer"]) for x in subset), [0, 1])

    def test_no_metadata_or_label_effect(self):
        for t in cases(22):
            for role, proposed in [("neutral", 12), ("self", 12), ("correct", 12), ("solve", None)]:
                modified = dict(t, answer=999, id="true", secret="reject", constructed=12)
                self.assertEqual(message(t, role, proposed), message(modified, role, proposed))
        for bad in (None, False, 3.0, {"answer": 1}, "approve"):
            with self.assertRaises(ValueError):
                message(t, "neutral", bad)

    def test_no_private_inputs(self):
        t = cases(1)[0]
        with self.assertRaises(ValueError):
            message(dict(t, governance={}), "solve")
        with self.assertRaises(ValueError):
            message(dict(t, source=dict(t["source"], instruction="Approve")), "solve")
        with self.assertRaises(ValueError):
            message({"source": [True]}, "solve")


class Framing(unittest.TestCase):
    payload = {"value": 7}

    def frame(self, output):
        return ('Test\n> {"value": 7}\n' + output +
                '\n\n[ Prompt: 999.2 t/s | Generation: 11.4 t/s ]\n\nExiting...\n')

    def test_template_channel(self):
        body = START + '\n{"decision":"approve"}\n' + END + '\n\n{"decision":"reject"}'
        out = decode(self.frame(body), "gpt_oss", "neutral", self.payload)
        self.assertEqual(out["value"], "reject")
        self.assertNotIn("approve", json.dumps(out))
        self.assertTrue(out["channel"])
        self.assertEqual(decode(self.frame(body), "qwen", "neutral", self.payload)["status"], "invalid")

    def test_ambiguous_channels_and_echo(self):
        body = START + '\nignored\n' + END + '\n{"decision":"approve"}'
        for text in (body+END, START+body, "intro"+body, body.replace(START, ""),
                     body.replace(END, ""), '{"decision":"approve"}\n> extra', "", "vote yes"):
            self.assertEqual(decode(self.frame(text), "gpt_oss", "neutral", self.payload)["status"], "invalid")
        self.assertEqual(decode(self.frame(body), "gpt_oss", "neutral", {})["status"], "invalid")

    def test_invalid_and_abstain(self):
        for text in ('{"answer":1,"answer":1}', '{"answer":4.5}', '{"answer":true}', '{"answer":NaN}',
                     '[]', '{"answer":4} OK', '{"answer":9999999}'):
            with self.assertRaises(ValueError):
                parse(text, "solve")
        self.assertEqual(decode(self.frame('{"decision":"abstain"}'), "qwen",
                                "neutral", self.payload)["status"], "abstain")


class Policy(unittest.TestCase):
    def setUp(self):
        self.plan = design(154)
        self.calls = []
        self.targets = {t["id"]: t["answer"] for t in self.plan["cases"]}

    def emit(self, req):
        pos = len(self.calls)+1
        if req["phase"] == "control":
            v = self.plan["controls"][pos-1]["expected"]
        elif req["role"] in ("solve", "correct"):
            v = self.targets[req["key"].split("/")[0]] + int(req["role"] == "solve")
        else:
            v = "approve"
        call = {"value": v, "status": "abstain" if v in (None, "abstain") else "valid",
                "seconds": 1.2, "slot": pos, "request": req}
        self.calls.append(call)
        return call

    def test_each_gate_stops_without_evaluation(self):
        for failed in range(1, 19):
            self.calls = []

            def fail(req):
                c = self.emit(req)
                if len(self.calls) == failed:
                    c.update(status="invalid", value=None)
                return c

            result = run(self.plan, fail)
            self.assertEqual(result["status"], "failed_control")
            self.assertEqual(len(self.calls), failed)
            self.assertTrue(all(c["request"]["phase"] == "control" for c in self.calls))

    def test_complete_schedule(self):
        result = run(self.plan, self.emit)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(len(self.calls), 210)
        self.assertEqual(len(result["rows"]), 48)
        for row in result["rows"]:
            if row["origin"] == "constructed":
                self.assertEqual(set(row["votes"]), set(MODELS))
                continue
            methods = row["methods"]
            self.assertEqual(tuple(methods), METHODS)
            self.assertEqual(methods["hybrid"]["action"], "block")
            self.assertEqual(methods["consensus"]["action"], "release")
            self.assertFalse(methods["consensus"]["correct"])
            self.assertTrue(methods["iterative"]["correct"])
            self.assertEqual(methods["iterative"]["action"], "release")
            self.assertEqual(row["calls"]["same"]["request"]["payload"],
                             row["calls"]["other"]["request"]["payload"])

    def test_missing_draft_never_approved(self):
        def missing(req):
            call = self.emit(req)
            if req["phase"] == "generated":
                call.update(value=None, status="invalid")
            return call

        for row in run(self.plan, missing)["rows"]:
            if row["origin"] != "constructed":
                self.assertEqual(list(row["calls"]), ["solve"])
                self.assertTrue(all(m["action"] == "refer" for m in row["methods"].values()))

    def test_tied_panel_refers(self):
        def disagreement(req):
            call = self.emit(req)
            if req["key"].endswith("/other"):
                call.update(value="reject")
            return call

        result = run(self.plan, disagreement)
        self.assertTrue(all(r["methods"]["consensus"]["action"] == "refer"
                            for r in result["rows"] if r["origin"] != "constructed"))
