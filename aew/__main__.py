import argparse,json,sys
from pathlib import Path
from .schema import ROOT,load,save,ValidationError
from .checks import evaluate
from .judge import MockJudge,LocalJudge,attach_judge

def main(argv=None):
    p=argparse.ArgumentParser(description='Agent Evaluation Workbench: independent gates plus advisory local judge')
    cmds=p.add_subparsers(dest='cmd',required=True)
    e=cmds.add_parser('evaluate');e.add_argument('--reference',required=True,type=Path);e.add_argument('--submission',required=True,type=Path);e.add_argument('--out',required=True,type=Path);e.add_argument('--judge',choices=['none','mock','local','native'],default='none');e.add_argument('--model');e.add_argument('--runtime',type=Path);e.add_argument('--html',type=Path);e.add_argument('--trace',type=Path);e.add_argument('--rubric',choices=['baseline_v1','strict_numeric_v2'],default='strict_numeric_v2',help='Native judge rubric; baseline is retained for paired audits')
    d=cmds.add_parser('demo');d.add_argument('--out',type=Path,default=ROOT/'reports'/'runs')
    r=cmds.add_parser('report');r.add_argument('--run',type=Path);r.add_argument('--out',type=Path,default=ROOT/'reports'/'index.html')
    args=p.parse_args(argv)
    try:
        if args.cmd=='evaluate':
            if args.trace and args.judge!='native':raise ValueError('--trace requires the native judge')
            if args.trace and args.trace.exists():raise ValueError('Trace output already exists')
            if args.trace and args.trace.resolve() in [p.resolve() for p in [args.out,args.html] if p]:raise ValueError('Trace, JSON and HTML paths must differ')
            if args.html and args.html.exists():raise ValueError('HTML output already exists; choose a new path')
            if args.html and args.html.resolve()==args.out.resolve():raise ValueError('JSON and HTML paths must differ')
            if args.out.exists():raise ValueError('Output already exists; choose a new path to preserve prior evidence')
            ref=load(args.reference);sub=load(args.submission);result=evaluate(ref,sub)
            if args.judge!='none':
                if args.judge=='native':
                    from .native_judge import NativeJudge
                    if not args.runtime or not args.model:raise ValueError('Native judge requires --runtime and local --model file')
                    adapter=NativeJudge(args.runtime,args.model,rubric=args.rubric)
                else:adapter=MockJudge() if args.judge=='mock' else LocalJudge(args.model)
                result=attach_judge(ref,sub,result,adapter)
            save(args.out,result)
            if args.trace:save(args.trace,getattr(adapter,'last_trace',None))
            if args.html:
                from .report import render_evaluation
                render_evaluation(result,args.html)
            print('Disposition:',result['disposition'],'| judge:',result['judge']['status'])
            return 0 if result['disposition']=='pass' else (2 if result['disposition']=='fail' else 3)
        if args.cmd=='demo':
            from .demo import run_demo
            dest,summary=run_demo(args.out);print('Run saved:',dest.name);print('Development-selected configuration:',summary['selection']);return 0
        if args.cmd=='report':
            from .report import render
            run=args.run or ROOT/'reports'/'runs'/load(ROOT/'reports'/'runs'/'latest.json')['run_id']
            render(run,args.out);print('Report generated:',args.out.name);return 0
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print('Evaluation error:',type(exc).__name__,str(exc) if isinstance(exc,ValueError) else 'See input and file permissions',file=sys.stderr);return 4
if __name__=='__main__':raise SystemExit(main())
