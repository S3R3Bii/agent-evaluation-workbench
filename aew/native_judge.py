"""One-shot, offline llama.cpp judge. No server, generated-code execution or downloads."""
import json,os,re,subprocess,tempfile,time
from pathlib import Path
from .schema import ROOT,load,ValidationError
from .judge import validate_judgment
from .rubrics import RUBRICS,DEFAULT_RUBRIC

CREATE_NO_WINDOW=0x08000000 if os.name=='nt' else 0

def gpu_snapshot():
    try:
        r=subprocess.run(['nvidia-smi','--query-gpu=index,memory.total,memory.used,utilization.gpu,power.draw','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5,creationflags=CREATE_NO_WINDOW,check=True)
        fields=r.stdout.strip().splitlines()[0].split(',')
        return dict(zip(['index','total_mib','used_mib','utilization_percent','power_watts'],[float(x.strip()) for x in fields]))
    except (OSError,ValueError,subprocess.SubprocessError,IndexError):return None

def active_native_models():
    if os.name!='nt':return None
    try:
        r=subprocess.run(['tasklist','/fo','csv','/nh'],capture_output=True,text=True,timeout=5,creationflags=CREATE_NO_WINDOW,check=True)
    except (OSError,subprocess.SubprocessError) as exc:
        raise ValidationError('Native workload inventory unavailable; no model launched') from exc
    import csv,io
    return [row[0] for row in csv.reader(io.StringIO(r.stdout)) if row and (row[0].lower().startswith('llama') or row[0].lower().startswith('ollama'))]

def parse_judgment(text,payload):
    # This CLI echoes the single-line JSON input even with no-display-prompt.
    # Remove that complete echo before parsing, so candidate-supplied JSON cannot grade itself.
    if '\n> ' in text:
        text=text.split('\n> ',1)[1]
        if '\n' not in text:raise ValidationError('No generated response after prompt echo')
        text=text.split('\n',1)[1].split('\n[ Prompt:',1)[0].strip()
    text=text.strip()
    if text.startswith('```json') and text.endswith('```'):text=text[7:-3].strip()
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValidationError('Duplicate judgment key')
            result[k]=v
        return result
    value=json.loads(text,object_pairs_hook=pairs)
    return validate_judgment(value,payload)

class NativeJudge:
    mode='local_llamacpp'
    def __init__(self,runtime,model,timeout=60,max_tokens=384,minimum_free_mib=11500,rubric=DEFAULT_RUBRIC,temperature=0,seed=41):
        if type(temperature) not in (int,float) or not 0<=temperature<=0.7 or type(seed) is not int or not 0<=seed<2**31:raise ValidationError('Sampling settings outside bounded policy')
        self.temperature=temperature;self.seed=seed
        if rubric not in RUBRICS:raise ValidationError('Unknown rubric profile')
        self.rubric=rubric
        self.runtime=Path(runtime).resolve();self.model=Path(model).resolve()
        if self.runtime.name.lower()!='llama-cli.exe' or not self.runtime.is_file():raise ValidationError('Existing llama-cli.exe required')
        if self.model.suffix.lower()!='.gguf' or not self.model.is_file():raise ValidationError('Existing local GGUF required')
        if not 1<=timeout<=90 or not 32<=max_tokens<=512:raise ValidationError('Native request bounds exceeded')
        self.timeout=timeout;self.max_tokens=max_tokens;self.minimum_free_mib=minimum_free_mib;self.last_trace=None
    def judge(self,payload):
        self.last_trace=None
        workloads=active_native_models()
        if workloads is None:raise ValidationError('Native workload inventory unavailable; no model launched')
        if workloads:raise ValidationError('Existing native inference workload detected; no second model loaded')
        before=gpu_snapshot()
        if before is None or before['total_mib']-before['used_mib']<self.minimum_free_mib or before['utilization_percent']>30:raise ValidationError('GPU availability/headroom gate unresolved or busy')
        prompt=json.dumps(payload,ensure_ascii=True)
        if len(prompt)>14000:raise ValidationError('Native payload size exceeds fixed context budget')
        with tempfile.TemporaryDirectory(prefix='aew-judge-') as d:
            d=Path(d);(d/'prompt.json').write_text(prompt,encoding='utf-8')
            schema=load(ROOT/'schemas'/'judgment.schema.json');system=RUBRICS[self.rubric]+'\nRequired output JSON schema: '+json.dumps(schema)+'\nKeep the reason under 40 words. /no_think'
            from .schema import digest
            self.system_prompt_hash=digest(system)
            (d/'system.txt').write_text(system,encoding='utf-8')
            args=[str(self.runtime),'--offline','-m',str(self.model),'-ngl','99','-c','4096','-t','8','-n',str(self.max_tokens),'--temp',str(self.temperature),'--seed',str(self.seed),'--reasoning','off','--single-turn','--simple-io','--no-display-prompt','--no-warmup','--color','off','--log-colors','off','--perf','-sysf',str(d/'system.txt'),'-f',str(d/'prompt.json')]
            env=os.environ.copy();env['CUDA_VISIBLE_DEVICES']='0'
            # Clear only inherited runtime option overrides for this child; never edit user settings.
            env={k:v for k,v in env.items() if not k.startswith('LLAMA_ARG_')}
            start=time.perf_counter();samples=[{'elapsed_s':0,'gpu':before}]
            with (d/'stdout.txt').open('w',encoding='utf-8') as stdout,(d/'stderr.txt').open('w',encoding='utf-8') as stderr:
                process=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,cwd=self.runtime.parent,env=env,shell=False,creationflags=CREATE_NO_WINDOW)
                timed_out=False
                try:
                    while process.poll() is None:
                        elapsed=time.perf_counter()-start
                        if elapsed>self.timeout:
                            timed_out=True;process.kill();break
                        snap=gpu_snapshot()
                        if snap:samples.append({'elapsed_s':time.perf_counter()-start,'gpu':snap})
                        time.sleep(.75)
                    process.wait(timeout=10)
                finally:
                    if process.poll() is None:process.kill();process.wait(timeout=10)
            wall=(time.perf_counter()-start)*1000
            out=(d/'stdout.txt').read_text(encoding='utf-8',errors='replace');err=(d/'stderr.txt').read_text(encoding='utf-8',errors='replace')
            # Remove paths from reader-facing trace; complete generated text is retained.
            for raw,replacement in [(str(self.model),self.model.name),(str(self.runtime.parent),'[runtime]'),(str(d),'[temporary]')]:out=out.replace(raw,replacement);err=err.replace(raw,replacement)
            self.last_trace={'mode':self.mode,'runtime_ms':wall,'returncode':process.returncode,'timed_out':timed_out,'stdout':out,'stderr':err,'gpu_samples':samples,'model_file':self.model.name,'settings':{'context_tokens':4096,'maximum_output_tokens':self.max_tokens,'temperature':self.temperature,'seed':self.seed,'offline':True,'single_turn':True,'tools':False,'listener':False,'generation_grammar':False,'rubric':self.rubric,'output_validation':'strict post-generation schema and evidence IDs'},'actual_external_usd':0,'total_resource_cost_usd':None,'input_tokens':None,'output_tokens':None}
            rates=re.search(r'Prompt: ([0-9.]+) t/s \| Generation: ([0-9.]+) t/s',out)
            self.last_trace['reported_rates_tps']={'prompt':float(rates[1]),'generation':float(rates[2])} if rates else None
            self.last_trace['system_prompt_hash']=self.system_prompt_hash
            self.usage={'runtime_ms':wall,'input_tokens':None,'output_tokens':None,'actual_external_usd':0,'gpu_peak_total_mib':max(x['gpu']['used_mib'] for x in samples),'gpu_baseline_total_mib':before['used_mib'],'gpu_resource_scope':'Total-device samples; includes other desktop workloads; not process-exclusive'}
            if timed_out:raise ValidationError('Native judge hit wall-time limit; output retained')
            if process.returncode!=0:raise ValidationError('Native runtime failed; output retained')
            return parse_judgment(out,payload)
