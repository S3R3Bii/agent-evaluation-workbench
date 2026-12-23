"""Evaluate a v4 structured artifact locally; optional blinded payload export, no inference."""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from aew.schema import load,save,ValidationError
from aew.blinded_ds import evaluate,build_payload

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--case',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--payload',type=Path);p.add_argument('--condition',choices=['reference_free','arithmetic_assisted'],default='reference_free');a=p.parse_args()
 try:
  paths=[a.out]+([a.payload] if a.payload else [])
  if any(x.exists() for x in paths) or len({x.resolve() for x in paths})!=len(paths):raise ValidationError('Output paths must be distinct and new')
  c=load(a.case);result=evaluate(c);body=build_payload(c,a.condition) if a.payload else None
  save(a.out,result)
  if a.payload:save(a.payload,body)
  print(result['disposition']);return {'pass':0,'fail':2,'unknown':3}[result['disposition']]
 except (ValueError,TypeError,KeyError,OSError) as exc:print(type(exc).__name__+': '+str(exc),file=sys.stderr);return 4
if __name__=='__main__':raise SystemExit(main())
