"""Typed semantic payloads for blinded, finite data-science audits. Never executes candidate code."""
import copy,json,math,statistics
from fractions import Fraction as F
from .schema import ValidationError,digest
from .checks import PII
from .ds import compare,serial

CONTRACTS={
 'revenue':('Reconcile a synthetic payment ledger. Include only settled USD sales and refunds; subtract refund amounts and exclude voids, other currencies and unsettled rows. Return net_usd, included_rows, excluded_rows.',('net_usd','included_rows','excluded_rows')),
 'retention':('Report next-month retention among the eligible signup cohort. Each anonymous row is one distinct account. Include only eligible accounts in the denominator and count returned only among eligible accounts. Return cohort_n, retained_n, retention_rate.',('cohort_n','retained_n','retention_rate')),
 'brier':('Audit binary risk predictions on the supplied labeled holdout observations. Brier score is mean((score-outcome)^2). Return n, brier, event_rate. Observed outcomes are task inputs, not evaluator truth labels.',('n','brier','event_rate')),
 'contingency':('For the supplied 2 by 2 observed count table, compute Pearson chi-square without continuity correction, expected counts from row/column marginals, and degrees of freedom. This observational association does not establish causality. Return chi_square, degrees_of_freedom, expected_counts, causal_supported.',('chi_square','degrees_of_freedom','expected_counts','causal_supported')),
 'robust_monitoring':('For these synthetic response times, compute median and raw median absolute deviation (MAD; no 1.4826 scaling). Count values with absolute deviation strictly greater than 3*MAD. Return median, mad, outlier_count.',('median','mad','outlier_count')),
 'regression_holdout':('Evaluate the already fitted regression predictions on held-out observations. Return mae, rmse and r_squared using the actual holdout mean as the R-squared baseline. Do not fit a model to the test observations.',('mae','rmse','r_squared')),
}

def keys(obj,expected):
 if not isinstance(obj,dict) or set(obj)!=set(expected):raise ValidationError('Unexpected or missing semantic fields')

def num(v):
 if type(v) not in (int,float) or abs(v)>1e9 or not math.isfinite(v):raise ValidationError('Bounded finite number required')
 return F(str(v))

def canonical(value):return json.loads(json.dumps(value,sort_keys=True,allow_nan=False))

def semantic_data(kind,data):
 """Reject nested metadata; normalize only order that the task contract declares irrelevant."""
 if kind not in CONTRACTS:raise ValidationError('Unsupported fixed task contract')
 if kind=='contingency':
  keys(data,['table']);table=data['table']
  if not isinstance(table,list) or len(table)!=2 or any(not isinstance(r,list) or len(r)!=2 for r in table):raise ValidationError('2x2 table required')
  if any(type(v) is not int or v<0 or v>10**6 for r in table for v in r):raise ValidationError('Nonnegative bounded counts required')
  if not all(sum(r)>0 for r in table) or not all(sum(r[j] for r in table)>0 for j in range(2)):raise ValidationError('Positive marginals required')
  return canonical(data)
 field='values' if kind=='robust_monitoring' else 'rows';keys(data,[field]);rows=data[field]
 if not isinstance(rows,list) or not 1<=len(rows)<=100:raise ValidationError('One to 100 observations required')
 for r in rows:
  if kind=='revenue':
   keys(r,['amount','currency','kind','settled']);num(r['amount'])
   if r['amount']<0 or r['currency'] not in ['USD','EUR'] or r['kind'] not in ['sale','refund','void'] or type(r['settled']) is not bool:raise ValidationError('Invalid transaction semantics')
  elif kind=='retention':
   keys(r,['eligible','returned'])
   if any(type(v) is not bool for v in r.values()):raise ValidationError('Boolean cohort flags required')
  elif kind=='brier':
   keys(r,['outcome','score']);num(r['score'])
   if type(r['outcome']) is not int or r['outcome'] not in [0,1] or not 0<=r['score']<=1:raise ValidationError('Binary outcomes and unit probabilities required')
  elif kind=='regression_holdout':keys(r,['actual','prediction']);num(r['actual']);num(r['prediction'])
  else:num(r)
 # No incidental row or object-key ordering reaches the model.
 return canonical({field:sorted(copy.deepcopy(rows),key=lambda x:json.dumps(x,sort_keys=True,allow_nan=False))})

def answer_data(kind,answer):
 keys(answer,CONTRACTS[kind][1])
 def visit(v):
  if isinstance(v,list):
   if len(v)>100:raise ValidationError('Oversize answer')
   for x in v:visit(x)
  elif type(v) is bool:pass
  else:num(v)
 for v in answer.values():visit(v)
 return canonical(answer)

