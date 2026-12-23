"""Post-run transport boundary check; simulated process only, never real inference."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from aew.blinded_ds import build_payload,wire
from aew.native_judge import NativeJudge
from aew.rubrics import RUBRICS
from scripts.make_blinded_cases import cases

class BlindedTransportTests(unittest.TestCase):
 def test_exact_requested_bytes_at_native_process_boundary(self):
  gpu={'total_mib':24000,'used_mib':0,'utilization_percent':0};captured=[]
  class Done:
   returncode=0
   def poll(self):return 0
   def wait(self,timeout=None):return 0
  def fake_process(args,**kwargs):
   captured.append(Path(args[args.index('-f')+1]).read_bytes())
   kwargs['stdout'].write(json.dumps({'verdict':'unknown','probability_correct':None,'dimensions':{'correctness':'unknown','support':'unknown','fit':'unknown'},'evidence_ids':[],'reason':'Simulated transport fixture; no grade.','abstention_reason':'No real inference in this test.'}));kwargs['stdout'].flush();return Done()
  with tempfile.TemporaryDirectory() as td:
   td=Path(td);runtime=td/'llama-cli.exe';model=td/'fixture.gguf';runtime.touch();model.touch();RUBRICS['transport_fixture']='Simulated transport boundary test.'
   try:
    with patch('aew.native_judge.active_native_models',return_value=[]),patch('aew.native_judge.gpu_snapshot',return_value=gpu),patch('aew.native_judge.subprocess.Popen',side_effect=fake_process):
     for c in cases():
      for mode in ['reference_free','arithmetic_assisted']:
       adapter=NativeJudge(runtime,model,rubric='transport_fixture',temperature=0,seed=72943);j=adapter.judge(build_payload(c,mode));self.assertEqual(j['verdict'],'unknown');self.assertEqual(captured[-1],wire(c,mode).encode('utf-8'));self.assertNotIn(c['id'].encode(),captured[-1])
    self.assertEqual(len(captured),24)
   finally:del RUBRICS['transport_fixture']
if __name__=='__main__':unittest.main()
