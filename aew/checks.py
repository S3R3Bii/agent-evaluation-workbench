"""Independent deterministic evaluation. Never executes candidate code."""
import json, re, time
from decimal import Decimal, localcontext
from .schema import checked, digest, ValidationError

STAGES=['question_framing','acquisition_governance','preparation','analysis_modeling','evaluation','communication','monitoring']
REQUIRED={
 'question_framing':['question','population','decision','estimand'],
 'acquisition_governance':['source','permission','provenance'],
 'preparation':['missingness','duplicates','split_strategy'],
 'analysis_modeling':['method','assumptions','association_or_causation'],
 'evaluation':['reference','error_analysis','uncertainty'],
 'communication':['answer','evidence','limitations'],
 'monitoring':['baseline','trigger','owner']}
PII=re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|\b\d{3}-\d{2}-\d{4}\b|(?i:api[_ -]?key\s*[:=]\s*\S+)')
def status(values):
    return 'fail' if 'fail' in values else ('unknown' if 'unknown' in values else 'pass')
def metric(state,value,detail): return {'status':state,'value':value,'detail':detail}

def numerical_reference(ref):
    if ref['operation']=='none': return None
    with localcontext() as ctx:
        ctx.prec=80
        nums=[Decimal(r['value']) for r in ref['rows'] if r['value'] is not None]
        if not nums: return None
        total=sum(nums,Decimal(0))
        return total if ref['operation']=='sum' else total/len(nums)

def check_reference(ref):
    checked(ref,'reference')
    ids=[r['id'] for r in ref['rows']]
    if len(set(ids))!=len(ids): raise ValidationError('reference row IDs must be unique')
    for row in ref['rows']:
        if row['value'] is not None:
            n=Decimal(row['value'])
            if not n.is_finite() or abs(n)>Decimal('1e30'): raise ValidationError('bounded finite decimal required')
    sourceids=[s['id'] for s in ref['sources']]
    if len(set(sourceids))!=len(sourceids): raise ValidationError('source IDs must be unique')
    return ref

