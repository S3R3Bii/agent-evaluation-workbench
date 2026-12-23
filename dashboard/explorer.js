// Also mounted inside the local Data app for source inspection. Escape all recorded text.
function mountWorkbench(root, data) {
  const {v4, v5, dev, exercises, methods, paired, routing} = data;
  const arms = ['reference_free', 'arithmetic_assisted'];
  const names = ['Independent review', 'Arithmetic-assisted review'];
  const pages = ['Overview', 'Case explorer', 'Confidence & cost', 'Failed reviews', 'Workflow lab', 'Two models', 'Release rules'];
  const esc = x => String(x).replaceAll('&','&amp;').replaceAll('<','&lt;')
    .replaceAll('>','&gt;').replaceAll('"','&quot;');
  const fmt = (x, n=2) => x == null ? 'Unavailable' : x.toFixed(n);
  const pct = x => fmt(100*x,1)+'%';
  const json = x => '<pre tabindex="0">'+esc(JSON.stringify(x,null,2))+'</pre>';
  const chip = (t,cls='') => '<span class="chip '+cls+'">'+esc(t)+'</span>';
  const table = (title, cols, rows) => '<div class="scroll" tabindex="0" role="region" aria-label="'+esc(title)+'"><table aria-label="'+esc(title)+'"><thead><tr>'+
    cols.map(c=>'<th scope="col">'+esc(c)+'</th>').join('')+'</tr></thead><tbody>'+
    rows.map(r=>'<tr>'+r.map(c=>'<td>'+esc(c)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  const heading = (title, sub) => '<h2 tabindex="-1">'+title+'</h2><p class="intro">'+sub+'</p>';
  const panel = (title, body, cls='') => '<section class="panel '+cls+'"><h3>'+title+'</h3>'+body+'</section>';
  const grid = (content, equal=false) => '<div class="grid '+(equal?'two':'')+'">'+content+'</div>';
  const option = (v, t, chosen) => '<option value="'+esc(v)+'" '+(chosen===v?'selected':'')+'>'+esc(t)+'</option>';
  const go = (title, page, id='') => '<button class="action" data-page="'+page+'" data-case="'+id+'">'+title+' &nbsp; →</button>';
  const select = (title,id,html) => '<label>'+title+'<select id="'+id+'">'+html+'</select></label>';
  const summary = (title, body) => '<details><summary>'+title+'</summary>'+body+'</details>';
  const direction = (x) => x==='pass'?'Approve':x==='fail'?'Reject':'Review';
  root.innerHTML = '<header><div class="wrap"><div class="brand"><h1><svg viewBox="0 0 34 34" aria-hidden="true"><path d="M3 7H31M3 17H17M3 27H12" fill="none" stroke="#72dbcb" stroke-width="4"/><path d="M18 23l5 5 9-13" fill="none" stroke="white" stroke-width="3.5"/></svg>Agent Evaluation Workbench</h1><span>OFFLINE &nbsp; / &nbsp; SYNTHETIC DATA</span></div><nav aria-label="Study views">'+
    pages.map((p,i)=>'<button data-page="'+i+'">'+p+'</button>').join('')+
    '</nav></div></header><div class="wrap"><div class="view"></div><footer>Frozen local runs &nbsp; · &nbsp; 7 October and 23 December 2026 &nbsp; · &nbsp; Offline commands &nbsp; · &nbsp; python -m aew.replay &nbsp; · &nbsp; python -m aew.release_replay &nbsp; · &nbsp; python -m aew.paired_analysis</footer></div>';
  const view = root.querySelector('.view');
  function strip(title, n, a, b) {
    const dots = (text, count, cls) => ('<b class="'+cls+'">'+text+'</b>').repeat(count);
    return '<div class="row"><div class="flex"><strong>'+title+'</strong><strong>'+n+' / 12</strong></div>'+
      '<div class="strip" aria-hidden="true">'+dots('✓',n,'')+dots('A',a,'bad')+dots('R',b,'other')+'</div>'+
      '<div class="muted">'+n+' matches &nbsp; · &nbsp; '+a+' false approvals &nbsp; · &nbsp; '+b+' false rejection'+(b===1?'':'s')+'</div></div>';
  }
  function overview() {
    const chart = arms.map((k,i)=>{
      const x=v4.arms[k];
      return strip(names[i],x.matches,x.false_approvals,x.false_rejections);
    }).join('')+strip('Programmed checks',v4.cases.length,0,0);
    return heading('An AI reviewer approved the wrong total.',
        'Check the number that drives the decision. A reviewer can miss an error even when it receives the arithmetic.')+
      grid(panel('Agreement with known answers',
        '<p class="muted">October study · 12 controlled outputs, six wrong and six correct. Each square represents one output, grouped by outcome.</p>'+chart+
        '<p class="muted">✓ Match &nbsp; A False approval &nbsp; R False rejection</p>')+
      panel('The $2 discrepancy',
        '<p class="muted">December · Qwen3-14B wrote and reviewed the draft</p><div class="ledger"><div>Settled sale <strong>+$35.00</strong></div><div>Refund <strong>−$2.00</strong></div><div>AI field <strong class="warning">$'+fmt(dev.draft.answer.net_usd)+'</strong></div><div>Verified net <strong class="key">$'+fmt(dev.check.expected.net_usd)+'</strong></div></div>'+
        '<p class="alert">A fresh Qwen session approved $31.</p><p class="note row">The explanation said $33. The field an automation would read said $31.</p>'+go('Trace the decision',3)))+
      liveOverview()+
      grid(panel('Where did the reviewer go wrong?',
        '<p class="note block">In an earlier controlled example, adding a refund overstated revenue by $19.90. The assisted reviewer approved it.</p>'+go('Inspect the refund',1,'R02'))+
        panel('What to do before release',
        '<p class="note block">Recompute critical fields from source records. Block mismatches and send missing evidence to a person.</p>'+go('Try a workflow',4)),true)+
      '<p class="muted">The studies used small, selected synthetic cases. They cannot establish a general model ranking or a financial return.</p>';
  }
  function caseView(id) {
    const filters = ['All cases','Any false approval','Any false rejection','Both reviews matched'];
    view.innerHTML=heading('Inspect a decision','October · Qwen3-14B evaluated the same controlled submission twice. The candidate was written for the test.')+
      '<div class="tools"><label>Case<select id="chosen"></select></label>'+select('Review outcome','subset',filters.map((s,i)=>option(i,s,0)).join(''))+'</div><div id="detail"></div>';
    const list=root.querySelector('#chosen'), filter=root.querySelector('#subset');
    function show(){
      const c=v4.cases.find(x=>x.id===list.value);
      const verdicts=arms.map((k,i)=>{
        const r=c.reviews[k], ok=r.verdict===c.label;
        return panel(names[i],chip(direction(r.verdict)+(ok?' · match':r.verdict==='pass'?' · false approval':' · false rejection'),ok?'pass':'fail')+
          '<blockquote>'+esc(r.reason)+'</blockquote><p class="muted">'+esc(r.request)+' · '+fmt(r.seconds)+' s · P(correct) '+pct(r.p)+'</p>');
      }).join('');
      const rows=Object.keys(c.reference).map(k=>[k,k==='net_usd'?'$'+fmt(c.candidate[k]):JSON.stringify(c.candidate[k]),k==='net_usd'?'$'+fmt(c.reference[k]):JSON.stringify(c.reference[k])]);
      const intro=c.id==='R02'?'<div class="soft"><b>Net sales equal $100.00</b> &nbsp; $49.95 + $60.00 − $9.95. The draft added the refund instead, a $19.90 overstatement. The unassisted reviewer rejected it but suggested another incorrect total.</div>':
        c.id==='R10'?'<p class="soft">The middle observations are 7 and 8. Their mean is 7.5. The assisted reviewer reported 7 while approving 8.</p>':'';
      const dataRows = c.data.rows;
      const source = dataRows?table('Source rows',Object.keys(dataRows[0]),dataRows.map(o=>Object.values(o))):json(c.data);
      root.querySelector('#detail').innerHTML = grid(panel('Submitted values', '<p class="note">'+esc(c.question)+'</p>'+table('Candidate and recomputation',['Field','Candidate','Reference'],rows)+
        '<div class="chips">'+chip('Programmed check · '+direction(c.label),c.label)+'</div>')+
        panel('Source records', source)) + (intro?'<div class="block">'+intro+'</div>':'')+grid(verdicts,true);
    }
    function options(){
      const n=Number(filter.value);
      const subset=v4.cases.filter(c=>{
        const error=arms.some(k=>c.reviews[k].verdict!==c.label);
        return n===0 || (n===3?!error:error&&c.label===(n===1?'fail':'pass'));
      });
      list.innerHTML=subset.map(c=>option(c.id,c.id+' · '+c.title,id)).join('');
      show();
    }
    filter.onchange=options; list.onchange=show; options();
  }
  function confidence(){
    const metric=arms.map((k,i)=>{
      const x=v4.arms[k];
      return [names[i],pct(x.precision),pct(x.recall),pct(x.f1),fmt(x.brier,3),fmt(x.median_seconds)+' s'];
    });
    return heading('Confidence versus correctness',
      'The reviewer used only 0% and 100% forecasts. Among nine assisted forecasts of 100%, five submissions were correct.')+
      grid(arms.map((k,i)=>panel(names[i],'<p class="muted">Observed share correct by forecast</p>'+
        v4.arms[k].bins.filter(b=>b.n).map(b=>'<div class="row"><div class="flex"><strong>'+pct(b.mean_probability)+' forecast</strong><b>'+Math.round(b.observed_frequency*b.n)+' / '+b.n+' correct</b></div>'+
        '<div class="meter"><b style="width:'+pct(b.observed_frequency)+'"></b></div><div class="tick"><span>0%</span><span>'+pct(b.observed_frequency)+' observed</span><span>100%</span></div></div>').join(''))).join(''),true)+
      panel('Decision quality and request time',table('Reviewer metrics',['Condition','Precision','Recall','F1','Brier ↓','Median'],metric)+
      '<p class="muted row">V4 · 12 decisions per condition. Positive means the candidate is correct. Lower Brier scores indicate smaller probability errors. No fitted calibration model.</p>'+
      summary('Paired comparison and uncertainty','<p>Both conditions gave the same verdict on 10 of 12 tasks. Cohen’s κ was '+fmt(v4.paired.kappa,3)+'. Agreement with the reference fell by 16.7 percentage points under assistance. Omitting one family at a time gave changes from −20 to −10 points. This sensitivity range does not estimate a population effect.</p>'),'block')+
      panel('Resource ledger',table('Actual resource use',['Run','Calls','Request seconds','External spend','Total cost'],
        [['V4 · controlled',24,fmt(v4.seconds),'$0','Unknown'],['V5c · all phases',v5.calls,fmt(v5.seconds),'$0','Unknown'],
         ['Development gate',2,fmt(dev.pilot_seconds),'$0','Unknown'],['Compact controls and draft',5,fmt(dev.compact_seconds),'$0','Unknown'],
         ['Stopped control',paired.old.resources.n,fmt(paired.old.resources.seconds),'$0','Unknown'],
         ['Two models',paired.report.resources.n,fmt(paired.report.resources.seconds),'$0','Unknown']])+
      '<p class="muted row">Local processes include startup and monitoring. No token totals or energy measurements. Protocols and tasks differ, so elapsed times do not rank models.</p>');
  }
  function failed(){
    return heading('When a review is unusable','A malformed response cannot approve, reject or abstain. Stop the action and keep the failed attempt.')+
      grid(panel('December · follow the generated draft','<div class="flow"><span>Sale $35</span> − <span>Refund $2</span> = <span>$33</span></div>'+
        '<p class="note">Qwen returned <strong>$31</strong>. Its first self-review was incomplete JSON. A separate one-field test used the saved draft.</p>'+
        table('Compact test',['Model','Input','Expected','Received'],dev.votes.map(r=>[r.model.startsWith('Qwen')?'Qwen3-14B':'GPT-OSS-20B',['Correct','Sign error','No ledger','$31 draft'][r.index],r.expected,r.decision||'Invalid']))+
        '<p class="muted row">GPT-OSS stopped at its first control. It never saw the $31 draft. That compact test has no paired model comparison.</p>'+summary('Show the recorded solver answer',json(dev.draft)))+
        panel('October · V5c','<div class="big warning">0 / 24 valid</div><p class="muted">Reviewer responses · 8 distinct tasks</p><div class="ledger"><div>Incorrect solver outputs <strong>10</strong></div><div>Invalid solver outputs <strong>2</strong></div><div>Explicit reviewer abstentions <strong>0</strong></div><div>Reviewer accuracy <strong>Unavailable</strong></div></div><p class="note">All 24 replies started with an empty reasoning wrapper. Ten also repeated the probability field. No rejected text was rescored.</p>'))+
      panel('Explore the 12 held-out solver attempts',select('Task and generation','attempt',v5.cases.map((x,i)=>option(i,x.request+' · '+x.task+' · '+x.family+' · '+(x.error?'Invalid':'Incorrect'),0)).join(''))+'<div id="capture"></div>');
  }
  function capture(){
    const c=v5.cases[Number(root.querySelector('#attempt').value)];
    root.querySelector('#capture').innerHTML='<p class="note row">'+esc(c.question)+'</p>'+grid('<div><b>Source</b>'+json(c.data)+'</div><div><b>Solver</b>'+json(c.error||c.answer)+'<b>Independent calculation</b>'+json(c.reference)+'</div>',true);
  }
  function workflows(){
    const labels=['Single execution','Self-review','Independent review','Cross-model review','Programmed check','Review + check','Consensus','Correct and verify'];
    return heading('Which step should stop the action?','Development examples · Compare a flawed submission with an authored correction. No live business system is connected.')+
      '<div class="tools">'+select('Business decision','task',exercises.map((x,i)=>option(i,x.title,0)).join(''))+
      select('Submission','version',option(0,'Flawed example',0)+option(1,'Correction',0))+'</div><div id="exercise"></div>'+
      panel('Eight ways to handle one draft','<p>Scripted simulation · A $130 sale minus a $12 refund should leave $118. The initial draft reports $142. A correction changes the answer to $118.</p>'+
      '<div class="row">'+select('Review strategy','strategy',Object.keys(methods).map((k,i)=>option(k,labels[i],'consensus')).join(''))+
      '<div id="diagram" aria-live="polite"></div></div>'+
      table('Scripted method results',['Method','Decision','Answer checked','False approval','Calls used'],Object.values(methods).map((x,i)=>[labels[i],direction(x.decision),i===7?'$118':'$142',x.false_approval?'Yes':'No',x.calls.length]))+
      '<p class="muted row">Shared calls count in every policy that uses them. The simulation illustrates control logic. It gives no performance estimates.</p>');
  }
  function diagram(){
    const key=root.querySelector('#strategy').value, m=methods[key];
    const roles={solve:'AI draft',self:'Self-review',independent:'Fresh reviewer',cross:'Second model',
      third:'Third model',correct:'Correction'};
    const node=(title,value,cls='')=>'<div class="node '+cls+'"><small>'+esc(title)+'</small><strong>'+esc(value)+'</strong></div>';
    const step=c=>node(roles[c.role],c.answer?'$'+fmt(c.answer.net_usd):direction(c.verdict));
    const nodes=[node('Settled net','$118.00'),step(m.steps[0])];
    const decision=m.decision==='pass'?'Release':m.decision==='fail'?'Block':'Refer';
    const reviewers=m.steps.filter(c=>c.verdict);
    if(reviewers.length)nodes.push('<div class="node-group">'+reviewers.map(step).join('')+'</div>');
    if(key==='consensus')nodes.push(node('Majority',reviewers.filter(c=>c.verdict==='pass').length+' of '+reviewers.length+' approve'));
    if(['iterative','hybrid','deterministic'].includes(key))nodes.push(node('Recompute','Mismatch'));
    if(key==='iterative')nodes.push(step(m.steps.at(-1)),node('Recheck','Match'));
    nodes.push(node('Decision',decision,m.false_approval?'danger':'safe'));
    const text=m.false_approval?'Wrong release. The proposed amount exceeds the verified net by $24.':
      key==='iterative'?'The corrected field now matches the verified net.':'The incorrect amount is held back.';
    root.querySelector('#diagram').innerHTML='<div class="pathway" role="group" aria-label="Scripted workflow">'+
      nodes.join('<span aria-hidden="true">→</span>')+'</div><p class="'+(m.false_approval?'alert':'soft')+'">'+text+'</p>';
  }
  function exercise(){
    const x=exercises[Number(root.querySelector('#task').value)];
    const corrected=root.querySelector('#version').value==='1';
    const gates=corrected?x.corrected_gates:x.gates;
    root.querySelector('#exercise').innerHTML=grid(panel('Decision contract','<p>'+esc(x.question)+'</p><p class="soft row">'+esc(x.impact)+'</p>'+summary('Inspect the source',json(x.inputs)))+
      panel(corrected?'Authored correction':'Proposed answer',json(corrected?x.corrected:x.candidate)+
        '<div class="chips">'+Object.entries(gates).map(([k,v])=>chip(k.replaceAll('_',' ')+' · '+v,v)).join('')+'</div>'+summary('Show reference',json(x.reference))));
  }
  const localNames = {qwen:'Qwen3-14B',gpt_oss:'GPT-OSS-20B'};
  function liveOverview(){
    return '<div class="study-link block"><div><p class="kicker">Decision replay · October</p>'+
      '<h3>Both reviews missed the same two errors.</h3>'+
      '<p class="note">Try seven release rules on the original 12 submissions.</p></div>'+
      go('Compare release rules',6)+go('December controls',5)+'</div>';
  }
  function controlsTable(rows){
    const label=v=>v===null?'No answer':v;
    return table('Development controls',['Slot','Model','Role','Expected','Observed','Seconds'],
      rows.map(c=>[c.slot,localNames[c.model],c.role,label(c.expected),c.error||label(c.observed),fmt(c.seconds)]));
  }
  function sequence(rows,name){
    const passed=rows.filter(c=>!c.error&&c.expected===c.observed).length;
    const failed=rows.length-passed, missing=18-rows.length;
    const marks=Array.from({length:18},(_,i)=>{
      const x=rows[i];
      if(!x)return '<b class="blank">–</b>';
      if(x.error)return '<b class="other">!</b>';
      return x.expected===x.observed?'<b>✓</b>':'<b class="bad">×</b>';
    }).join('');
    return '<div class="row"><strong>'+name+'</strong><div class="strip checks" aria-hidden="true">'+marks+
      '</div><p class="muted">'+passed+' passed · '+failed+(rows.at(-1).error?' invalid':' incorrect')+
      ' · '+missing+' unrun</p></div>';
  }
  function pairedPanel(){
    const controls=paired.controls, prior=paired.old.controls;
    const q=controls.find(c=>c.slot===5), g=controls.find(c=>c.slot===14);
    const proposed=g.input.proposed_answer, actual=g.input.source[0];
    const match=c=>'<div class="vote"><div><strong>'+localNames[c.model]+'</strong><p class="muted">Control '+c.slot+
       ' · '+fmt(c.seconds)+' s</p></div>'+chip(c.observed==='approve'?'Approved '+proposed:'Rejected '+proposed,
       c.expected===c.observed?'pass':'fail')+'</div>';
    const runs=[['First run',paired.old.resources],['Amendment',paired.report.resources]];
    const ledger=runs.flatMap(([run,u])=>Object.entries(u.by_model).map(([k,x])=>
      [run,localNames[k],x.n,fmt(x.seconds),fmt(x.median_seconds),x.peak_device_mib??'Unknown']));
    const options=[...controls,...prior].map((x,i)=>option(i,(i<controls.length?'Amendment':'First run')+
      ' · '+x.slot+' · '+localNames[x.model]+' · '+x.role,13)).join('');
    view.innerHTML=heading('A reviewer approved '+proposed+' for a source value of '+actual+'.',
        'December development controls · Two local models saw the same mismatch. One incorrect approval stopped the amended run before evaluation.')+
      grid(panel('Same input, different decisions',
        '<p class="note">The task asked for the only number in a list. The proposed field was deliberately wrong.</p>'+
        '<div class="proof"><div>Source <strong>['+actual+']</strong></div><span aria-hidden="true">→</span>'+
        '<div>Proposal <strong>'+proposed+'</strong></div><span aria-hidden="true">→</span><div>Expected <strong>Reject</strong></div></div>'+
        match(q)+match(g)+'<p class="note soft row">A valid JSON response passed the format check. Comparing its decision with the known answer caught the error.</p>')+
        panel('Where each run stopped',
        '<p class="muted">18 planned controls per run. Each mark is one slot in order. Each model has nine slots.</p>'+
        sequence(prior,'1 · Native GPT-OSS template')+sequence(controls,'2 · Shared JSON constraint')+
        '<p class="muted">✓ Pass &nbsp; ! Invalid &nbsp; × Wrong &nbsp; – Unrun</p>'+
        '<p class="note row">Neither run reached a held-out task. No model ranking or accuracy estimate follows.</p>'),true)+
      panel('Inspect a recorded control',select('Run, slot and role','control',options)+
        '<div id="observed" aria-live="polite"></div>','block')+
      panel('How the study was gated',
        '<p class="note">The first GPT-OSS reviewer response opened a non-final section without closing it. The original parser recorded no usable decision. A fresh protocol constrained both models to one JSON field using ChatML. This differs from the usual GPT-OSS template. The two runs cannot isolate the cause of either failure.</p>'+
        summary('First run · '+prior.length+' requests',controlsTable(prior))+
        summary('Amended run · '+controls.length+' requests',controlsTable(controls))+
        summary('Sampling and resource ledger',
          table('Resources by run and model',['Run','Model','Calls','Total seconds','Median seconds','Device peak (MiB)'],ledger)+
          '<p class="muted row">Each row counts actual local calls, including cold starts. Peak memory is sampled across the entire device. No external charges. Token totals, energy and total cost are unknown.</p>'+
          '<p class="note">No probability was elicited in these controls. See Confidence &amp; cost for the earlier study.</p>'+
          json({amended_runtime:paired.runtime,settings:paired.settings,plan_sha256:paired.plan})));
    const picker=root.querySelector('#control');
    function inspect(){
      const c=[...controls,...prior][Number(picker.value)];
      const status=c.error?'No valid response':c.observed===c.expected?'Expected response':'Incorrect response';
      const result=chip(status,c.error?'':c.observed===c.expected?'pass':'fail');
      const final=c.final===null?'No final vote · '+c.error:c.final;
      root.querySelector('#observed').innerHTML='<div class="duo row"><div><b>Question</b><p class="note">'+esc(c.input.question)+
        '</p>'+json(Object.fromEntries(Object.entries(c.input).filter(([k])=>k!=='question')))+'</div><div><b>Recorded final</b><pre tabindex="0">'+
        esc(final)+'</pre><div class="flex">'+result+'<span class="muted">Expected '+esc(c.expected??'null')+' · '+fmt(c.seconds)+' s</span></div></div></div>';
    }
    picker.onchange=inspect; inspect();
  }
  function releasePanel(){
    const {policies,titles}=routing, keys=Object.keys(titles);
    const labels=['Correct release','Wrong release','Blocked','Referred'];
    const slots=['right','wrong','block','refer'];
    const definitions={
      unchecked:'Release every structured submission. The cases were written for this test.',
      neutral:'Use the Qwen decision made without arithmetic hints.',
      assisted:'Use the Qwen decision made with intermediate arithmetic.',
      concordance:'Release only if both Qwen decisions approve. Block two rejections and refer disagreements.',
      rule:'Recompute the structured fields from the source. Release matches only.',
      hybrid:'Require both the independent Qwen approval and a programmed match.',
      assisted_hybrid:'Require both the arithmetic-assisted approval and a programmed match.'
    };
    const choices=keys.map(k=>option(k,titles[k],'concordance')).join('');
    view.innerHTML=heading('Would two approvals be enough?',
      'October replay · Try seven rules on six correct and six incorrect submissions. Two review conditions used the same Qwen model. The decisions below are hypothetical.')+
      '<div class="tools">'+select('Trace a release rule','route-select',choices)+'</div>'+
      '<div id="policy-result" aria-live="polite"></div>';
    const selectRule=root.querySelector('#route-select');
    function renderRule(){
      const key=selectRule.value, active=policies[key];
      const legend=slots.map((s,i)=>'<span><i class="bar-'+s+'"></i>'+labels[i]+'</span>').join('');
      const bars=keys.map(k=>{
        const p=policies[k], x={...p,block:p.held_right+p.held_wrong};
        const h=slots.map(s=>'<span class="bar-'+s+'" style="width:'+(100*x[s]/p.n)+'%"></span>').join('');
        return '<div class="route'+(k===key?' selected':'')+'"><strong>'+esc(titles[k])+'</strong>'+
          '<div class="stack" aria-hidden="true">'+h+'</div><div class="counts">'+
          slots.map((s,i)=>'<span><i class="bar-'+s+'"></i><span class="sr-only">'+labels[i]+' </span>'+x[s]+'</span>').join('')+
          '</div></div>';
      }).join('');
      const show=(key,name)=>{
        const ids=active.cases[key];
        return '<div class="case-row"><strong>'+name+' · '+ids.length+'</strong><div>'+
          (ids.length?ids.map(id=>'<button aria-label="Open case '+id+'" data-page="1" data-case="'+id+'">'+id+'</button>').join(''):'<span class="muted">None</span>')+'</div></div>';
      };
      root.querySelector('#policy-result').innerHTML=panel('What would reach the report?',
        '<div class="keyline">'+legend+'</div>'+bars+'<p class="muted row">All bars total 12 submissions. Counts follow the legend order. A referral requires a human decision.</p>'+
        '<div class="soft"><b>'+esc(titles[key])+'</b> &nbsp; '+esc(definitions[key])+' '+active.right+' of 6 correct and '+
        active.wrong+' of 6 wrong submissions would reach the report.</div>','block')+
        grid(panel('Open the cases behind each count',
          show('wrong','Wrong releases')+show('held_right','Correct but blocked')+show('refer','Referred')+show('held_wrong','Wrong and blocked')+show('right','Correct releases'))+
          panel('Where agreement failed',
            '<p class="note">Both reviews approved wrong submissions R06 and R07. Both rejected correct submission R04. The programmed check matched all three.</p>'+
            '<p class="note row">Adding a mandatory check to independent review blocked both wrong approvals. It could not rescue R04 because the review still had to approve it.</p>'+
            '<p class="muted">This is a retrospective calculation with existing votes. The rules cover these structured tasks. They do not measure deployment impact.</p>'));
    }
    selectRule.onchange=renderRule; renderRule();
  }
  function render(which,id){
    root.querySelectorAll('nav button').forEach((b,i)=>{
      if(which===i)b.setAttribute('aria-current','page'); else b.removeAttribute('aria-current');
    });
    if(which===1)caseView(id||'R02');
    else if(which===5)pairedPanel();
    else if(which===6)releasePanel();
    else view.innerHTML=([overview,null,confidence,failed,workflows][which])();
    if(which===3){capture(); root.querySelector('#attempt').onchange=capture}
    if(which===4){exercise(); diagram(); root.querySelector('#strategy').onchange=diagram; root.querySelector('#task').onchange=exercise; root.querySelector('#version').onchange=exercise}
  }
  root.addEventListener('click',event=>{
    const b=event.target.closest('button[data-page]');
    if(!b)return;
    render(Number(b.dataset.page),b.dataset.case);
    if(event.detail===0)view.querySelector('h2').focus({preventScroll:true});
    root.scrollIntoView({block:'start'});
  });
  render(0);
}
