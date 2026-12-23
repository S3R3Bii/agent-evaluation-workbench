import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from aew.generated_study_compatible import *
class CompatibleTests(unittest.TestCase):
 def test_flags_and_schema_capture(self):
  import aew.generated_study_compatible as gs
  with tempfile.TemporaryDirectory() as t:
   r=Path(t)/'llama-cli.exe';m=Path(t)/'model.gguf';r.touch();m.touch();dest=Path(t)/'request'
   class P:
    returncode=0
    def __init__(self,args,**kw):
     assert all(x in args for x in ['--no-jinja','--chat-template','chatml','--skip-chat-parsing','--no-escape','--json-schema-file']);assert load(dest/'input-receipt.json')['compatibility_args']==['--no-jinja','--chat-template','chatml','--skip-chat-parsing'];kw['stdout'].write('{}')
    def poll(self):return 0
    def wait(self,**kw):return 0
   with patch.object(gs,'active_native_models',return_value=[]),patch.object(gs,'gpu_snapshot',return_value={'total_mib':16376,'used_mib':1000,'utilization_percent':0}),patch.object(gs.subprocess,'Popen',P):CompatibleNative(r,m).complete({},'system',1,dest,generation_schema=solver_generation_schema('retention'))
if __name__=='__main__':unittest.main()
