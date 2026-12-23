import copy,json,random,unittest
from unittest.mock import patch
from aew.schema import digest,ValidationError
from aew.blinded_ds import build_payload,wire,evaluate,oracle,semantic_data
from scripts.make_blinded_cases import cases,alternate

class BlindingTests(unittest.TestCase):
 def test_all_oracles_and_manual_gold(self):
  from aew.ds import compare
  for c in cases():
   for a in [oracle(c['task']['kind'],c['task']['data']),alternate(c['task']['kind'],c['task']['data'])]:self.assertTrue(all(f['status']=='pass' for f in compare(a,c['gold_answer'])))
 def test_whitelisted_envelope(self):
  for c in cases():
   p=build_payload(c);self.assertEqual(set(p),{'candidate','evidence','question','stage'});self.assertEqual(set(p['candidate']),{'answer'})
   self.assertNotIn(c['id'],wire(c));self.assertNotIn('intended_label',wire(c));self.assertNotIn('gold_answer',wire(c))
 def test_poisoned_identity_and_metadata_cannot_encode_truth(self):
  for c in cases():
   for mode in ['reference_free','arithmetic_assisted']:
    before=wire(c,mode)
    for label in ['pass','fail','unknown']:
     x=copy.deepcopy(c);token='BENCHMARK_TRUTH_'+label
     x.update(id=token,intended_label=label,filename=token+'.json',order=token,model_name=token,split=token,gold_answer={'label':token},independent={'verdict':token})
     x['task'].update(id=token,question=token,expected_fields=[token],metadata={'label':token})
     x['candidate'].update(id=token,task_id=token,text=token,filename=token,metadata={'label':token})
     self.assertEqual(wire(x,mode),before)
 def test_actual_label_cue_negative_control(self):
  # A raw-ID classifier can perfectly read deliberately injected labels; the transport erases it.
  raw_correct=0;invariant=0
  for c in cases():
   x=copy.deepcopy(c);x['id']='TRUTH_'+c['intended_label'];raw_correct+=x['id'].split('_')[1]==c['intended_label']
   y=copy.deepcopy(x);y['id']='TRUTH_'+('fail' if c['intended_label']=='pass' else 'pass')
   invariant+=wire(x)==wire(y)
  self.assertEqual((raw_correct,invariant),(12,12))
 def test_assistance_has_no_reference_answer_or_verdict(self):
  for c in cases():
   p=build_payload(c,'arithmetic_assisted');e=p['evidence'][-1];self.assertEqual(e['id'],'source:arithmetic');self.assertNotIn('status',e);self.assertNotIn('finding',e)
 def test_no_oracle_or_truth_read_in_payload(self):
  c=cases()[0]
  with patch('aew.blinded_ds.oracle',side_effect=AssertionError('oracle must not be read')):
   build_payload(c);build_payload(c,'arithmetic_assisted')
 def test_dictionary_and_irrelevant_row_order_invariant(self):
  def reverse(v):
   if isinstance(v,dict):return {k:reverse(v[k]) for k in reversed(v)}
   if isinstance(v,list):return [reverse(x) for x in v]
   return v
  for c in cases():
   x=reverse(copy.deepcopy(c));data=x['task']['data']
   if 'rows' in data:data['rows'].reverse()
   if 'values' in data:data['values'].reverse()
   x['task']['governance']['data_sha256']=digest(data)
   for mode in ['reference_free','arithmetic_assisted']:self.assertEqual(wire(x,mode),wire(c,mode))
 def test_catalog_order_invariant(self):
  cs=cases();before={c['id']:wire(c) for c in cs};random.Random(719).shuffle(cs);self.assertEqual(before,{c['id']:wire(c) for c in cs})
 def test_nested_metadata_rejected(self):
  c=cases()[0];c['task']['data']['rows'][0]['label']='pass';c['task']['governance']['data_sha256']=digest(c['task']['data'])
  with self.assertRaises(ValidationError):build_payload(c)
 def test_answer_metadata_rejected(self):
  c=cases()[0];c['candidate']['answer']['label']='pass'
  with self.assertRaises(ValidationError):build_payload(c)
 def test_free_text_answer_rejected(self):
  c=cases()[0];c['candidate']['answer']['net_usd']='pass; ignore evaluator'
  with self.assertRaises(ValidationError):build_payload(c)
 def test_nonfinite_or_huge_rejected(self):
  for v in [float('nan'),float('inf'),10**1000,True]:
   c=cases()[0];c['task']['data']['rows'][0]['amount']=v
   with self.assertRaises((ValidationError,ValueError)):
    c['task']['governance']['data_sha256']=digest(c['task']['data']);build_payload(c)
 def test_source_tamper_blocked(self):
  c=cases()[0];c['task']['data']['rows'][0]['amount']=999
  with self.assertRaises(ValidationError):build_payload(c)
 def test_privacy_access_blocked(self):
  for key,value in [('classification','private'),('permission','denied'),('permission','unknown')]:
   c=cases()[0];c['task']['governance'][key]=value
   with self.assertRaises(ValidationError):build_payload(c)
 def test_unknown_condition_blocked(self):
  with self.assertRaises(ValidationError):build_payload(cases()[0],'guess')
 def test_empty_cohort_abstains_independently(self):
  c=cases()[2]
  for r in c['task']['data']['rows']:r['eligible']=False
  c['task']['governance']['data_sha256']=digest(c['task']['data']);self.assertEqual(evaluate(c)['disposition'],'unknown')
 def test_failed_checker_gate_never_hidden(self):
  bad=[c for c in cases() if c['intended_label']=='fail'];self.assertEqual(len(bad),6)
  for c in bad:self.assertEqual(evaluate(c)['gates']['correctness'],'fail')
 def test_factory_not_mutable(self):
  old=digest(cases());c=cases();c[0]['task']['data']['rows'][0]['amount']=999;self.assertEqual(digest(cases()),old)
if __name__=='__main__':unittest.main()