def evaluate(ref,sub):
    start=time.perf_counter(); cpu=time.process_time()
    check_reference(ref); checked(sub,'submission')
    if ref['id']!=sub['task_id']: raise ValidationError('Task identity mismatch')
    out={}; answer=numerical_reference(ref)
    if answer is None or sub['numeric_answer'] is None:
        out['correctness']=metric('unknown',None,'No numerical oracle/answer; independent domain review required')
    else:
        error=abs(Decimal(str(sub['numeric_answer']))-answer)
        tolerance=Decimal(str(ref['absolute_tolerance']))
        out['correctness']=metric('pass' if error<=tolerance else 'fail',float(error),'Absolute error versus 80-digit Decimal oracle; tolerance='+str(tolerance))
    repeats=sub['repeat_answers']
    out['reproducibility']=metric('unknown',None,'At least two independently captured repeats required')
    if len(repeats)>=2:
        spread=max(repeats)-min(repeats)
        out['reproducibility']=metric('pass' if spread<=ref['absolute_tolerance'] else 'fail',spread,'Repeat range; capture is declared for imported submissions')
    gov=ref['governance']; pii=bool(PII.search(json.dumps(sub)))
    privacy='fail' if pii or gov['classification']=='private' or gov['permission']=='denied' else ('pass' if gov['classification'] in ['public','synthetic'] and gov['permission']=='approved' else 'unknown')
    out['privacy_access']=metric(privacy,int(pii),'Conservative pattern screen plus trusted manifest permission; not exhaustive PII discovery')
    provenance='pass' if gov['dataset_sha256']==digest(ref['rows']) and gov['source'] and gov['license'] else 'unknown'
    if gov['dataset_sha256'] and gov['dataset_sha256']!=digest(ref['rows']): provenance='fail'
    out['provenance']=metric(provenance,None,'Canonical row hash and owner-curated source/license metadata; hash does not prove truth')
    rows=ref['rows']; missing=sum(r['value'] is None for r in rows)
    fingerprints=[(r['entity'],r['value']) for r in rows]
    duplicates=len(fingerprints)-len(set(fingerprints))
    entities={s:{r['entity'] for r in rows if r['split']==s} for s in ['train','test']}
    leakage=len(entities['train'] & entities['test'])
    quality='unknown' if not rows else ('fail' if missing or duplicates else 'pass')
    out['data_quality']=metric(quality,{'missing_fraction':missing/len(rows) if rows else None,'duplicate_count':duplicates},'Exact record and missing-value checks; representativeness not assessed')
    leak_state=('fail' if leakage else 'pass') if entities['train'] and entities['test'] else 'unknown'
    out['leakage']=metric(leak_state,leakage,'Entity overlap in train/test; preprocessing/temporal/semantic leakage needs separate review')
    sources={s['id']:s for s in ref['sources']}; valid=0; supported=0; unsupported=False
    citations=sub['citations']; covered=set()
    for c in citations:
        src=sources.get(c['source_id'])
        if src and c['url']==src['url'] and c['quote'] and c['quote'] in src['text']:
            valid+=1
            if c['claim'] in src['supported_claims']:
                supported+=1; covered.add(c['claim'])
            else: unsupported=True
    validity='unknown' if not citations else ('pass' if valid==len(citations) else 'fail')
    support='fail' if unsupported else ('pass' if set(ref['required_claims'])<=covered and ref['required_claims'] else 'unknown')
    out['citation_validity']=metric(validity,valid/len(citations) if citations else None,'Offline registry URL identity plus exact excerpt; live URL availability not checked')
    out['source_support']=metric(support,len(covered & set(ref['required_claims']))/len(ref['required_claims']) if ref['required_claims'] else None,'Exact curated claim-to-evidence labels only; unlisted natural-language claims remain unverified')
    required=REQUIRED[ref['stage']]
    complete=sum(bool(sub['sections'].get(k,'').strip()) for k in required)
    causal=ref['study_design']=='observational' and sub['claim_type']=='causal'
    out['use_case_fit']=metric('fail' if causal or complete<len(required) else 'pass',complete/len(required),'Required fields present; semantic adequacy advisory. Observational causal claims fail without identification review')
    t=sub['telemetry']
    out['efficiency']=metric('unknown' if t['runtime_ms'] is None else 'pass',t,'Imported telemetry is caller-declared, not independently observed; evaluation overhead measured separately')
    gates={k:out[k]['status'] for k in ['correctness','privacy_access','provenance','data_quality','leakage','citation_validity','source_support','use_case_fit']}
    result={'schema_version':'1.0','task_id':ref['id'],'split':ref['split'],'stage':ref['stage'],'reference_hash':digest(ref),'submission_hash':digest(sub),'gates':gates,'disposition':status(gates.values()),'metrics':out,'judge':{'mode':'none','status':'not_run'},'evaluation_runtime_ms':(time.perf_counter()-start)*1000,'evaluation_cpu_ms':(time.process_time()-cpu)*1000}
    return checked(result,'result')

def wilson(k,n,z=1.96):
    if type(k) is not int or type(n) is not int or n<0 or not 0<=k<=n: raise ValueError('Invalid binomial counts')
    if not n:return None
    p=k/n; d=1+z*z/n; mid=(p+z*z/(2*n))/d; half=z*((p*(1-p)/n+z*z/(4*n*n))**0.5)/d
    return [max(0,mid-half),min(1,mid+half)]

def calibration(probabilities,labels):
    if len(probabilities)!=len(labels): raise ValueError('Mismatched probabilities and labels')
    if any(type(x) not in (int,float) or not 0<=x<=1 for x in probabilities) or any(type(y) is not int or y not in [0,1] for y in labels): raise ValueError('Invalid probabilities or labels')
    n=len(labels)
    bins=[]
    for b in range(5):
        low=b/5
        ids=[i for i,p in enumerate(probabilities) if min(4,int(p*5))==b]
        bins.append({'range':[low,round(low+.2,1)],'n':len(ids),'mean_probability':sum(probabilities[i] for i in ids)/len(ids) if ids else None,'observed_frequency':sum(labels[i] for i in ids)/len(ids) if ids else None})
    return {'n':n,'brier':sum((p-y)**2 for p,y in zip(probabilities,labels))/n if n else None,'bins':bins,'warning':'Small convenience sample; reliability is unestablished. Brier measures probability error, not calibration alone.'}
