// Also mounted inside the local Data app for source inspection. Escape all recorded text.
function mountWorkbench(root, data) {
  const {v4, v5, dev, exercises, methods} = data;
  const arms = ['reference_free', 'arithmetic_assisted'];
  const names = ['Independent review', 'Arithmetic-assisted review'];
  const pages = ['Overview', 'Case explorer', 'Confidence & cost', 'Failed reviews', 'Workflow lab'];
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
    '</nav></div></header><div class="wrap"><div class="view"></div><footer>Frozen local runs &nbsp; · &nbsp; 7 October and 23 December 2026 &nbsp; · &nbsp; Recompute with python -m aew.replay and python -m aew.development</footer></div>';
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
         ['Development gate',2,fmt(dev.pilot_seconds),'$0','Unknown'],['Compact controls and draft',5,fmt(dev.compact_seconds),'$0','Unknown']])+
      '<p class="muted row">Local processes include startup and monitoring. No token totals or energy measurements. Protocols and tasks differ, so elapsed times do not rank models.</p>');
  }
  function failed(){
    return heading('When a review is unusable','A malformed response cannot approve, reject or abstain. Stop the action and keep the failed attempt.')+
      grid(panel('December · follow the generated draft','<div class="flow"><span>Sale $35</span> − <span>Refund $2</span> = <span>$33</span></div>'+
        '<p class="note">Qwen returned <strong>$31</strong>. Its first self-review was incomplete JSON. A separate one-field test used the saved draft.</p>'+
        table('Compact test',['Model','Input','Expected','Received'],dev.votes.map(r=>[r.model.startsWith('Qwen')?'Qwen3-14B':'GPT-OSS-20B',['Correct','Sign error','No ledger','$31 draft'][r.index],r.expected,r.decision||'Invalid']))+
        '<p class="muted row">GPT-OSS stopped at its first control. It never saw the $31 draft. A paired model comparison is unavailable.</p>'+summary('Show the recorded solver answer',json(dev.draft)))+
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
      '<div class="flow" aria-label="Suggested workflow"><span>Source ledger</span> → <span>Draft</span> → <span>Review + independent check</span> → <span>Release or hold</span></div>'+
      table('Scripted method results',['Method','Decision','Answer checked','False approval','Calls used'],Object.values(methods).map((x,i)=>[labels[i],direction(x.decision),i===7?'$118':'$142',x.false_approval?'Yes':'No',x.calls.length]))+
      '<p class="muted row">Shared calls count in every policy that uses them. The simulation illustrates control logic. It gives no performance estimates.</p>');
  }
  function exercise(){
    const x=exercises[Number(root.querySelector('#task').value)];
    const corrected=root.querySelector('#version').value==='1';
    const gates=corrected?x.corrected_gates:x.gates;
    root.querySelector('#exercise').innerHTML=grid(panel('Decision contract','<p>'+esc(x.question)+'</p><p class="soft row">'+esc(x.impact)+'</p>'+summary('Inspect the source',json(x.inputs)))+
      panel(corrected?'Authored correction':'Proposed answer',json(corrected?x.corrected:x.candidate)+
        '<div class="chips">'+Object.entries(gates).map(([k,v])=>chip(k.replaceAll('_',' ')+' · '+v,v)).join('')+'</div>'+summary('Show reference',json(x.reference))));
  }
  function render(which,id){
    root.querySelectorAll('nav button').forEach((b,i)=>{
      if(which===i)b.setAttribute('aria-current','page'); else b.removeAttribute('aria-current');
    });
    if(which===1)caseView(id||'R02');
    else view.innerHTML=([overview,null,confidence,failed,workflows][which])();
    if(which===3){capture(); root.querySelector('#attempt').onchange=capture}
    if(which===4){exercise(); root.querySelector('#task').onchange=exercise; root.querySelector('#version').onchange=exercise}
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
