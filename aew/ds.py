"""Structured, offline data-science checks; candidate code is never executed."""
import argparse,json,math,sys
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
from .schema import load,save,digest,ValidationError,checked
from .checks import PII

FAMILIES=('group_totals','missingness','classification','entity_overlap','weighted_mean','join_cardinality','train_only_scaling','linear_regression','risk_difference','lagged_forecast')

def number(x):
    if type(x) not in (int,float) or abs(x)>1e12 or (type(x) is float and not math.isfinite(x)):raise ValidationError('Finite numeric data within +/-1e12 required')
    return F(str(x))

def oracle(family,data):
    """Exact rational arithmetic until JSON serialization. Raises for insufficient inputs."""
    if family=='group_totals':
        out=defaultdict(F)
        for row in data['rows']:out[row['group']]+=number(row['value'])
        return {'totals':dict(sorted(out.items()))}
    if family=='missingness':
        values=data['values'];n=len(values)
        if not n:raise ValidationError('Empty sample')
        missing=sum(v is None for v in values)
        return {'missing_count':missing,'missing_fraction':F(missing,n),'nonmissing_count':n-missing}
    if family=='classification':
        truth,pred=data['truth'],data['predicted']
        if len(truth)!=len(pred) or not truth or any(type(v) is not int or v not in [0,1] for v in truth+pred):raise ValidationError('Aligned binary labels required')
        counts=Counter(zip(truth,pred));tp,tn,fp,fn=(counts[k] for k in [(1,1),(0,0),(0,1),(1,0)])
        return dict(tp=tp,tn=tn,fp=fp,fn=fn,precision=F(tp,tp+fp) if tp+fp else None,recall=F(tp,tp+fn) if tp+fn else None,f1=F(2*tp,2*tp+fp+fn) if 2*tp+fp+fn else None)
    if family=='entity_overlap':
        overlap=sorted(set(data['train_ids'])&set(data['test_ids']))
        return {'overlap_count':len(overlap),'overlap_ids':overlap,'leakage_detected':bool(overlap)}
    if family=='weighted_mean':
        values,weights=data['values'],data['weights']
        if len(values)!=len(weights) or not values or any(number(w)<0 for w in weights) or sum(map(number,weights))==0:raise ValidationError('Aligned nonnegative weights with positive total required')
        return {'weighted_mean':sum(number(v)*number(w) for v,w in zip(values,weights))/sum(map(number,weights))}
    if family=='join_cardinality':
        l,r=Counter(data['left_keys']),Counter(data['right_keys'])
        return {'inner_rows':sum(n*r[k] for k,n in l.items()),'left_rows':sum(n*max(1,r[k]) for k,n in l.items())}
    if family=='train_only_scaling':
        train=list(map(number,data['train']));test=list(map(number,data['test']));lo,hi=min(train),max(train)
        if lo==hi:raise ValidationError('Zero training range; transformation undefined')
        return {'train_min':lo,'train_max':hi,'transformed_test':[(x-lo)/(hi-lo) for x in test]}
    if family=='linear_regression':
        x,y=list(map(number,data['x'])),list(map(number,data['y']))
        if len(x)!=len(y) or len(x)<2:raise ValidationError('Aligned observations required')
        mx,my=sum(x)/len(x),sum(y)/len(y);xx=sum((v-mx)**2 for v in x);yy=sum((v-my)**2 for v in y)
        if not xx or not yy:raise ValidationError('Nonconstant x and y required for this protocol')
        slope=sum((a-mx)*(b-my) for a,b in zip(x,y))/xx;intercept=my-slope*mx
        return {'slope':slope,'intercept':intercept,'r_squared':1-sum((b-(intercept+slope*a))**2 for a,b in zip(x,y))/yy,'causal_supported':False}
    if family=='risk_difference':
        a,b,c,d=(data[k] for k in ['treated_events','treated_n','control_events','control_n'])
        if any(type(v) is not int for v in [a,b,c,d]) or not 0<=a<=b or not 0<=c<=d or min(b,d)<=0:raise ValidationError('Valid event counts and denominators required')
        diff=F(a,b)-F(c,d)
        return {'risk_difference':diff,'percentage_points':100*diff,'causal_supported':False}
    if family=='lagged_forecast':
        values=list(map(number,data['values']))
        if len(values)<2:raise ValidationError('At least two observations required')
        return {'predictions':values[:-1],'mae':sum(abs(a-b) for a,b in zip(values[1:],values[:-1]))/(len(values)-1)}
    raise ValidationError('Unknown task family')

def serial(value):
    if isinstance(value,F):return float(value)
    if isinstance(value,dict):return {k:serial(v) for k,v in value.items()}
    if isinstance(value,list):return list(map(serial,value))
    return value

