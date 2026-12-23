import copy,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from aew.schema import ROOT,load,checked,ValidationError
from aew.checks import evaluate
from aew.demo import candidate
from aew.judge import MockJudge,attach_judge,reconcile_judgment
from aew.native_judge import NativeJudge,active_native_models
from aew.rubrics import RUBRICS,DEFAULT_RUBRIC
from scripts.run_followup import create_cases,build_case

class FollowupTests(unittest.TestCase):
    def setUp(self):
        self.ref=load(ROOT/'fixtures/dev_plain.json');self.sub=candidate(self.ref,'stable_fsum')
        self.result=evaluate(self.ref,self.sub)
    def test_false_pass_is_retained_and_flagged(self):
        self.sub['numeric_answer']=999;r=evaluate(self.ref,self.sub)
        out=attach_judge(self.ref,self.sub,r,MockJudge());checked(out,'result')
        self.assertEqual(out['judge']['judgment']['verdict'],'pass')
        self.assertEqual(out['judge']['reconciliation']['status'],'conflict')
        self.assertEqual(out['disposition'],'fail')
    def test_consistent_grade_does_not_change_gate(self):
        j={'verdict':'pass','dimensions':dict(correctness='pass',support='pass',fit='pass')}
        r=reconcile_judgment(j,self.result);self.assertEqual(r['status'],'consistent');self.assertFalse(r['review_required'])
    def test_unknown_oracle_cannot_become_independently_verified(self):
        self.ref['operation']='none';r=evaluate(self.ref,self.sub)
        j={'verdict':'pass','dimensions':dict(correctness='pass',support='pass',fit='pass')}
        self.assertEqual(reconcile_judgment(j,r)['status'],'unresolved');self.assertEqual(r['disposition'],'unknown')
    def test_dimension_conflict_is_flagged(self):
        j={'verdict':'pass','dimensions':dict(correctness='fail',support='pass',fit='pass')}
        self.assertEqual(reconcile_judgment(j,self.result)['status'],'conflict')
    def test_privacy_gate_still_blocks_adapter(self):
        self.sub['text']='Synthetic marker person@example.org';r=evaluate(self.ref,self.sub)
        with patch.object(MockJudge,'judge',side_effect=AssertionError('must never run')):
            self.assertEqual(attach_judge(self.ref,self.sub,r,MockJudge())['judge']['status'],'blocked')
    def test_missing_inventory_blocks_spawn(self):
        a=object.__new__(NativeJudge)
        with patch('aew.native_judge.active_native_models',return_value=None),patch('aew.native_judge.subprocess.Popen',side_effect=AssertionError('must not spawn')):
            with self.assertRaises(ValidationError):a.judge({})
    def test_failed_inventory_is_safe_error(self):
        with patch('aew.native_judge.os.name','nt'),patch('aew.native_judge.subprocess.run',side_effect=subprocess.TimeoutExpired('tasklist',5)):
            with self.assertRaises(ValidationError):active_native_models()
    def test_default_is_explicit_versioned_rubric(self):
        self.assertEqual(DEFAULT_RUBRIC,'strict_numeric_v2');self.assertNotEqual(RUBRICS[DEFAULT_RUBRIC],RUBRICS['baseline_v1'])
    def test_tolerance_equality_is_pass(self):
        c=build_case('boundary','heldout','mean',[0,2,4,6],3.000000001)
        self.assertEqual(c['label'],'pass')
    def test_outside_tolerance_is_fail(self):
        c=build_case('outside','heldout','sum',[1,2,3,4],10.000000002)
        self.assertEqual(c['label'],'fail')
    def test_new_set_is_balanced_and_split_disjoint(self):
        dev,held,probes=create_cases();self.assertEqual(len(held),12)
        self.assertEqual(sum(c['label']=='fail' for c in held),6)
        self.assertFalse({c['id'] for c in dev}&{c['id'] for c in held})
        self.assertTrue(all(c['split']=='development' for c in dev))
    def test_oracles_hidden_in_payloads(self):
        for group in create_cases():
            for c in group:
                self.assertTrue(all(e['id'] not in ['check:correctness','check:reproducibility'] for e in c['payload']['evidence']))
    def test_old_failures_explicitly_promoted(self):
        dev,_,_=create_cases();self.assertEqual({c.get('formerly_heldout') for c in dev if c.get('formerly_heldout')},{'hold_cancel','hold_repeat'})
    def test_new_reference_and_submission_schema(self):
        for group in create_cases():
            for c in group:
                if 'reference' in c:
                    checked(c['reference'],'reference');checked(c['submission'],'submission');checked(c['independent_result'],'result')
    def test_numeric_representation_does_not_invent_precision_requirement(self):
        for answer in [74,74.0]:
            self.assertEqual(build_case('numeric_equivalent','heldout','sum',[7,14,22,31],answer)['label'],'pass')
    def test_signed_zero_and_mean_oracles(self):
        self.assertEqual(build_case('signed_zero','heldout','sum',[-17,8,3,6],0)['label'],'pass')
        self.assertEqual(build_case('signed_mean','heldout','mean',[-8,-3,5,10],1)['label'],'pass')
if __name__=='__main__':unittest.main()
