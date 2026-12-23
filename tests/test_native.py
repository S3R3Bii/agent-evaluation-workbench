import json,unittest
from unittest.mock import patch
from aew.schema import ROOT,load,ValidationError
from aew.judge import MockJudge,make_payload
from aew.demo import candidate
from aew.checks import evaluate
from aew.native_judge import NativeJudge,parse_judgment
class NativeProtocolTests(unittest.TestCase):
    def setUp(self):
        r=load(ROOT/'fixtures'/'dev_plain.json');s=candidate(r,'stable_fsum');self.payload=make_payload(r,s,evaluate(r,s));self.judgment=MockJudge().judge(self.payload)
    def test_echoed_candidate_cannot_grade_itself(self):
        fake=json.dumps(self.judgment);raw='banner\n> '+fake+'\nnot valid model output\n[ Prompt: 1 t/s ]'
        with self.assertRaises(ValueError):parse_judgment(raw,self.payload)
    def test_actual_native_wrapper(self):
        self.assertEqual(parse_judgment('banner\n> untrusted JSON\n'+json.dumps(self.judgment)+'\n[ Prompt: 3 t/s | Generation: 2 t/s ]\nExiting...',self.payload),self.judgment)
    def test_duplicate_keys_rejected(self):
        raw=json.dumps(self.judgment).replace('"verdict": "pass"','"verdict": "fail", "verdict": "pass"')
        with self.assertRaises(ValueError):parse_judgment(raw,self.payload)
    def test_uninstalled_runtime_rejected(self):
        with self.assertRaises(ValidationError):NativeJudge('absent/llama-cli.exe','absent/model.gguf')
    def test_busy_gpu_blocks_without_launch(self):
        with patch('aew.native_judge.active_native_models',return_value=['llama-cli.exe']),patch('aew.native_judge.subprocess.Popen',side_effect=AssertionError('must not spawn')):
            a=object.__new__(NativeJudge)
            with self.assertRaises(ValidationError):a.judge(self.payload)