def compare(expected,actual,tol=1e-8,path='answer'):
    """Return individual observable findings; no free-prose equivalence is assumed."""
    findings=[]
    if isinstance(expected,dict):
        if not isinstance(actual,dict):return [{'field':path,'status':'fail','reason':'Expected object'}]
        for k in sorted(expected):
            if k not in actual:findings.append({'field':path+'.'+k,'status':'fail','reason':'Required field absent'})
            else:findings.extend(compare(expected[k],actual[k],tol,path+'.'+k))
        for k in sorted(actual.keys()-expected.keys()):findings.append({'field':path+'.'+k,'status':'fail','reason':'Unexpected answer field'})
    elif isinstance(expected,list):
        if not isinstance(actual,list) or len(expected)!=len(actual):return [{'field':path,'status':'fail','reason':'List length/type mismatch'}]
        for i,(a,b) in enumerate(zip(expected,actual)):findings.extend(compare(a,b,tol,f'{path}[{i}]'))
    elif type(expected) in (int,float,F) and type(expected) is not bool:
        good=type(actual) in (int,float) and abs(actual)<=1e12 and (type(actual) is int or math.isfinite(actual)) and abs(number(actual)-F(str(expected)))<=F(str(tol))
        findings.append({'field':path,'status':'pass' if good else 'fail','reason':'Absolute error <= task tolerance' if good else 'Numeric type or absolute error violates task contract'})
    else:
        good=type(actual)==type(expected) and actual==expected
        findings.append({'field':path,'status':'pass' if good else 'fail','reason':'Exact categorical/null comparison'})
    return findings

def validate_task(task):
    checked(task,'ds-task')
    if not isinstance(task,dict) or set(task)!=set(['schema_version','id','family','split','question','data','governance','absolute_tolerance']):raise ValidationError('Unexpected/missing task fields')
    if task['schema_version']!='ds-1.0' or task['family'] not in FAMILIES or task['split'] not in ['development','heldout','diagnostic']:raise ValidationError('Invalid task contract')
    if not isinstance(task['id'],str) or not task['id'] or not isinstance(task['question'],str) or not isinstance(task['data'],dict):raise ValidationError('Invalid task identity/data')
    if type(task['absolute_tolerance']) not in (int,float) or not 0<=task['absolute_tolerance']<=.01:raise ValidationError('Invalid tolerance')
    gov=task['governance']
    if not isinstance(gov,dict) or set(gov)!=set(['classification','permission','source','license','data_sha256']):raise ValidationError('Invalid governance schema')
    if gov['classification'] not in ['synthetic','public','private','unknown'] or gov['permission'] not in ['approved','denied','unknown']:raise ValidationError('Invalid governance values')
    if any(not isinstance(gov[k],str) for k in gov):raise ValidationError('Invalid governance types')
    return task

def evaluate(task,candidate):
    validate_task(task)
    checked(candidate,'ds-candidate')
    if not isinstance(candidate,dict) or set(candidate)!=set(['task_id','answer','text']) or candidate['task_id']!=task['id'] or not isinstance(candidate['text'],str):raise ValidationError('Invalid candidate contract')
    gov=task['governance'];privacy='fail' if gov['classification']=='private' or gov['permission']=='denied' or PII.search(json.dumps({'task':task,'candidate':candidate})) else ('pass' if gov['classification'] in ['synthetic','public'] and gov['permission']=='approved' else 'unknown')
    provenance='fail' if gov['data_sha256']!=digest(task['data']) else ('pass' if gov['source'] and gov['license'] else 'unknown')
    try:
        expected=oracle(task['family'],task['data']);findings=compare(expected,candidate['answer'],task['absolute_tolerance']);correctness='fail' if any(f['status']=='fail' for f in findings) else 'pass';oracle_error=None
    except (KeyError,ValueError,TypeError,ZeroDivisionError) as exc:
        expected=None;findings=[];correctness='unknown';oracle_error=type(exc).__name__
    gates={'answer_contract':correctness,'privacy_access':privacy,'provenance':provenance}
    disposition='fail' if 'fail' in gates.values() else ('unknown' if 'unknown' in gates.values() else 'pass')
    result={'schema_version':'ds-result-1.0','task_id':task['id'],'family':task['family'],'split':task['split'],'gates':gates,'disposition':disposition,'findings':findings,'oracle':serial(expected),'oracle_error':oracle_error,'task_sha256':digest(task),'candidate_sha256':digest(candidate),'scope':'Verifies only explicit structured fields against task oracle; unstructured claims remain unverified. Judge cannot alter these gates.'}
    return checked(result,'ds-result')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--task',type=Path,required=True);p.add_argument('--candidate',type=Path,required=True);p.add_argument('--out',type=Path,required=True);args=p.parse_args()
    try:
        if args.out.exists():raise ValidationError('Output exists; preserve prior evidence')
        result=evaluate(load(args.task),load(args.candidate));save(args.out,result);print(result['disposition']);return {'pass':0,'fail':2,'unknown':3}[result['disposition']]
    except (ValueError,OSError) as exc:print(type(exc).__name__+': '+str(exc),file=sys.stderr);return 4
if __name__=='__main__':raise SystemExit(main())
