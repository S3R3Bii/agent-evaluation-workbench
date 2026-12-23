"""One format-only amendment: task-specific constrained decoding, same sampling and rubric."""
from .generated_study import *

def solver_generation_schema(kind):
 props={}
 for field in CONTRACTS[kind][1]:
  if field=="causal_supported":props[field]={"type":"boolean"}
  elif field=="expected_counts":props[field]={"type":"array","minItems":2,"maxItems":2,"items":{"type":"array","minItems":2,"maxItems":2,"items":{"type":"number"}}}
  else:props[field]={"type":"number"}
 return {"type":"object","additionalProperties":False,"required":["status","answer","reason"],"properties":{"status":{"enum":["answered","abstain"]},"answer":{"anyOf":[{"type":"null"},{"type":"object","additionalProperties":False,"required":list(props),"properties":props}]},"reason":{"type":"string"}}}

class CompatibleNative(CapturedNative):
 """Fresh native process; captures submitted bytes before launch, with --no-escape."""
 def __init__(self,runtime,model):
  self.runtime=Path(runtime).resolve();self.model=Path(model).resolve()
  if self.runtime.name.lower()!='llama-cli.exe' or not self.runtime.is_file() or self.model.suffix.lower()!='.gguf' or not self.model.is_file():raise ValidationError('Existing native runtime and GGUF required')
 def complete(self,payload,system,seed,dest,timeout=45,generation_schema=None):
  start=time.perf_counter();dest=Path(dest)
  if dest.exists():raise ValidationError('Preserve existing request evidence')
  if not 1<=timeout<=45:raise ValidationError('Time bound invalid')
  if active_native_models()!=[]:raise ValidationError('Competing/unknown native model workload; no launch')
  before=gpu_snapshot()
  if before is None or before['total_mib']-before['used_mib']<11500 or before['utilization_percent']>30:raise ValidationError('GPU headroom/busy gate; no launch')
  prompt=json.dumps(payload,sort_keys=True,ensure_ascii=True,allow_nan=False)
  if len(prompt)>14000 or len(system)>10000:raise ValidationError('Context size gate')
  dest.mkdir(parents=True)
  (dest/'prompt.json').write_bytes(prompt.encode('utf-8'));(dest/'system.txt').write_bytes(system.encode('utf-8'))
  receipt={'prompt_sha256':sha_bytes((dest/'prompt.json').read_bytes()),'system_sha256':sha_bytes((dest/'system.txt').read_bytes()),'capture':'Exact UTF-8 files submitted before process launch; --no-escape; not an internal tokenizer trace','seed':seed,'temperature':.2,'maximum_output_tokens':512,'context_tokens':4096,'cpu_threads':8,'offline':True,'tools':False,'listener':False}
  if generation_schema is not None:
   save_json(dest/'generation-schema.json',generation_schema);receipt['generation_schema_sha256']=sha_bytes((dest/'generation-schema.json').read_bytes())
  receipt['constrained_decoding']=generation_schema is not None
  receipt['compatibility_args']=['--no-jinja','--chat-template','chatml','--skip-chat-parsing']
  save_json(dest/'input-receipt.json',receipt)
  args=[str(self.runtime),'--offline','-m',str(self.model),'-ngl','99','-c','4096','-t','8','-n','512','--temp','0.2','--seed',str(seed),'--reasoning','off','--single-turn','--simple-io','--no-display-prompt','--no-warmup','--no-escape','--color','off','--log-colors','off','--perf','-sysf',str((dest/'system.txt').resolve()),'-f',str((dest/'prompt.json').resolve())]
  args+=['--no-jinja','--chat-template','chatml','--skip-chat-parsing']
  if generation_schema is not None:args+=['--json-schema-file',str((dest/'generation-schema.json').resolve())]
  env={k:v for k,v in os.environ.items() if not k.startswith('LLAMA_ARG_')};env['CUDA_VISIBLE_DEVICES']='0'
  samples=[{'elapsed_s':time.perf_counter()-start,'gpu':before}];timed_out=False
  with (dest/'stdout.txt').open('w',encoding='utf-8') as out,(dest/'stderr.txt').open('w',encoding='utf-8') as err:
   proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=out,stderr=err,cwd=self.runtime.parent,env=env,shell=False,creationflags=CREATE_NO_WINDOW)
   try:
    while proc.poll() is None:
     if time.perf_counter()-start>timeout:timed_out=True;proc.kill();break
     snap=gpu_snapshot()
     if snap:samples.append({'elapsed_s':time.perf_counter()-start,'gpu':snap})
     time.sleep(.3)
    proc.wait(timeout=10)
   finally:
    if proc.poll() is None:proc.kill();proc.wait(timeout=10)
  elapsed=time.perf_counter()-start
  for name in ['stdout.txt','stderr.txt']:
   raw=(dest/name).read_text(encoding='utf-8',errors='replace')
   for path,replacement in [(str(self.model),self.model.name),(str(self.runtime.parent),'[runtime]'),(str(dest.resolve()),'[request]')]:raw=raw.replace(path,replacement)
   (dest/name).write_bytes(raw.encode('utf-8'))
  trace={'request_seconds':elapsed,'returncode':proc.returncode,'timed_out':timed_out,'actual_external_usd':0,'total_resource_cost_usd':None,'input_tokens':None,'output_tokens':None,'gpu_samples':samples,'resource_scope':'Total-device samples include desktop/UI workloads, not process-exclusive','input_receipt':receipt}
  save_json(dest/'trace.json',trace)
  if timed_out or proc.returncode:raise ValidationError('Native timeout/failure; raw evidence retained')
  return (dest/'stdout.txt').read_text(encoding='utf-8'),trace
