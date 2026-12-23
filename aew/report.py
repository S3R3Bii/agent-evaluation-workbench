import csv,html,json
from pathlib import Path
from .schema import ROOT,load

def esc(x):return html.escape(str(x))
def table(headers,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+esc(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
CSS='''body{margin:0;background:#f2f5f8;color:#192c3e;font:16px/1.5 system-ui,sans-serif}main{max-width:1220px;margin:0 auto;padding:44px 28px}header{border-top:7px solid #177a77;padding-top:20px}h1{font-size:38px;line-height:1.15;margin:10px 0}h2{font-size:24px;margin-top:38px}.eyebrow{color:#236562;letter-spacing:2px;font-weight:700;font-size:12px}.lead{max-width:850px;color:#42556a}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin:28px 0}.card,.notice{background:#fff;border:1px solid #d6e0e7;padding:20px;border-radius:8px}.card strong{display:block;font-size:26px;color:#124e57}.notice{border-left:5px solid #ac6c18}table{width:100%;border-collapse:collapse;font-size:13px;background:white}th{text-align:left;background:#193b4a;color:white;position:sticky;top:0}td,th{padding:12px 10px;border-bottom:1px solid #d9e3e8;vertical-align:top}tr:nth-child(even){background:#f7fafb}.scroll{overflow:auto}a{color:#126667}code{font-size:13px}footer{margin-top:35px;color:#556879;font-size:13px}.metric-table table{min-width:1100px}.metric-table td{min-width:120px}.metric-table td:last-child{min-width:210px}@media(max-width:720px){main{padding:24px 15px}h1{font-size:30px}.cards{grid-template-columns:1fr}}@media print{body{background:white}main{max-width:none;padding:0}th{position:static}.scroll{overflow:visible}h2{break-after:avoid}tr{break-inside:avoid}.metric-table{font-size:10px}}'''

def render(run,out):
    s=load(run/'summary.json');raw=[json.loads(x) for x in (run/'runs.jsonl').read_text().splitlines()]
    held=[r for r in s['configurations'] if r['split']=='heldout'];selected=next(r for r in held if r['configuration']==s['selection'])
    live=load(ROOT/'reports'/'live-runs'/load(ROOT/'reports'/'live-latest.json')['run_id']/'summary.json') if (ROOT/'reports'/'live-latest.json').exists() else None
    cards=[('Held-out numerical correctness',f"{selected['correct']} / {selected['n_tasks']}",s['selection']),('Live evaluator agent','4 / 6 agreement' if live else 'NOT RUN','See the separate native Qwen pilot' if live else 'Synthetic adapter audit only'),('External API spend','$0','Total local resource cost unknown')]
    content='<header><div class="eyebrow">LOCAL RESEARCH TOOL / VERSION 0.1</div><h1>Agent Evaluation Workbench</h1><p class="lead">Independent checks, explicit governance gates, and evidence-linked advisory judging for data-science outputs. A small, inspectable evaluation tool with no opaque overall score.</p></header>'
    content+='<div class="cards">'+''.join('<div class="card">'+esc(a)+'<strong>'+esc(b)+'</strong>'+esc(c)+'</div>' for a,b,c in cards)+'</div>'
    content+='<div class="notice"><b>Interpretation boundary.</b> Results below are real executions of two numerical algorithms on synthetic arithmetic tasks. They are not measurements of a language-model agent. Judge grades are deliberately imperfect synthetic protocol fixtures. A gate marked unknown remains unresolved.</div>'
    if live:content+='<p><b>Live follow-up:</b> <a href="live-judge.html">Native Qwen evaluation: two false passes, measured latency, and an abstention</a>. The comparison below remains the original arithmetic baseline.</p>'
    content+='<h2>Configuration comparison</h2><p>Selection used four development tasks only. Six held-out tasks were then evaluated without changing the configurations. Repeated timings are not independent accuracy samples. All failed and unknown cases remain in the run log.</p>'
    content+=table(['Split','Configuration','Correct / tasks','95% Wilson interval','Median pipeline (ms)','All gates eligible'],[[x['split'],x['configuration'],f"{x['correct']}/{x['n_tasks']}",f"{x['wilson_95'][0]:.1%}–{x['wilson_95'][1]:.1%}",f"{x['median_pipeline_ms']:.3f}",x['eligible_all_gates']] for x in s['configurations']])
    content+='<p><b>Development-selected:</b> '+esc(s['selection'])+'. <b>Held-out eligible Pareto set:</b> '+esc(', '.join(s['heldout_pareto_eligible']) or 'none')+'. Latency is descriptive; tiny tasks and shared-host noise do not justify a speed superiority claim.</p>'
    failures=[x for x in raw if x['repetition']==0 and x['disposition']!='pass']
    content+='<h2>Retained failures and unresolved checks</h2>'+table(['Task','Configuration','Disposition','Correctness','Absolute error'],[[r['task_id'],r['configuration'],r['disposition'],r['gates']['correctness'],r['metrics']['correctness']['value']] for r in failures])
    content+='<h2>Advisory judge protocol audit</h2><p>Mock judgments are compared with independent numerical labels. This fixture intentionally makes optimistic mistakes so disagreement handling is visible. Evidence-order, verbosity, and injected-instruction variants are retained. Mock invariance does not establish live model robustness.</p>'
    a=s['judge_audit'];content+=table(['Mode','Labeled cases','Disagreements','Evidence-order flips','Scripted Brier'],[[a['mode'],a['calibration']['n'],a['disagreements'],a['evidence_order_flips'],f"{a['calibration']['brier']:.3f}"]])
    content+='<h2>Lifecycle applicability</h2>'+table(['Stage','Required evidence'],[['Question framing','Question, population, decision, estimand'],['Acquisition and governance','Source, permission, provenance'],['Preparation','Missingness, duplicates, split strategy'],['Analysis and modeling','Method, assumptions, association or causation'],['Evaluation','Reference, error analysis, uncertainty'],['Communication','Answer, evidence, limitations'],['Monitoring','Baseline, trigger, owner']])
    content+='<h2>Metric dictionary</h2><p>Each threshold is an explicit project policy. The linked research motivates the dimensions; it does not certify this tool or set universal acceptance thresholds.</p>'
    with (ROOT/'docs'/'metrics.csv').open(encoding='utf-8') as f:metrics=list(csv.DictReader(f))
    content+='<div class="metric-table">'+table(['Metric / meaning','Measurement / unit','Evidence','Applicability','Limitation','Threshold rationale'],[[m['metric']+' — '+m['meaning'],m['measurement']+' ('+m['unit']+')',m['evidence'],m['applicability'],m['limitation'],m['threshold_rationale']] for m in metrics])+'</div>'
    content+='<h2>Primary evidence</h2><ol>'
    for src in load(ROOT/'docs'/'sources.json'):
        content+='<li><b>'+esc(src['id'])+'</b> — '+esc(src['authors'])+'. <a href="'+esc(src['url'])+'">'+esc(src['title'])+'</a> ('+esc(src['date'])+'). '+esc(src['scope'])+' Accessed '+esc(src['accessed'])+'.</li>'
    content+='</ol><h2>Limits and next evidence needed</h2><ul>'+''.join('<li>'+esc('The original numerical run used no live model; see the separate native Qwen follow-up.' if live and x.startswith('No live language model') else x)+'</li>' for x in s['limitations'])+'</ul>'
    content+='<p>Before real deployment: curate task-specific reference labels and access evidence; broaden held-out tasks; capture independent human/domain review; calibrate the actual local judge; predeclare risk and runtime budgets. No private data uploads, model downloads, provider credentials, or external paid calls are part of this tool.</p>'
    content+='<footer>Run '+esc(s['run_id'])+' · '+esc(s['timestamp_utc'])+' · Input manifest SHA-256 '+esc(s['manifest_hash'])+'<br>Evidence files: summary.json, runs.jsonl, selection.json, judge_audit.json and submissions in the corresponding local run directory.</footer>'
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Agent Evaluation Workbench</title><style>'+CSS+'</style><main>'+content+'</main></html>',encoding='utf-8')

def render_evaluation(result,out):
    """Readable standalone view of an imported candidate evaluation, with escaped data."""
    from .schema import checked
    checked(result,'result')
    rows=[]
    for name,m in result['metrics'].items():
        value=json.dumps(m['value'],ensure_ascii=True,allow_nan=False) if isinstance(m['value'],(dict,list)) else m['value']
        rows.append([name.replace('_',' ').title(),m['status'],'Not measured' if value is None else value,m['detail']])
    content='<header><div class="eyebrow">CANDIDATE EVALUATION</div><h1>'+esc(result['task_id'])+'</h1><p>Independent disposition: <b>'+esc(result['disposition'].upper())+'</b> · Stage: '+esc(result['stage'])+'</p></header>'
    content+='<div class="notice">Pass means only the specified independent checks passed. Unknown means unresolved. The advisory judge cannot override these gates. Imported telemetry and repeats remain caller-declared.</div>'
    content+='<h2>Independent dimensions</h2><div class="evaluation-table">'+table(['Metric','Status','Value','Meaning and limit'],rows)+'</div>'
    content+='<h2>Advisory evaluator</h2><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+esc(json.dumps(result['judge'],indent=2,allow_nan=False))+'</pre>'
    content+='<h2>Audit identity</h2>'+table(['Reference SHA-256','Submission SHA-256','Evaluation wall ms'],[[result['reference_hash'],result['submission_hash'],f"{result['evaluation_runtime_ms']:.3f}"]])
    content+='<p>Full metric definitions and primary source scope: docs/metrics.csv and docs/sources.json in the project. This view has no remote assets or active scripts.</p>'
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Candidate evaluation</title><style>'+CSS+'td{overflow-wrap:anywhere}.evaluation-table table{table-layout:fixed}.evaluation-table th:nth-child(1){width:18%}.evaluation-table th:nth-child(2){width:9%}.evaluation-table th:nth-child(3){width:31%}.evaluation-table th:nth-child(4){width:42%}</style><main>'+content+'</main></html>',encoding='utf-8')