def oracle(kind,data):
 d=semantic_data(kind,data)
 if kind=='revenue':
  eligible=[r for r in d['rows'] if r['settled'] and r['currency']=='USD' and r['kind']!='void'];signed=[num(r['amount'])*(1 if r['kind']=='sale' else -1) for r in eligible]
  return serial(dict(net_usd=sum(signed,F()),included_rows=len(eligible),excluded_rows=len(d['rows'])-len(eligible)))
 if kind=='retention':
  rows=[r for r in d['rows'] if r['eligible']];n=len(rows);yes=sum(r['returned'] for r in rows)
  if not n:raise ValidationError('Empty eligible cohort')
  return dict(cohort_n=n,retained_n=yes,retention_rate=float(F(yes,n)))
 if kind=='brier':
  rows=d['rows'];n=len(rows)
  return serial(dict(n=n,brier=sum((num(r['score'])-r['outcome'])**2 for r in rows)/n,event_rate=F(sum(r['outcome'] for r in rows),n)))
 if kind=='contingency':
  t=d['table'];n=sum(map(sum,t));expected=[[F(sum(t[i])*sum(r[j] for r in t),n) for j in range(2)] for i in range(2)]
  return serial(dict(chi_square=sum((t[i][j]-expected[i][j])**2/expected[i][j] for i in range(2) for j in range(2)),degrees_of_freedom=1,expected_counts=expected,causal_supported=False))
 if kind=='robust_monitoring':
  values=list(map(num,d['values']));m=statistics.median(values);mad=statistics.median([abs(x-m) for x in values])
  return serial(dict(median=m,mad=mad,outlier_count=sum(abs(x-m)>3*mad for x in values)))
 rows=d['rows'];actual=[num(r['actual']) for r in rows];err=[num(r['actual'])-num(r['prediction']) for r in rows];n=len(rows);sse=sum(x*x for x in err);mean=sum(actual)/n;sst=sum((x-mean)**2 for x in actual)
 if not sst:raise ValidationError('Constant actual targets; R-squared contract undefined')
 return serial(dict(mae=sum(map(abs,err))/n,rmse=math.sqrt(float(sse/n)),r_squared=1-sse/sst))

def intermediates(kind,data):
 """Arithmetic assistance only. Never exposes checker verdicts, gold candidates or truth labels."""
 d=semantic_data(kind,data)
 if kind=='revenue':return {'eligible_signed_amounts':[r['amount']*(1 if r['kind']=='sale' else -1) for r in d['rows'] if r['settled'] and r['currency']=='USD' and r['kind']!='void']}
 if kind=='retention':return {'eligible_return_indicators':[int(r['returned']) for r in d['rows'] if r['eligible']]}
 if kind=='brier':return {'squared_errors':[float((num(r['score'])-r['outcome'])**2) for r in d['rows']]}
 if kind=='contingency':return {'row_totals':list(map(sum,d['table'])),'column_totals':[sum(r[j] for r in d['table']) for j in range(2)]}
 if kind=='robust_monitoring':
  m=statistics.median(d['values']);return {'absolute_deviations_from_median':[abs(x-m) for x in d['values']]}
 return {'residuals':[r['actual']-r['prediction'] for r in d['rows']],'actual_sum':sum(r['actual'] for r in d['rows'])}

def prepare(case):
 t=case['task'];kind=t['kind'];g=t['governance']
 if g.get('classification')!='synthetic' or g.get('permission')!='approved':raise ValidationError('Approved synthetic inputs required')
 if g.get('data_sha256')!=digest(t['data']):raise ValidationError('Source integrity mismatch')
 data=semantic_data(kind,t['data']);answer=answer_data(kind,case['candidate']['answer'])
 if PII.search(json.dumps([data,answer])):raise ValidationError('Semantic payload privacy screen')
 return kind,data,answer

def evaluate(case):
 kind,data,answer=prepare(case)
 try:expected=oracle(kind,data);findings=compare(expected,answer,1e-8);state='fail' if any(x['status']=='fail' for x in findings) else 'pass'
 except (ValueError,ZeroDivisionError):expected=None;findings=[];state='unknown'
 return {'disposition':state,'gates':{'correctness':state,'privacy_access':'pass','provenance':'pass'},'oracle':expected,'findings':findings,'scope':'Supported structured fields only; no prose assessment or authority certification'}

def build_payload(case,condition='reference_free'):
 if condition not in ['reference_free','arithmetic_assisted']:raise ValidationError('Unknown comparison condition')
 kind,data,answer=prepare(case);question,fields=CONTRACTS[kind]
 evidence=[{'id':'source:data','text':json.dumps(data,sort_keys=True)}, {'id':'source:contract','text':json.dumps({'absolute_tolerance':1e-8,'required_fields':sorted(fields),'origin':'Approved synthetic observations'},sort_keys=True)}]
 if condition=='arithmetic_assisted':evidence.append({'id':'source:arithmetic','text':json.dumps(intermediates(kind,data),sort_keys=True)})
 return canonical({'question':question,'stage':'evaluation','candidate':{'answer':answer},'evidence':evidence})

def wire(case,condition='reference_free'):return json.dumps(build_payload(case,condition),ensure_ascii=True)
