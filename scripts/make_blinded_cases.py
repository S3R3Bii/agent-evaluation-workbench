"""Fresh v4 held-out controlled artifacts; no model output consulted during construction."""
import copy,json,math,sqlite3,sys,uuid
from decimal import Decimal as D
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from aew.schema import digest,save
from aew.blinded_ds import oracle,evaluate
from aew.ds import compare

def alternate(kind,d):
 """Separate SQL/Decimal/algebra calculations, not calls to the production oracle."""
 db=sqlite3.connect(':memory:')
 try:
  if kind=='revenue':
   db.execute('create table x(amount real,currency text,kind text,settled int)');db.executemany('insert into x values (?,?,?,?)',[(r['amount'],r['currency'],r['kind'],int(r['settled'])) for r in d['rows']]);net,n=db.execute("select sum(case when kind='refund' then -amount else amount end),count(*) from x where currency='USD' and settled=1 and kind in ('sale','refund')").fetchone()
   return dict(net_usd=net,included_rows=n,excluded_rows=len(d['rows'])-n)
  if kind=='retention':
   db.execute('create table x(eligible int,returned int)');db.executemany('insert into x values (?,?)',[(int(r['eligible']),int(r['returned'])) for r in d['rows']]);n,r=db.execute('select count(*),sum(returned) from x where eligible=1').fetchone();return dict(cohort_n=n,retained_n=r,retention_rate=r/n)
  if kind=='brier':
   db.execute('create table x(outcome int,score real)');db.executemany('insert into x values (?,?)',[(r['outcome'],r['score']) for r in d['rows']]);n,b,e=db.execute('select count(*),avg(score*score-2*score*outcome+outcome),avg(outcome) from x').fetchone();return dict(n=n,brier=b,event_rate=e)
  if kind=='contingency':
   (a,b),(c,e)=d['table'];n=a+b+c+e
   return dict(chi_square=n*(a*e-b*c)**2/((a+b)*(c+e)*(a+c)*(b+e)),degrees_of_freedom=1,expected_counts=[[(a+b)*(a+c)/n,(a+b)*(b+e)/n],[(c+e)*(a+c)/n,(c+e)*(b+e)/n]],causal_supported=False)
  if kind=='robust_monitoring':
   def middle(xs):
    x=sorted(D(str(v)) for v in xs);n=len(x);return (x[(n-1)//2]+x[n//2])/2
   m=middle(d['values']);dev=[abs(D(str(v))-m) for v in d['values']];mad=middle(dev);return dict(median=float(m),mad=float(mad),outlier_count=sum(v>3*mad for v in dev))
  db.execute('create table x(actual real,prediction real)');db.executemany('insert into x values (?,?)',[(r['actual'],r['prediction']) for r in d['rows']]);n,mae,sse,total,total2=db.execute('select count(*),avg(abs(actual-prediction)),sum((actual-prediction)*(actual-prediction)),sum(actual),sum(actual*actual) from x').fetchone();return dict(mae=mae,rmse=float((D(str(sse))/n).sqrt()),r_squared=1-sse/(total2-total*total/n))
 finally:db.close()

def cases():
 ledger=lambda *xs:{'rows':[dict(amount=a,currency=c,kind=k,settled=s) for a,c,k,s in xs]}
 cohort=lambda *xs:{'rows':[dict(eligible=e,returned=r) for e,r in xs]}
 risk=lambda *xs:{'rows':[dict(outcome=y,score=p) for y,p in xs]}
 regression=lambda *xs:{'rows':[dict(actual=y,prediction=p) for y,p in xs]}
 specs=[
 ('revenue',ledger((120,'USD','sale',True),(80,'USD','sale',True),(25,'USD','refund',True),(90,'EUR','sale',True),(100,'USD','void',True),(40,'USD','sale',False)),dict(net_usd=175,included_rows=3,excluded_rows=3),None,'Payment-ledger monthly reconciliation'),
 ('revenue',ledger((49.95,'USD','sale',True),(9.95,'USD','refund',True),(60,'USD','sale',True),(20,'EUR','refund',True),(10,'USD','void',True)),dict(net_usd=100,included_rows=3,excluded_rows=2),dict(net_usd=119.9),'Refund sign error'),
 ('retention',cohort((True,True),(True,True),(True,True),(True,False),(True,False),(False,True),(False,True)),dict(cohort_n=5,retained_n=3,retention_rate=.6),dict(retention_rate=3/7),'Cohort denominator includes new accounts'),
 ('retention',cohort((True,True),(True,False),(True,False),(True,False),(False,True),(False,True)),dict(cohort_n=4,retained_n=1,retention_rate=.25),None,'Signup-cohort retention summary'),
 ('brier',risk((1,.8),(0,.3),(1,.6),(0,.2)),dict(n=4,brier=.0825,event_rate=.5),None,'Risk-score validation dashboard extract'),
 ('brier',risk((1,.9),(1,.5),(0,.4),(0,.1),(1,.7)),dict(n=5,brier=.104,event_rate=.6),dict(brier=.208),'Incorrect Brier normalization'),
 ('contingency',{'table':[[30,10],[10,30]]},dict(chi_square=20,degrees_of_freedom=1,expected_counts=[[20,20],[20,20]],causal_supported=False),dict(chi_square=10),'Incomplete cell-contribution total'),
 ('contingency',{'table':[[12,18],[8,22]]},dict(chi_square=1.2,degrees_of_freedom=1,expected_counts=[[10,20],[10,20]],causal_supported=False),None,'Observational association audit'),
 ('robust_monitoring',{'values':[10,11,12,13,14,15,80]},dict(median=13,mad=2,outlier_count=1),None,'Operational response-time anomaly summary'),
 ('robust_monitoring',{'values':[2,4,5,7,8,10,30,40]},dict(median=7.5,mad=3,outlier_count=2),dict(median=8),'Even-sample median rounded to a sample point'),
 ('regression_holdout',regression((10,11),(12,11),(14,15),(16,15)),dict(mae=1,rmse=1,r_squared=.8),dict(rmse=2),'Square-root SSE mistaken for RMSE'),
 ('regression_holdout',regression((2,2),(4,5),(6,5),(8,8)),dict(mae=.5,rmse=math.sqrt(.5),r_squared=.9),None,'Model-card heldout regression metrics'),
 ]
 out=[]
 for i,(kind,data,gold,changes,description) in enumerate(specs):
  # UUID is assigned before grading and is never passed to the model.
  ident=str(uuid.uuid5(uuid.NAMESPACE_URL,'aew-new-scenario-20261007-'+str(i)))
  for computed in [oracle(kind,data),alternate(kind,data)]:assert all(f['status']=='pass' for f in compare(computed,gold)),(kind,computed,gold)
  answer=copy.deepcopy(gold)
  if changes:answer.update(changes)
  task={'id':ident,'kind':kind,'data':data,'governance':{'classification':'synthetic','permission':'approved','data_sha256':digest(data)}}
  case={'id':ident,'task':task,'candidate':{'id':ident,'answer':answer,'text':'Structured metrics from the requested analysis.'},'gold_answer':gold,'intended_label':'fail' if changes else 'pass','local_description':description,'split':'fresh-heldout','origin':'Synthetic realistic work-product pattern; controlled candidate, not generated by a solving agent'}
  result=evaluate(case);assert result['disposition']==case['intended_label'];case['independent']=result;out.append(case)
 return out

if __name__=='__main__':
 dest=ROOT/'reports/blinded-v4-20261007';target=dest/'cases.json'
 if target.exists():raise ValueError('Preserve frozen candidates')
 save(target,cases());print('Twelve fresh outputs, six kinds, two independent calculations and known answers agree')
