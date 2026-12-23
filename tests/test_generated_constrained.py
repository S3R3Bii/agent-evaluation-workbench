import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from aew.generated_study_constrained import *
from scripts.run_generated_study_constrained import make_cases
class ConstrainedTests(unittest.TestCase):
 def test_task_schema_has_only_requested_fields(self):
  for kind in CONTRACTS:
   s=solver_generation_schema(kind);self.assertEqual(set(s['properties']['answer']['anyOf'][1]['properties']),set(CONTRACTS[kind][1]));self.assertFalse(s['additionalProperties'])
 def test_schema_file_captured_before_native_launch(self):
  import aew.generated_study_constrained as gs
  with tempfile.TemporaryDirectory() as t:
   r=Path(t)/'llama-cli.exe';m=Path(t)/'model.gguf';r.touch();m.touch();dest=Path(t)/'request';schema=solver_generation_schema('revenue')
   class P:
    returncode=0
    def __init__(self,args,**kw):
     assert '--json-schema-file' in args;assert load(dest/'generation-schema.json')==schema;assert load(dest/'input-receipt.json')['generation_schema_sha256']==sha_bytes((dest/'generation-schema.json').read_bytes());kw['stdout'].write('{}')
    def poll(self):return 0
    def wait(self,**kw):return 0
   with patch.object(gs,'active_native_models',return_value=[]),patch.object(gs,'gpu_snapshot',return_value={'total_mib':16376,'used_mib':1000,'utilization_percent':0}),patch.object(gs.subprocess,'Popen',P):
    raw,trace=ConstrainedNative(r,m).complete({},'same system',1,dest,generation_schema=schema)
   self.assertTrue(trace['input_receipt']['constrained_decoding'])
if __name__=='__main__':unittest.main()
