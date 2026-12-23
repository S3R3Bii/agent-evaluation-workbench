import copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from aew.schema import ROOT,digest,save
from aew.ds import evaluate
from scripts.make_ds_cases import cases
from scripts.run_ds_campaign import payload,probability_map,code_hashes

class DSCampaignTests(unittest.TestCase):
    def test_caller_mutation_cannot_change_next_fixture(self):
        before=digest(cases());cs=cases();cs[0]['task']['data']['rows'][0]['value']=999;self.assertEqual(digest(cases()),before)
    def test_blind_payload_has_no_reference_or_label(self):
        for c in cases():
            p=payload(c,'blind');self.assertNotIn('check:structured_answer',[e['id'] for e in p['evidence']]);self.assertNotIn('gold_answer',p);self.assertNotIn('label',p)
    def test_assisted_condition_is_explicit_oracle_disclosure(self):
        c=cases()[1];p=payload(c,'assisted');e=next(x for x in p['evidence'] if x['id']=='check:structured_answer');self.assertEqual(e['finding']['status'],'fail')
    def test_denied_candidate_never_reaches_judge_payload(self):
        c=cases()[0];c['task']['governance']['permission']='denied'
        with self.assertRaises(ValueError):payload(c,'blind')
    def test_hash_tamper_never_reaches_judge_payload(self):
        c=cases()[0];c['task']['data']['rows'][0]['value']=100
        with self.assertRaises(ValueError):payload(c,'assisted')
    def test_laplace_adjustment_uses_only_supplied_dev_observations(self):
        rows=[{'condition':'blind','forecast':1,'label':'pass'},{'condition':'blind','forecast':1,'label':'fail'}]
        m=probability_map(rows);self.assertEqual(m['blind'][1]['n'],2);self.assertEqual(m['blind'][1]['adjusted_probability'],.5);self.assertEqual(m['assisted'][1]['n'],0)
    def test_no_forecast_does_not_fake_probability(self):
        self.assertEqual(probability_map([{'condition':'blind','forecast':None,'label':'pass'}])['blind'][0]['n'],0)
    def test_cli_pass_fail_unknown_invalid_and_overwrite(self):
        cs=cases()
        with tempfile.TemporaryDirectory() as d:
            d=Path(d)
            for expected,c in [(0,cs[0]),(2,cs[1])]:
                save(d/'task.json',c['task']);save(d/'candidate.json',c['candidate']);out=d/f'{expected}.json'
                cmd=[sys.executable,'-m','aew.ds','--task',str(d/'task.json'),'--candidate',str(d/'candidate.json'),'--out',str(out)]
                r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True);self.assertEqual(r.returncode,expected,r.stderr)
                self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True).returncode,4)
            c=cs[0];c['task']['data']={};c['task']['governance']['data_sha256']=digest({});save(d/'task.json',c['task']);save(d/'candidate.json',c['candidate'])
            cmd=[sys.executable,'-m','aew.ds','--task',str(d/'task.json'),'--candidate',str(d/'candidate.json'),'--out',str(d/'unknown.json')]
            self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True).returncode,3)
            c['candidate']['unexpected']='bad';save(d/'candidate.json',c['candidate']);cmd[-1]=str(d/'invalid.json');self.assertEqual(subprocess.run(cmd,cwd=ROOT,capture_output=True).returncode,4);self.assertFalse((d/'invalid.json').exists())
if __name__=='__main__':unittest.main()
