# Historical fixtures only. Workstation-specific campaign launcher omitted.
from aew.schema import digest
from aew.blinded_ds import oracle
from aew.ds import compare
from scripts.make_blinded_cases import alternate

def make_cases():
 ledger=lambda xs:{'rows':[dict(amount=a,currency=c,kind=k,settled=s) for a,c,k,s in xs]}
 cohort=lambda xs:{'rows':[dict(eligible=e,returned=r) for e,r in xs]}
 risk=lambda xs:{'rows':[dict(outcome=y,score=p) for y,p in xs]}
 regression=lambda xs:{'rows':[dict(actual=y,prediction=p) for y,p in xs]}
 specs=[
 ('development','revenue',ledger([(83.17,'USD','sale',True),(42.09,'USD','sale',True),(17.28,'USD','refund',True),(61.15,'EUR','sale',True),(9.05,'USD','void',True),(26.75,'USD','sale',False)])),
 ('development','revenue',ledger([(17.35,'USD','sale',True),(42.8,'USD','refund',True),(13.25,'USD','sale',True),(6.1,'EUR','refund',True),(70.25,'USD','sale',False)])),
 ('development','retention',cohort([(True,True)]*4+[(True,False)]*3+[(False,True)]*2)),
 ('development','retention',cohort([(True,True)]*2+[(True,False)]*5+[(False,True)]*3+[(False,False)])),
 ('heldout','brier',risk([(1,.73),(0,.18),(1,.46),(0,.62),(1,.91),(0,.37)])),
 ('heldout','brier',risk([(0,.83),(1,.29),(1,.64),(0,.12),(1,.57),(0,.41),(1,.88)])),
 ('heldout','contingency',{'table':[[17,23],[11,29]]}),
 ('heldout','contingency',{'table':[[24,13],[9,28]]}),
 ('heldout','robust_monitoring',{'values':[3,6,9,11,14,18,44,61]}),
 ('heldout','robust_monitoring',{'values':[21,22,23,26,28,29,30,33,87]}),
 ('heldout','regression_holdout',regression([(3,4.2),(7,6.4),(12,10.8),(18,20.1),(23,21.5)])),
 ('heldout','regression_holdout',regression([(4,3.4),(9,11.2),(13,12.1),(17,19.3),(22,20.7),(26,27.8)])),
 ('diagnostic','retention',cohort([(False,True),(False,False),(False,True)])),
 ('diagnostic','regression_holdout',regression([(11,10),(11,12),(11,10.5)])),
 ]
 out=[]
 for i,(split,kind,data) in enumerate(specs):
  task={'kind':kind,'data':data,'governance':{'classification':'synthetic','permission':'approved','data_sha256':digest(data)}}
  if split!='diagnostic':
   a=oracle(kind,data);b=alternate(kind,data)
   assert all(x['status']=='pass' for x in compare(a,b,1e-10)),(kind,a,b)
   reference={'status':'answerable','primary':a,'alternate':b}
  else:
   failures=[]
   for f in [oracle,alternate]:
    try:f(kind,data)
    except (ValueError,TypeError,ZeroDivisionError):failures.append(True)
   assert len(failures)==2
   reference={'status':'undefined requested quantity','primary':None,'alternate':None}
  out.append({'id':'T'+str(i+1).zfill(2),'split':split,'task':task,'trusted_reference':reference})
 return out
