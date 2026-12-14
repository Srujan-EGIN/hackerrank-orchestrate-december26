'use strict'
const $ = s=>document.querySelector(s)
const esc = s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const usd = n=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',minimumFractionDigits:Number.isInteger(n)?0:2}).format(n)
const moneyFor=r=>r?.currency==='INR'?n=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'}).format(n):usd
const plain = s=>String(s||'').replaceAll('_',' ')
const date = s=>new Date(s+'T12:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'})
const paths={
 plus:'M12 5v14M5 12h14', close:'M6 6l12 12M6 18L18 6',grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 upload:'M12 16V3m-5 5 5-5 5 5M4 14v5q0 2 2 2h12q2 0 2-2v-5',
 search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0M16 16l5 5',local:'M3 4h18v13H3zM8 21h8M12 17v4',
 gear:'M10 2h4l1 3 3 .5 2 3-1 3 1 3-2 4-3 .5-1 3h-4l-1-3-3-.5-2-4 1-3-1-3 2-3L9 5zM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
 menu:'M3 6h18M3 12h18M3 18h18',right:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',panel:'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2M15 3v18',
 send:'M12 20V4m-7 7 7-7 7 7',chat:'M21 14q0 4-4 4H9l-6 3V7q0-4 4-4h10q4 0 4 4z',
 trash:'M4 6h16m-14 0 1 15h10l1-15M9 6V3h6v3m-5 4v7m4-7v7',
 book:'M12 6C9 4 6 4 2 5v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1v14',
 chart:'M4 20V10m6 10V4m6 16V8m5 12H2',check:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M8 12l3 3 5-6',
 warn:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 8v5m0 3v.1',
 trace:'M4 5h16M4 12h16M4 19h16M8 3v4m8 3v4m-7 3v4',
 copy:'M8 8h12v13H8zM4 16V3h11',pin:'M20 10q0 5-8 12Q4 15 4 10a8 8 0 1 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 target:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0M12 12h.1',
 calendar:'M3 5h18v16H3zM7 3v4m10-4v4M3 10h18',shield:'M12 2l8 3v7q0 6-8 10-8-4-8-10V5zM8 12l3 3 5-6',
 layers:'M12 2l10 5-10 5L2 7zM2 12l10 5 10-5M2 17l10 5 10-5',download:'M12 3v13m-5-5 5 5 5-5M4 17v4h16v-4'
}
const icon = name=>`<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round" stroke-linecap="round"><path d="${paths[name]}"/></svg>`
const logo = '<svg viewBox="0 0 72 64" aria-hidden="true" fill="currentColor"><rect y="34" width="14" height="25" rx="5"/><rect x="21" y="18" width="14" height="41" rx="5"/><path d="M42 30Q42 0 72 0Q72 30 42 30"/><rect x="42" y="35" width="14" height="24" rx="5"/></svg>'
document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)))
$('.mark').innerHTML=logo
let savedImports=[],auditHistory=[]
let db,catalog=[],chats=[],active,busy=false,available=false,timer,run,offline=false
const dialog=$('#modal')
function toast(text){clearTimeout(timer);$('#toast').textContent=text;$('#toast').hidden=false;timer=setTimeout(()=>$('#toast').hidden=true,5000)}
function modal(title,body){$('#modalTitle').textContent=title;$('#modalBody').innerHTML=body;if(!dialog.open)dialog.showModal();dialog.scrollTop=0}
function storage(method,value){
 return new Promise((resolve,reject)=>{
  const tx=db.transaction('chats',method==='getAll'?'readonly':'readwrite')
  const store=tx.objectStore('chats')
  const req=method==='getAll'?store.getAll():store[method](value)
  tx.oncomplete=()=>resolve(req.result)
  tx.onabort=()=>reject(new Error('Browser storage is full or unavailable.'))
 })
}
async function api(url,body){
 const res=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 const data=await res.json()
 if(!res.ok)throw Error(data.error||'Could not load the workspace.')
 return data
}
function historyList(){
 const s=$('#filter').value.trim().toLowerCase()
 $('#history').innerHTML=chats.filter(c=>(c.name+' '+c.id+' '+c.turns.map(t=>t.q).join(' ')).toLowerCase().includes(s)).map(c=>
 `<div class="item ${active?.uuid===c.uuid?'active':''}"><button data-action="select" data-id="${c.uuid}" title="${esc(c.name)}">${icon('chat')}<span>${esc(c.name)}</span></button><button aria-label="Delete chat" data-action="delete" data-id="${c.uuid}" class="plain">${icon('trash')}</button></div>`).join('')||(s?'<small>No matching chats</small>':'<small>Your chats will appear here</small>')
}
const last=()=>active?.turns.at(-1)?.r
const goal=r=>({cost_per_outcome:'Cost per outcome',net_value:'Net value',max_confirmed_outcomes:'Qualifying outcomes'}[r.objective])
function shortMetric(r){
 const names=r.metric.replaceAll('_',' ').split(' ')
 return names.length>4?names.slice(-2).join(' '):names.join(' ')
}


const readerText = text=>String(text??'')
 .replace(/\b(?:the )?rollout tool (?:confirms|shows|indicates)(?: that)? /gi,'The budget check shows that ')
 .replace(/\b(?:rollout|allocation) tool\b/gi,'budget check')
 .replace(/\brecorded_comparison\b/g,'recorded comparison')
 .replace(/\bclient_brief\b/g,'campaign brief')
 .replace(/\bcreative_details\b/g,'creative review')
 .replace(/\bcheck_reference\b/g,'benchmark check')
const readable = text=>readerText(text)
 .replace(/\bad\s+(?=(?:\*\*)?ad_\d+\b)/gi,'')
 .replace(/\bad_(\d+)\b/g,'Ad $1')
 .replace(/\barm_0*(\d+)\b/g,'Group $1')
 .replace(/\b[sS]cope_(\d+)\b/g,'Placement $1')
 .replace(/\b[a-z]+(?:_[a-z]+)+\b/g,plain)
 .replace(/\s*<=\s*/g,' ≤ ').replace(/\s*>=\s*/g,' ≥ ')
const displayAd=id=>/^ad_\d+$/.test(id)?readable(id):id
const describe=r=>r.id==='custom'?readerText(r.answer):readable(r.answer)
const heading=r=>r.id==='custom'?r.headline:readable(r.headline)
const tasks={
 client_brief:['Reading the campaign brief','Reviewed the campaign brief','Looked up the client’s goal, budget and qualifying outcome.'],
 performance:['Checking ad performance','Checked ad performance','Reviewed the results available by the reporting date.'],
 recorded_comparison:['Comparing test results','Compared test results','Checked how each version performed against the campaign goal and limit.'],
 rollout:['Calculating the budget split','Calculated the budget split','Checked eligible ads, spending caps and the budget available.'],
 check_reference:['Checking the benchmark','Checked the benchmark','Checked whether the audiences, goals and measurement periods match.'],
 creative_details:['Reviewing the ad','Reviewed the ad','Checked the supplied creative and ad copy.'],
 experiment:['Assessing a follow-up test','Assessed a follow-up test','Checked whether the campaign supports a new experiment.'],
 validate:['Verifying the recommendation','Verified the allocation','The proposed amounts passed the budget, eligibility and placement checks.'],
 'Evidence check':['Checking for missing evidence','Requested more evidence','AdGrove identified a gap and asked for another check.']
}
function activityText(s){
 if(s.kind==='recorded')return [s.name==='plan'?'Recorded plan':s.name==='validated'?'Checked decision':tasks[s.name]?.[1]||plain(s.name),s.summary]
 const running=s.status==='running'
 if(s.kind==='wait')return [running?'Waiting to resume':'Resumed analysis',running?'High demand. Retrying in about '+s.args.seconds+' seconds.':'AdGrove is ready to continue.']
 if(s.kind==='model'){
  if(s.status==='failed')return ['Analysis interrupted','AdGrove could not finish this step.']
  if(running)return [s.args.round===1?'Understanding your question':'Reviewing the evidence','AdGrove is deciding what to check next.']
  const requested=(s.result?.tools||[]).map(k=>tasks[k]?.[0]).filter(Boolean)
  return requested.length?['Selected the next checks',requested.join(' · ')]:['Prepared a response','AdGrove drafted an answer using the conversation and available evidence.']
 }
 const pair=tasks[s.name]||['Checking campaign data','Checked campaign data','Reviewed the available records.']
 if(s.status==='failed')return ['Check unavailable',pair[0]+' could not be completed.']
 if(running)return [pair[0]+'…','In progress']
 if(!s.kind)return [pair[1],'Saved with an earlier conversation.']
 let value=s.result
 if(typeof value==='string'){try{value=JSON.parse(value)}catch{value=null}}
 let note=pair[2]
 if(s.name==='rollout'&&Array.isArray(value?.bookings)){
  const usd=moneyFor(s)
  const lines=value.bookings.map(b=>displayAd(b.ad_variant_id)+' · '+usd(b.allocation_usd))
  note=(lines.join('\n')||'No placements funded')+'\n'+usd(value.remaining_usd)+' remaining'
 }else if(s.name==='recorded_comparison'&&Array.isArray(value)){
  note=value.map(c=>readable(c.finding)).join('\n')||'No completed comparison was available.'
 }else if(s.name==='performance'&&Array.isArray(value)){
  note=value.map(m=>displayAd(m.ad)+' · '+m.region+' · '+(m.outcomes??'Pending')+' outcomes').join('\n')||'No delivery records were available.'
 }else if(s.name==='creative_details'&&Array.isArray(value)){
  note=value.map(m=>m.detail).join('\n')||'No matching creative was available.'
 }else if(s.name==='experiment')note=value?.proposal?.decision_rule||value?.note||note
 else if(s.name==='check_reference')note=value?.benchmark?.reason||note
 else if(s.name==='client_brief'&&s.result)note=String(s.result).replace(/^#+\s*/gm,'').replaceAll('**','')
 return [pair[1],note]
}
function activityRow(s,i){
 const [title,note]=activityText(s)
 return `<details class="activity ${esc(s.status)}" data-step="${Number(s.id??i)}" ${s.kind==='model'&&s.status==='done'?'hidden':''}><summary>
 <span class="signal">${s.status==='running'?'':icon(s.status==='failed'?'warn':'check')}</span>
 <span class="toolname">${esc(title)}</span>${icon('down')}</summary>
 <div class="step-note">${esc(note)}</div></details>`
}
function activityList(steps){
 steps=steps.filter(s=>s.kind!=='model'||s.status==='failed')
 if(!steps.length)return ''
 return `<details class="timeline"><summary>${icon('layers')} How AdGrove reached this recommendation ${icon('down')}</summary>${steps.map(activityRow).join('')}</details>`
}
function userError(error){
 const text=error.message||''
 if(/connection closed|failed to fetch|network|load failed/i.test(text))return 'The connection closed before an answer arrived. Check your connection and retry.'
 if(/quota|rate limit/i.test(text))return 'AdGrove is at capacity. Please try again later.'
 if(/Groq|provider|model call|API.key|Failed to fetch|agent|connection|server|network/i.test(text))return 'AdGrove couldn’t finish this analysis. Try again in a few minutes.'
 return text||'AdGrove couldn’t complete your request.'
}
async function agentRequest(payload,request){
 const {signal}=request
 const res=await fetch('/api/ask',{signal,method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
 if(!res.ok)throw Error('Unable to connect to the agent.')
 const reader=res.body.pipeThrough(new TextDecoderStream()).getReader()
 const stopReading=()=>reader.cancel().catch(()=>{})
 signal.addEventListener('abort',stopReading,{once:true})
 let buf=''
 try{
 while(true){
  const {value,done}=await reader.read()
  signal.throwIfAborted()
  buf+=done?'\n':value
  const lines=buf.split('\n')
  buf=lines.pop()
  for(const line of lines){
   if(!line.trim())continue
   let event
   try{event=JSON.parse(line)}catch{throw Error('The response was interrupted. Retry the question.')}
   if(event.type==='error')throw Error(event.error)
   if(event.type==='answer'&&event.result)return event.result
   if(event.type!=='step')continue
   const area=$('#live'),s=event.step
   s.currency=payload.upload?.currency
   $('#currentStep').textContent=activityText(s)[0]
   const old=area.querySelector('[data-step="'+s.id+'"]')
   const nearEnd=$('#scroll').scrollHeight-$('#scroll').scrollTop-$('#scroll').clientHeight<110
   if(old){
    const open=old.open
    old.outerHTML=activityRow(s)
    area.querySelector('[data-step="'+s.id+'"]').open=open
   }else area.querySelector('.timeline').insertAdjacentHTML('beforeend',activityRow(s))
   if(nearEnd)$('#scroll').scrollTop=$('#scroll').scrollHeight
  }
  if(done)throw Error('The connection closed before an answer arrived. Retry the question.')
 }
 }finally{signal.removeEventListener('abort',stopReading);await stopReading()}
}

function testNotes(r){
 return (r.comparisons||[]).filter(t=>t.status==='proposed').map(t=>{
  const cost=t.estimated_cost_usd
  const notes=[cost==null?'Cost pending':usd(cost)+' estimated',
   'Separate proposal · No additional spend booked',
   ...(t.media_per_arm_usd==null?[]:[usd(t.media_per_arm_usd)+' per group × 2 + '+usd(t.setup_usd)+' setup']),
   ...(t.available_for_test_usd==null?[]:[usd(t.available_for_test_usd)+' available'+(t.shortfall_usd>0?' · '+usd(t.shortfall_usd)+' short':'')]),
   t.fits_inventory===false?'Insufficient audience':null,
   t.result_date?'Results '+date(t.result_date)+(t.fits_deadline===false?' · After deadline':''):null,
   ...(t.arms||[]),t.decision_rule,t.quote_source_id?'Quote '+t.quote_source_id:null]
  return notes.filter(Boolean).map(x=>r.id==='custom'?x:readable(x)).join('\n')
 })
}
function holdReason(m){
 if(m.secondary.meets_limit===false)return 'Outside the campaign limit'
 if(m.secondary.value==null||m.primary.value==null)return 'Evidence pending'
 if(m.reason==='Higher-ranked booking consumed available room')return 'A higher-ranked placement used the available capacity.'
 return m.reason==='Projected booking'?'No allocation recommended':readable(m.reason)
}
function factTable(r){
 const usd=moneyFor(r)
 const rows=r.placements
 if(!rows.length)return ''
 const primary=esc(goal(r)||'Outcome')
 const metric=esc(plain(r.metric).replace(/^./,x=>x.toUpperCase()))
 const limit=esc(readable(r.condition))
 return `<section class="compare" aria-label="Ad comparison">
 <div class="cardhead"><strong>${icon('chart')} Ad comparison</strong><small>${rows.length} placement${rows.length===1?'':'s'}</small></div>
 <div class="criteria"><span>Required <b>${limit}</b></span><span>Evidence through ${date(r.date)}</span></div>
 <div class="ad-grid headings" aria-hidden="true"><span>Ad</span><span>${primary}</span><span>${metric}</span><span>Allocation</span></div>
 ${rows.map(m=>{
  const {primary:p,secondary:s}=m
  const ok=s.value==null?null:s.meets_limit
  const value=p.value==null?'Pending':p.unit==='USD'?usd(p.value):p.value
  return `<dl class="ad-grid placement">
   <div class="identity"><dt>Ad</dt><dd>${esc(displayAd(m.ad))}<small>${esc(m.region)}</small></dd></div>
   <div><dt>${primary}</dt><dd>${esc(value)}</dd></div>
   <div><dt>${metric}</dt><dd class="${ok==null?'':ok?'good':'bad'}">${s.value==null?'Pending':esc(s.value)+'%'} ${ok==null?'':icon(ok?'check':'warn')+'<span class="visually-hidden">'+(ok?'Meets limit':'Outside limit')+'</span>'}</dd></div>
   <div class="allocation"><dt>Allocation</dt><dd><span class="badge ${m.booked?'':'hold'}">${m.booked?usd(m.booked):'Hold'}</span></dd></div>
   ${m.booked?'':'<div class="reason"><dt>Reason for hold</dt><dd>'+esc(holdReason(m))+'</dd></div>'}
  </dl>`
 }).join('')}
 <div class="summary"><span>Allocated <b>${usd(r.budget-r.remaining)}</b></span><span>Remaining <b>${usd(r.remaining)}</b></span></div></section>`
}
function turn(t,i){
 const r=t.r
 if(r?.plan)return planTurn(t,i)
 return `<article class="turn"><div class="question">${esc(t.q)}</div>
 <div class="byline"><span class="mark">${logo}</span><b>AdGrove</b><small>${r?(r.scenario?'Budget scenario':r.recorded?'Saved scored run':'Campaign analysis')+(t.seconds?' · '+t.seconds+'s':''):'Analyzing your campaign…'}</small></div>
 ${r?`<div class="response">${activityList(r.toolSteps)}<h2>${esc(heading(r))}</h2><p>${esc(t.change?t.change+'\n'+describe(r):describe(r)).replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>')}</p>
 ${['brief','test','creative'].includes(r.intent)?'':factTable(r)}
 ${recordedNotes(r)}${testNotes(r).map(note=>'<details class="proposal"><summary>Proposed test · '+esc(note.split('\n')[0])+'</summary><div class="copy">'+esc(note.slice(note.indexOf('\n')+1))+'</div></details>').join('')}
 <div class="links">${[['sources','book',r.evidence.length+' sources'],['copy','copy','Copy'],['export','download','Save report']].map(([a,ic,label])=>`<button class="link" data-action="${a}" data-index="${i}">${icon(ic)} ${label}</button>`).join('')}</div></div>`:'<div id="live" class="response"></div>'}</article>`
}
function inspector(r){
 const usd=moneyFor(r)
 const field=(ic,name,value)=>`<div class="field"><small>${icon(ic)} ${name}</small>${esc(value)}</div>`
 const pct=r.budget?Math.round((r.budget-r.remaining)/r.budget*100):0
 $('#inspector').innerHTML=`<div class="inspector-title"><h3>Campaign context</h3><button class="mobile plain" aria-label="Close campaign details" data-action="panel">${icon('close')}</button></div>
 <div class="asset">${r.image?`<img src="/${esc(r.image)}" alt="${esc(r.brand)} campaign creative">`:''}
 <div><small>${esc(r.brand)} · ${r.id==='custom'?'Uploaded campaign':'Campaign brief'}</small><h3>${esc(r.title.split(' · ').slice(1).join(' · ')||r.title)}</h3></div></div>
 <div class="section"><h3>Scenario budget</h3><div class="between"><span class="big">${usd(r.budget)}</span><small>${r.currency==='INR'?'INR':'USD'}</small></div>
 <div class="track"><div style="width:${pct}%"></div></div><div class="between"><small>${pct}% allocated</small><small>${usd(r.remaining)} left</small></div></div>
 <div class="section"><h3>Decision criteria</h3>
 ${field('target','Goal',goal(r)+' · '+plain(r.outcome))}
 ${field('shield','Constraint',readable(r.condition))}
 ${field('pin','Market',r.settings.region||r.regions.join(', ')||'No eligible market')}
 ${field('calendar','Evidence through',date(r.date))}</div>
 <button class="inspectLink" data-action="brief">View original brief ${icon('right')}</button>
 <button class="inspectLink" data-action="reset">Reset assumptions ${icon('right')}</button>`
}
function welcome(){
 const cards=[
  ['library','chart','Analyze an existing campaign','Compare performance and allocate budget using available evidence.'],
  ['upload','upload','Add a campaign','Import settled results for an existing campaign.'],
  ['plan','target','Plan a new campaign','Design a pilot without historical data.']
 ]
 return `<section class="welcome"><span class="mark">${logo}</span>
 <h1>Where should your next <em>marketing dollar go?</em></h1>
 <p>Compare ads, explore budget changes and see what drives each recommendation.</p>
 <div class="choices">${cards.map(([action,symbol,title,desc])=>`<button class="choice" data-action="${action}">
 <span class="card-icon">${icon(symbol)}</span>${icon('right')}<b>${title}</b><small>${desc}</small></button>`).join('')}</div><button class="link plan-entry" data-action="example">Try a Nike analysis</button></section>`
}
function render(){
 const r=last()?.plan?null:last()
 historyList()
 $('#title').textContent=active?.name||'New chat'
 $('#mode').innerHTML=`<i class="dot"></i> ${available?'AdGrove AI':'Unavailable'}`
 $('#privacy').textContent='AI can make mistakes. Review recommendations and sources before committing spend.'
 if(preview)$('#mode').textContent='Demo workspace'
 if(offline){
  $('#mode').textContent='Offline'
  $('#privacy').innerHTML='Campaigns unavailable. Saved chats remain readable. <button data-action="reconnect">Reconnect</button>'
 }
 $('#context').innerHTML=icon('layers')+esc(last()?.brand||'Select campaign')+icon('down')
 $('#messages').innerHTML=active?active.turns.map(turn).join(''):welcome()
 $('#conversation').classList.toggle('empty',!active)
 $('#question').placeholder=active?'Ask a follow-up…':'Ask AdGrove a campaign question…'
 $('#inspector').hidden=!r
 $('header [data-action=panel]').hidden=!r
 if(r)inspector(r);else $('#inspector').innerHTML=''
 if(active?.plan)$('#question').placeholder='Update the proposal or import results...'
 const prompts=r?['Compare the ads',`What if the budget is ${moneyFor(r)(r.budget+100)}?`,r.id==='custom'?'Show evidence':'What should we test next?']:[]
 $('#suggestions').innerHTML=prompts.map(p=>`<button class="suggest" data-action="prompt">${esc(p)}</button>`).join('')
 $('#question').disabled=busy||offline
 $('.send').disabled=busy||offline
}
function scrollTurn(){requestAnimationFrame(()=>{const s=$('#scroll');const t=$('.turn:last-child');if(t)s.scrollTop=t.offsetTop-$('#messages').offsetTop})}
async function ask(q,source=active){
 if(busy||offline||!q.trim())return
 if(!source)return library()
 busy=true
 if(dialog.open)dialog.close()
 const request=run=new AbortController()
 const started=performance.now()
 const elapsed=()=>Math.max(1,Math.ceil((performance.now()-started)/1000))
 const contextTurns=source.turns.slice(source.boundary||0)
 const previous=contextTurns.at(-1)?.r
 $('#conversation').classList.remove('empty')
 const pending={q}
 let failed=null
 $('#messages').innerHTML=source.turns.map(turn).join('')+turn(pending,source.turns.length)
 scrollTurn()
 $('#question').disabled=true;$('.send').disabled=true
 $('#live').innerHTML='<details class="timeline" open><summary><span id="currentStep" role="status">Connecting…</span>'+icon('down')+'</summary></details>'
 $('#suggestions').innerHTML='<span id="elapsed" role="timer">0s</span><button class="suggest" data-action="stop">Stop waiting</button>'
 const clock=setInterval(()=>$('#elapsed').textContent=elapsed()+'s',1000)
 $('#inspector').hidden=true
 $('header [data-action=panel]').hidden=true
 try{
  const history=contextTurns.slice(-3).map(t=>({question:t.q,answer:t.r.answer.slice(0,320),settings:JSON.stringify({budget:t.r.budget,limit:t.r.limit,region:t.r.settings.region,bookings:t.r.row.allocations_json})}))
  const before=previous
  const r=await agentRequest({message:q.trim(),id:source.id,upload:source.upload,settings:previous?.settings||{},history},request)
  request.signal.throwIfAborted()
  run=null
  document.querySelectorAll('[data-action=stop]').forEach(b=>b.disabled=true)
  for(const step of r.toolSteps)step.currency=r.currency
  const usd=moneyFor(r)
  let change=''
  if(before&&JSON.stringify(before.settings)!==JSON.stringify(r.settings)){
   const changes=[]
   if(before.budget!==r.budget)changes.push('Budget '+usd(before.budget)+' → '+usd(r.budget))
   if(before.limit!==r.limit)changes.push('Limit '+before.limit+'% → '+r.limit+'%')
   const funded=x=>x.placements.filter(p=>p.booked).map(p=>displayAd(p.ad)+' '+usd(p.booked)).join(', ')||'no bookings'
   if(funded(before)!==funded(r))changes.push(funded(before)+' → '+funded(r))
   change=changes.join(' · ')
  }
  const c={...source,updated:Date.now(),turns:[...source.turns,{q,r,change,seconds:elapsed()}]}
  c.name=c.name||r.brand+' · '+(r.settings.region||r.regions[0]||'Analysis')
  await storage('put',c)
  chats=[c,...chats.filter(t=>t.uuid!==c.uuid)]
  if(active&&active.uuid!==c.uuid)drafts.set(active.uuid,input.value)
  drafts.delete(c.uuid)
  if(!active)drafts.delete('welcome')
  active=c
  $('#question').value='';$('#question').style.height='auto'
 }catch(err){
  failed=request.signal.aborted?'Stopped waiting. Work already sent may still finish on the server.':userError(err)
 }finally{
  clearInterval(clock)
  run=null
  $('#suggestions').replaceChildren()
  busy=false
  if(failed){
   $('#question').disabled=false;$('.send').disabled=false
   $('.turn:last-child .byline small').textContent='Analysis paused · '+elapsed()+'s'
   $('#currentStep').textContent='Activity before interruption'
   $('#live .timeline').open=true
   $('#live').querySelectorAll('.running').forEach(el=>el.remove())
   $('#live').insertAdjacentHTML('beforeend','<p class="error">'+esc(failed)+'</p><button class="link" data-action="retry">Retry question</button>')
   $('[data-action=retry]').onclick=e=>{e.stopPropagation();ask(q,source)}
  }else render()
  scrollTurn()
 }
}

// Keep imported sources addressable after switches without passing them in chat history.
function localCampaigns(){
 const entries=savedImports.concat(chats.flatMap(chat=>[
  ...(chat.sources||[]),
  ...(chat.upload?[{uuid:chat.uuid,upload:chat.upload}]:[]),
  ...(chat.plan?[{uuid:chat.uuid,plan:chat.plan}]:[])
 ]))
 const unique=new Map()
 for(const entry of entries){
  const key=JSON.stringify(entry.plan||entry.upload)
  if(entry.uuid===active?.uuid||!unique.has(key))unique.set(key,entry)
 }
 return [...unique.values()]
}
function archivedSources(next){
 const sources=[...(active?.sources||[])]
 if(active?.upload||active?.plan)sources.push({uuid:crypto.randomUUID(),upload:active.upload,plan:active.plan})
 return sources.filter(c=>c.upload!==next||!next)
}
function resumeCampaign(id,q){
 const c=localCampaigns().find(c=>c.uuid===id)
 if(c?.plan)return planForm(q,c.plan)
 if(c?.upload)return start('custom',q||'How should we allocate this campaign budget?',c.upload)
}
function start(id,q,upload){
 return ask(q,{uuid:active?.uuid||crypto.randomUUID(),id,upload,sources:archivedSources(upload),turns:active?.turns||[],boundary:active?.turns.length||0})
}
function normalizeName(value){
 return value.toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim()
}
function resolveCampaign(q){
 const text=' '+normalizeName(q)+' '
 const has=v=>v&&text.includes(' '+normalizeName(v)+' ')
 const code=q.match(/\bcase[_ -]?(\d+)\b/i)
 if(code)return {matches:catalog.filter(c=>c.id==='case_'+Number(code[1])),saved:[]}
 const saved=localCampaigns().filter(c=>has((c.upload||c.plan).name))
 let matches=catalog.filter(c=>(has(c.brand)&&!(c.brand==='Target'&&/\btarget (?:market|audience|customers|region|goal|cost)\b/i.test(q)))||has(c.campaign))
 if(!matches.length&&!saved.length){
  const stem=w=>w.replace(/s$/,'')
  const terms=new Set(normalizeName(q).split(' ').filter(w=>w.length>3).map(stem))
  const product=normalizeName(q).match(/(?:^| )(?:my |our |the )?([a-z0-9]+) campaign\b/)
  if(product&&!/^(this|your|current|existing|that|same|marketing|latest|new|the|our|selected|another|different|an|a|my)$/.test(product[1])){
   matches=catalog.filter(c=>normalizeName(c.product||'').split(' ').map(stem).includes(stem(product[1])))
  }
  if(!matches.length)matches=catalog.filter(c=>new Set(normalizeName(c.title).split(' ').filter(w=>terms.has(w))).size>=2)
 }
 const identified=matches.length>0
 const regions=[...new Set(catalog.flatMap(c=>c.regions))].filter(has)
 if(regions.length)matches=matches.filter(c=>c.regions.some(v=>regions.includes(v)))
 const exact=matches.filter(c=>normalizeName(c.question)===normalizeName(q))
 return {matches:exact.length?exact:matches,saved,identified}
}
function studio(){
 planForm(input.value,active?.plan)
 $('#creative').open=true
 $('#creative').scrollIntoView({block:'start'})
}
async function classifyQuestion(button){
 const q=input.value.trim()
 button.disabled=true
 button.textContent='Identifying the request...'
 try{
  const intent=await api('/api/intent',{message:q,consent:true})
  if(!button.isConnected||!dialog.open||input.value.trim()!==q)return
  if(intent.action==='plan')return planForm(q)
  if(intent.action==='import')return upload()
  if(intent.action==='creative')return studio()
  if(intent.action==='analyze'&&intent.search){
   const {matches,saved}=resolveCampaign(intent.search)
   if(matches.length+saved.length)return library(matches,saved)
  }
  button.textContent='No confirmed match. Choose an option below.'
 }catch{button.textContent='Unable to classify. Choose an option below.'}
}
function missing(q){
 modal('Campaign not identified',`<p class="copy">${esc(q)}</p>
 <p>I couldn't match this request to an available brief. Performance, costs and conversion rates are unknown. Public research is unavailable.</p>
 <button class="link" data-action="intent">Share this question with Groq to identify the workflow</button>
 <button class="choice" data-action="library"><b>Search campaigns</b><p>Check a different product or client name.</p></button>
 <button class="choice" data-action="upload"><b>Import campaign data</b><p>Analyze a CSV of settled results.</p></button>
 <button class="choice" data-action="plan"><b>Create a campaign strategy</b><p>Add a brief and creatives. Propose a controlled test.</p></button>`)
}
function experimentList(){
 const plans=chats.flatMap(c=>c.turns.map((t,index)=>({c,index,r:t.r}))).filter(x=>x.r.plan)
 const recorded=savedResults().filter(x=>x.r.comparisons?.length)
 modal('Experiments','<button class="primary" data-action="plan">Plan an experiment</button>'+
  '<div class="collection-tabs"><button class="link" id="showPlans" aria-pressed="true">Proposals ('+plans.length+')</button>'+
  '<button class="link" id="showComparisons" aria-pressed="false">Comparisons ('+recorded.length+')</button></div><div id="testLibrary"></div>')
 function show(isPlan){
  $('#showPlans').setAttribute('aria-pressed',isPlan)
  $('#showComparisons').setAttribute('aria-pressed',!isPlan)
  mountSaved('#testLibrary',isPlan?plans:recorded,x=>isPlan?
   [x.r.status||'Proposed',x.r.plan.market,x.r.plan.days+' days'].join(' / '):
   x.r.comparisons.map(t=>t.status==='proposed'?'Proposed test':'Recorded comparison').join(', '),
   isPlan?'Search proposals':'Search comparisons')
 }
 $('#showPlans').onclick=()=>show(true)
 $('#showComparisons').onclick=()=>show(false)
 show(true)
}
async function reports(a){
 const audit=a==='audit'
 modal(audit?'Evaluation & audit':'Reports & exports','<p role="status" id="reportStatus">Checking scored files…</p>')
 const status=$('#reportStatus')
 try{
  const response=await fetch(audit?'/evaluation.md':'/output.csv')
  if(!response.ok)throw Error()
  if(!status.isConnected)return
  status.textContent=audit?(await response.text()).split('\n')[2]:'Scored campaign allocations · CSV'
  status.insertAdjacentHTML('afterend',audit?'<a href="/evaluation.md" target="_blank" rel="noopener">Read all evaluator verdicts</a>':'<a href="/output.csv" download="output.csv">Download output.csv</a>')
 }catch{status.textContent='Scored file unavailable. Run the scored workflow first.'}
 const r=last()
 if(status.isConnected&&audit){
  status.insertAdjacentHTML('afterend',auditControls())
  bindAudit()
 }
 if(status.isConnected&&!audit){
  status.insertAdjacentHTML('afterend',reportControls())
  bindReports()
 }
 if(status.isConnected&&audit){
  status.parentElement.insertAdjacentHTML('beforeend','<h3>Saved analysis traces</h3><div id="savedTraces"></div>')
  mountSaved('#savedTraces',savedResults(),x=>x.r.toolSteps.length+' recorded steps','Search saved traces')
 }
 if(status.isConnected&&audit&&r&&!r.plan)status.insertAdjacentHTML('afterend',activityList(r.toolSteps))
}

function route(q){
 if(!q.trim()||busy||offline)return
 if(/^\s*(switch|change|choose|select|browse)\s+(?:the )?campaigns?\s*\??$/i.test(q))return library()
 if(/^evaluate (?:this|the current)/i.test(q))return reports('audit')
 if(/^generate (?:a |the )?(?:client |campaign )?report/i.test(q))return reports('reports')
 if(/^compare (?:the )?creatives/i.test(q)&&catalog.some(c=>c.id===active?.id))return campaignView(active.id,true)
 if(/^preview (?:a |the )?budget/i.test(q))return scenarioForm()
 if(/\b(?:plan|create|launch|design|build|start)\s+(?:a\s+)?new\b|without (?:historical )?data|no (?:prior |previous |historical )?(?:advertising |performance )?(?:data|history|results)|launching (?:a |my )?new/i.test(q))return planForm(q)
 if(/\b(?:import|upload)\b/i.test(q))return /creative|image|video|brief/i.test(q)?planForm(q,active?.plan):upload(active?.plan)
 const {matches,saved,identified}=resolveCampaign(q)
 const current=matches.some(c=>c.id===active?.id)||saved.some(c=>c.uuid===active?.uuid)
 if(current&&!/\bswitch\b/i.test(q)&&matches.every(c=>c.campaign===catalog.find(x=>x.id===active.id)?.campaign)&&!saved.some(c=>c.uuid!==active.uuid))return active.plan?planForm(q,active.plan):ask(q)
 if(matches.length+saved.length===1)return saved.length?resumeCampaign(saved[0].uuid,q):start(matches[0].id,q)
 if(matches.length+saved.length)return library(matches,saved)
 const different=/\bswitch\b|\bcase[_ -]?\d+|\S+['\u2019]s\s+(?:current\s+)?(?:marketing\s+)?campaign/i.test(q)
 const named=/\b(?:analy[sz]e|review|investigate|optimi[sz]e)\s+(?!this|our|my|the|ad\b|these|both|it\b|results|performance|creative|budget|outcomes|spend|data|cost)[a-z][\w-]+/i.test(q)
 const campaign=/\b(?!(?:this|the|our|my|that|current|selected|same|existing|your)\b)[a-z][\w-]*\s+(?:marketing\s+)?campaign\b/i.test(q)
 if(active&&!identified&&!different&&!named&&!campaign&&!/\b(?:campaign|campaigns)\s+(?:for|of|by)\s+(?!this|our|the|my)\w+/i.test(q)){
  return active.plan?planForm(q,active.plan):ask(q)
 }
 if(/^(?:show|browse|list|select|find|choose).*campaigns?\??$/i.test(q))return library()
 missing(q)
}




// Drafts stay in this browser. Only explicitly approved JPEG samples leave it.
function amountHint(q){
 const m=q.match(/(₹|INR|USD|\$)\s*([\d,]+(?:\.\d+)?)\s*(lakhs?|crores?)?/i)
 if(!m)return {}
 return {currency:/₹|inr/i.test(m[1])?'INR':'USD',budget:Number(m[2].replaceAll(',',''))*(m[3]?(/^l/i.test(m[3])?100000:10000000):1)}
}
function pilot(d){
 const cents=v=>/^\d{1,9}(?:\.\d{1,2})?$/.test(v)?Math.round(Number(v)*100):0
 const cap=cents(d.pilot),total=cents(d.budget)
 if(cap<2||cap>total||total>1e10)throw Error('Set a pilot cap between 0.02 and the total budget (maximum 100 million).')
 const arm=Math.floor(cap/2)
 const video=/video|mp4/i.test(d.assets)&&!/\b(no|without)\s+video/i.test(d.assets)
 const strategy=/^(none|no assets)$/i.test(d.assets.trim())?'Create two otherwise identical ads for '+d.name+'. Use a product headline in A and an audience use case in B. Confirm production feasibility before launch.':video?'Keep the original opening in A. In B, lead with a product demonstration. Leave subsequent footage identical.':
 /call to action|\bcta\b/i.test(d.visual+' '+d.brief+' '+d.question)?'Keep the original call to action in A. Try a single action verb in B with the same landing page.':
 'Use the product name as the headline in A. Test a specific use case in B. Keep the artwork identical.'
 const channels=[...new Set(d.channels.split(/,|;|\s+and\s+/i).map(x=>x.trim()).filter(Boolean))]
 if(!channels.length||channels.length>8)throw Error('Choose one to eight channels separated by commas.')
 const names=[...channels]
 if(d.creativeShare==='yes')names.push('Creative variation test')
 const weights=d.weights?.trim()?d.weights.split(',').map(x=>Number(x.trim())):names.map(()=>1)
 if(weights.length!==names.length||weights.some(w=>!Number.isInteger(w)||w<=0||w>1000))throw Error('Enter one positive whole weight per test in order, including the creative test if selected.')
 const sum=weights.reduce((a,b)=>a+b,0)
 const parts=names.map((name,i)=>({name,amount:2*Math.floor(cap*weights[i]/sum/2)}))
 if(parts.some(p=>!p.amount))throw Error('Increase the cap so each test can fund two arms.')
 const used=parts.reduce((n,p)=>n+p.amount,0)
 return {plan:d,id:'draft',brand:d.name,arm:arm/100,reserve:(total-used)/100,strategy,parts}
}
function budgetChart(r,money){
 const rows=[...r.parts,{name:'Reserved pending results',amount:Math.round(r.reserve*100)}]
 const total=rows.reduce((a,b)=>a+b.amount,0)
 return '<div class="pilot-chart"><strong>Proposed budget &middot; '+money(total/100)+'</strong><div class="pilot-bar" aria-hidden="true">'+
 rows.map(x=>'<i style="flex:'+x.amount+'"></i>').join('')+'</div>'+
 rows.map((x,i)=>'<div class="pilot-row"><span>'+esc(x.name)+(i<r.parts.length?' &middot; '+money(x.amount/200)+' per arm':'')+'</span><b>'+money(x.amount/100)+'</b></div>').join('')+'</div>'

}
function editExperiment(r,index){
 const chat=active
 const lifecycle=['Proposed','Approved for external testing','Running externally','Awaiting settled results']
 modal('Update experiment status','<form id="experimentStatus"><label>Status<select name="status">'+
  lifecycle.map(x=>'<option>'+esc(x)+'</option>').join('')+'</select></label><button class="primary">Save status</button></form>')
 const f=$('#experimentStatus')
 f.elements.status.value=r.status||'Proposed'
 f.onsubmit=async e=>{
  e.preventDefault()
  const updated={...chat,turns:chat.turns.map((t,i)=>i===Number(index)?{...t,r:{...r,status:f.elements.status.value,statusAt:new Date().toISOString()}}:t)}
  try{
   await storage('put',updated)
   chats=chats.map(c=>c.uuid===updated.uuid?updated:c)
   openSaved(updated,Number(index))
  }catch(error){toast(userError(error))}
 }
}
function planTurn(t,i){
 const {plan:d,arm,reserve,strategy}=t.r
 const money=n=>new Intl.NumberFormat(d.currency==='INR'?'en-IN':'en-US',{style:'currency',currency:d.currency}).format(n)
 return `<article class="turn"><div class="question">${esc(t.q)}</div>
 <div class="byline"><span class="mark">${logo}</span><b>AdGrove</b><small>Experiment proposal · No historical results</small></div>
 <section class="draft"><small>HYPOTHESIS &middot; ${esc(t.r.status||'Proposed')}</small><h2>${esc(d.campaignName||d.name)}</h2>
 <p>${esc(d.market)} · ${esc(d.audience)} · ${esc(d.channels)} · ${esc(d.days)} days</p>
 ${t.r.parts?budgetChart(t.r,money):` <div class="between"><strong>${money(arm)} per variant × 2</strong><span>${money(reserve)} reserved</span></div>`}
 <p>${esc(strategy)}</p><p>Within each test, randomize eligible users equally in a single placement. Use separate audiences across tests. Run any creative variation test in one eligible channel. Hold audience, offer and timing fixed. Respect these restrictions: ${esc(d.constraints)}.</p>
 <strong>Decision rule</strong><p>Compare cost per ${esc(d.outcome)} after outcomes settle. ${d.maxCost?'Require cost per outcome at or below '+money(+d.maxCost)+'. ':''}${d.metric?'Require '+esc(d.metric)+' '+esc(d.operator)+' '+esc(d.limit)+'%.':''} These are hypotheses. Spending requires approval. Before launch, confirm production costs fit separately, set a minimum sample and choose a meaningful improvement. Hold if results are inconclusive.</p>
 <details><summary>Brief and collection checklist</summary><p>${esc(d.brief)} · ${esc(d.assets)}</p><p>Track ad, market, spend, qualifying outcomes, guardrail counts, reporting date and remaining placement cap. Use only eligible settled rows.</p>
 ${d.visual?'<p class="copy">Reviewed visual notes · '+esc(d.visual)+'</p>'+ (d.frames||[]).map(x=>'<small>Sample at '+esc(x.ms)+' ms &middot; '+esc(x.sha256.slice(0,12))+'</small> ').join(''):''}</details>
 <div class="links"><button class="link" data-action="editPlan" data-index="${i}">Edit proposal</button><button class="link" data-action="experimentStatus" data-index="${i}">Update test status</button><button class="link" data-action="results" data-index="${i}">Import settled results</button></div></section></article>`
}
function planForm(question='',prior={}){
 const d={...prior,...amountHint(question),question:question||prior.question||''}
 const field=(key,title,type='text',attrs='')=>`<label>${title}<input name="${key}" value="${esc(d[key])}" type="${type}" required maxlength="90" ${attrs}></label>`
 modal('Plan a controlled experiment',`<p>Local draft · No performance assumed. You set the maximum pilot spend.</p><form id="pilot">
 <div class="fields">
 ${field('name','Product or service')}${field('outcome','Minimize cost per…')}
 ${field('market','Market')}${field('audience','Audience')}
 ${field('channels','Eligible channels')}${field('days','Duration in days','number','min="1" max="365"')}
 <label>Currency<select name="currency"><option>USD</option><option>INR</option></select></label>
 ${field('budget','Total available','number','min=".02" step=".01"')}
 ${field('pilot','Pilot cap','number','min=".02" step=".01"')}${field('metric','Guardrail metric')}
 <label class="wide">Optional campaign name<input name="campaignName" maxlength="90"></label>
 <label>Additional creative test<select name="creativeShare"><option value="no">No</option><option value="yes">Yes, within pilot cap</option></select></label>
 <label>Optional test weights<input name="weights" placeholder="Equal by default" maxlength="48"></label>
 <small class="wide">Separate channels with commas. Weights follow channel order, then the optional creative test. For example, 3,2,1. Rounding stays in reserve.</small>
 <label class="wide">Maximum acquisition cost per outcome (instead of or alongside a percentage limit)<input type="number" name="maxCost" min=".01" step=".01" max="100000000"></label>
 <label>Requirement<select name="operator"><option value="<=">At most</option><option value=">=">At least</option></select></label>
 ${field('limit','Limit (%)','number','min="0" max="100" step=".01"')}
 ${field('constraints','Business constraints')}${field('assets','Available assets or none')}
 <label class="wide">Optional brief (.txt)<input id="briefFile" type="file" accept=".txt,text/plain"></label><label class="wide">Brief and advertising copy<textarea name="brief" rows="3" maxlength="2000">${esc(d.brief??question)}</textarea></label>
 </div>
 <details id="creative"><summary>Inspect an image or MP4</summary>
 <input type="file" id="asset" accept="image/png,image/jpeg,image/webp,video/mp4">
 <div id="frames"></div>
 <label><input type="checkbox" id="consent"> I authorize sharing the preview frames with Groq for visual analysis. No audio is sent.</label>
 <button type="button" class="link" id="inspect" disabled>Inspect preview</button>
 <p role="status" id="progress"></p>
 <label>Check against the preview and correct any errors<textarea name="visual" rows="5" maxlength="2000">${esc(d.visual)}</textarea></label>
 <label><input type="checkbox" id="review"> I verified the visual notes</label></details>
 <div class="error" role="alert" id="planError"></div><button class="primary">Save experiment proposal</button></form>`)
 const f=$('#pilot')
 for(const k of ['campaignName','weights','maxCost','creativeShare'])if(d[k])f.elements[k].value=d[k]
 f.elements.currency.value=d.currency||'USD'
 f.elements.operator.value=d.operator||'<='
 f.querySelector('#briefFile').onchange=async e=>{
  const file=e.target.files[0]
  if(!file)return
  const error=f.querySelector('#planError')
  if(!/\.txt$/i.test(file.name)||file.size>8000){error.textContent='Use a brief text file up to 8 KB.';return}
  const text=await file.text()
  if(text.length>2000){error.textContent='Use up to 2,000 characters.';return}
  f.elements.brief.value=text;error.textContent=''
 }
 f.elements.metric.required=f.elements.limit.required=false
 f.refs=d.frames||[]
 bindVision(f)
 f.onsubmit=async e=>{
  e.preventDefault()
  const data={...Object.fromEntries(new FormData(f)),question:d.question,frames:f.refs||[]}
  if(!data.maxCost&&(!data.metric||!data.limit)||Boolean(data.metric)!==Boolean(data.limit)){
   $('#planError').textContent='Enter a percentage metric and limit together or provide a maximum cost per outcome.'
   return
  }
  if(Object.values(data).some(v=>typeof v==='string'&&v&&!v.trim())){$('#planError').textContent='Remove blank values.';return}
  if(data.visual&&!$('#review').checked){$('#creative').open=true;$('#planError').textContent='Verify or remove the visual notes first.';return}
  try{
   const r=pilot(data)
   const c={uuid:active?.uuid||crypto.randomUUID(),id:'draft',sources:active?.plan?.name===data.name?active.sources:archivedSources(),name:data.name,plan:data,updated:Date.now(),
    turns:[...(active?.turns||[]),{q:question||'Plan '+data.name,r}]}
   await storage('put',c)
   chats=[c,...chats.filter(v=>v.uuid!==c.uuid)]
   dialog.close();active=c;input.value='';input.oninput();render();scrollTurn()
  }catch(err){$('#planError').textContent=err.message}
 }
}

async function sampleCreative(file){
 if(!file||file.size>30000000||!['image/png','image/jpeg','image/webp','video/mp4'].includes(file.type))throw Error('Use a JPG, PNG, WebP or MP4 up to 30 MB.')
 const movie=file.type==='video/mp4',el=document.createElement(movie?'video':'img')
 const url=URL.createObjectURL(file)
 const wait=event=>new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>reject(Error('Preview timed out.')),12000)
  el.onerror=()=>{clearTimeout(timer);reject(Error('Cannot decode this asset.'))}
  el['on'+event]=()=>{clearTimeout(timer);resolve()}
 })
 try{
  const ready=wait(movie?'loadeddata':'load')
  el.muted=true;el.src=url;await ready
  if(movie&&!(el.duration>0&&el.duration<=3600))throw Error('Choose a clip up to one hour.')
  const w=el.videoWidth||el.naturalWidth,h=el.videoHeight||el.naturalHeight
  const canvas=document.createElement('canvas'),scale=Math.min(1,960/Math.max(w,h))
  canvas.width=Math.max(1,w*scale);canvas.height=Math.max(1,h*scale)
  const frames=[]
  for(const time of movie?[0,el.duration/2,el.duration*.9]:[0]){
   if(time){const seek=wait('seeked');el.currentTime=time;await seek}
   canvas.getContext('2d').drawImage(el,0,0,canvas.width,canvas.height)
   frames.push({ms:Math.round(time*1000),jpeg:canvas.toDataURL('image/jpeg',.8).split(',')[1]})
  }
  return frames
 }finally{URL.revokeObjectURL(url)}
}
function bindVision(f){
 const file=f.querySelector('#asset'),progress=f.querySelector('#progress'),preview=f.querySelector('#frames')
 const consent=f.querySelector('#consent'),button=f.querySelector('#inspect'),review=f.querySelector('#review')
 const notes=f.elements.visual,save=f.querySelector('.primary')
 let frames=[]
 notes.oninput=()=>review.checked=false
 file.onchange=async()=>{
  frames=[];f.refs=[];consent.checked=false;review.checked=false;button.disabled=true;notes.value='';preview.replaceChildren()
  file.disabled=true;progress.textContent='Preparing local preview…'
  try{
   frames=await sampleCreative(file.files[0])
   preview.innerHTML=frames.map(x=>'<div><img alt="Sample" src="data:image/jpeg;base64,'+x.jpeg+'"><small>'+x.ms+' ms</small></div>').join('')
   progress.textContent='Preview ready. Samples may miss details.'
   button.disabled=false
  }catch(e){progress.textContent=e.message}finally{file.disabled=false}
 }
 button.onclick=async()=>{
  if(!consent.checked){progress.textContent='Confirm sharing the preview first.';return}
  button.disabled=file.disabled=save.disabled=true;review.checked=false;notes.readOnly=review.disabled=true
  progress.textContent='Inspecting '+frames.length+' visual sample(s)…'
  try{
   const result=await api('/api/vision',{frames,consent:true})
   f.refs=result.frames||[]
   notes.value=result.observation
   progress.textContent='Visual notes ready. Check the details before saving.'
  }catch(e){progress.textContent=userError(e)}
  finally{button.disabled=file.disabled=save.disabled=notes.readOnly=review.disabled=false;consent.checked=false}
 }
}

function library(matches=catalog,saved=localCampaigns()){
 modal('Choose a campaign brief',`<p>Select a market and evidence cutoff for this conversation.</p>
 <div class="view-grid overview"><article class="view-card"><strong id="campaignCount"></strong><small>Campaigns</small></article><article class="view-card"><strong id="briefCount"></strong><small>Scored briefs</small></article><article class="view-card"><strong id="localCount"></strong><small>Saved drafts and CSVs</small></article></div>
 <input id="find" placeholder="Search brand, request or case ID…" aria-label="Search campaigns">
 <div class="between"><small id="count"></small><label>Show <select id="campaignFilter"><option value="all">All</option><option value="catalog">Scored</option><option value="draft">Drafts</option><option value="import">Imports</option></select></label><button class="link" data-action="plan">New plan</button><button class="link" data-action="upload">${icon('upload')} Upload campaign</button></div><div id="library"></div>`)
 function results(){
  const term=$('#find').value.toLowerCase().trim()
  const filter=$('#campaignFilter').value
  const list=(['all','catalog'].includes(filter)?matches:[]).filter(c=>[c.title,c.product,c.id,c.question,...c.regions].join(' ').toLowerCase().includes(term))
  const uploads=saved.filter(c=>filter==='all'||(filter==='draft'&&c.plan)||(filter==='import'&&c.upload)).filter(c=>(c.upload||c.plan).name.toLowerCase().includes(term))
  $('#campaignCount').textContent=new Set(list.map(c=>c.campaign)).size
  $('#briefCount').textContent=list.length
  $('#localCount').textContent=uploads.length
  $('#count').textContent=list.length+' briefs · '+uploads.length+' saved'
  const entries=uploads.map(c=>({kind:'local',c})).concat(list.map(c=>({kind:'catalog',c})))
  browse($('#library'),entries,{empty:'No matching briefs or saved campaigns.',render:({kind,c})=>{
   if(kind==='local')return collectionCard((c.upload||c.plan).name,c.plan?'Experiment draft':'Uploaded CSV','',
    'data-action="reuse" data-id="'+esc(c.uuid)+'"')
   return collectionCard(c.title,[plain(c.id),c.regions.join(', '),date(c.date),usd(+c.budget)].filter(Boolean).join(' / '),
    c.question.slice(0,128)+(c.question.length>128?'...':''),'data-action="pick" data-id="'+esc(c.id)+'"')
  }})
 }
 results();$('#campaignFilter').onchange=results;$('#find').oninput=results;$('#find').focus()
}
function pick(id){
 const c=catalog.find(c=>c.id===id)
 if(!c)return toast('This campaign brief is unavailable.')
 modal(c.brand+' · '+plain(id),`<p>${esc(c.question)}</p><p><small>${esc(c.regions.join(', '))} · ${usd(+c.budget)} · ${date(c.date)}</small></p>
 <div class="links"><button class="link" data-action="campaignView" data-id="${esc(id)}">View campaign evidence</button><button class="link" data-action="scenario" data-id="${esc(id)}">Preview budget</button></div>
 <form id="start"><label>Your question<input id="initial" maxlength="900" required value="${esc($('#question').value||'Which ads should we fund and why?')}"></label>
 <div id="startError" role="alert" class="error"></div><button class="primary">Start analysis ${icon('right')}</button></form>`)
 $('#start').onsubmit=e=>{
  e.preventDefault()
  const question=$('#initial').value.trim()
  if(!question){$('#startError').textContent='Enter a question to start the analysis.';return}
  start(id,question)
 }
}
function upload(d={}){
 modal('Upload a campaign',`<p>Use a CSV of settled results. Each row represents one eligible ad in one market, with a separate spending cap.</p>
 <a href="/template.csv" download="campaign.csv">Download example CSV</a><p>For INR, rename spend_usd and cap_usd to spend_inr and cap_inr. Use one currency per file. Confirm the remaining budget after pilot costs.</p>
 <form id="upload"><div class="fields">
 <label class="wide">Campaign name<input name="name" required maxlength="90" placeholder="Summer launch"></label>
 <label>Currency<select name="currency"><option>USD</option><option>INR</option></select></label><label>Remaining budget<input name="budget" type="number" min="0" step=".01" required placeholder="500"></label>
 <label class="wide">Optional maximum cost per outcome<input name="maxCost" type="number" min=".01" max="100000000" step=".01"></label>
 <label>Qualifying outcome<input name="outcome" required placeholder="Retained orders" maxlength="90"></label>
 <label class="wide">Goal<select name="objective"><option value="cost_per_outcome">Minimize cost per outcome</option><option value="max_confirmed_outcomes">Maximize qualifying outcomes</option></select></label>
 <label class="wide">Secondary metric<input name="metric" required placeholder="Return rate" maxlength="90"></label>
 <label>Requirement<select name="operator"><option value="<=">At most</option><option value=">=">At least</option></select></label>
 <label>Limit (%)<input name="limit" type="number" min="0" max="100" step=".01" required placeholder="5"></label>
 <label class="wide">Campaign CSV<input id="file" type="file" accept=".csv,text/csv" required></label></div>
 <small>Up to 200 rows and 300 KB. Enter counts for the secondary metric. Use YYYY-MM-DD for reporting dates. The latest date is the cutoff. The CSV is processed on this device. Groq receives campaign details and tool results, which can include row values.</small>
 <details id="mapping"><summary>Map columns from another CSV format</summary><button type="button" class="link" id="loadColumns">Read column names</button><div class="fields" id="columns"></div></details>
 <div id="uploadError" role="alert" class="error"></div><button type="submit" class="link" value="save">Validate and save source</button><button class="primary">${icon('upload')} Analyze campaign</button></form>`)
 for(const [key,value] of Object.entries({...amountHint(input.value),...d})){
  const field=$('#upload').elements.namedItem(key)
  if(field&&field.type!=='file')field.value=value
 }
 if(d.pilot)$('#upload').elements.budget.value=''
 if(d.maxCost&&!d.metric)$('#uploadError').textContent='Your acquisition ceiling carries over. The results engine also requires a measured percentage guardrail and its counts.'
 const form=$('#upload')
 form.querySelector('#file').onchange=()=>form.querySelector('#columns').replaceChildren()
 form.querySelector('#loadColumns').onclick=async event=>{
  const button=event.currentTarget,file=form.querySelector('#file').files[0]
  if(!file||file.size>300000){$('#uploadError').textContent='Choose a CSV under 300 KB.';return}
  button.disabled=true
  try{
   const data=await api('/api/import',{csv:await file.text()})
   if(!form.isConnected||form.querySelector('#file').files[0]!==file)return
   form.querySelector('#columns').innerHTML=data.required.map(field=>'<label>'+esc(plain(field.replace(/_usd$/,'')))+
    '<select data-field="'+esc(field)+'"><option value="">Select column</option>'+
    data.columns.map(column=>'<option value="'+esc(column)+'">'+esc(column)+'</option>').join('')+'</select></label>').join('')
   for(const select of form.querySelectorAll('[data-field]')){
    const key=select.dataset.field
    if(data.columns.includes(key))select.value=key
    else if(data.columns.includes(key.replace('_usd','_inr')))select.value=key.replace('_usd','_inr')
   }
  }catch(error){if(form.isConnected)$('#uploadError').textContent=userError(error)}
  finally{button.disabled=false}
 }
 let validating=false
 form.onsubmit=async e=>{
  e.preventDefault()
  if(validating||busy)return
  const file=$('#file').files[0],b=e.submitter
  $('#uploadError').textContent=''
  if(!file.size||!file.name.toLowerCase().endsWith('.csv')){$('#uploadError').textContent='Choose a non-empty .csv file.';return}
  if(file.size>300000){$('#uploadError').textContent='Choose a CSV under 300 KB.';return}
  validating=true
  const submitButtons=form.querySelectorAll('button[type="submit"],button.primary')
  submitButtons.forEach(button=>button.disabled=true)
  const isCurrent=()=>form.isConnected&&dialog.open&&form.querySelector('#file').files[0]===file
  try{const data=Object.fromEntries(new FormData(e.target));data.csv=await file.text()
   if(!isCurrent())return
   if(data.csv.trim().split(/\r?\n/).length===1&&data.csv.includes('secondary_denominator')){
    $('#uploadError').textContent='No historic rows. Start a proposal instead.'
    const next=document.createElement('button')
    next.type='button';next.className='link';next.textContent='Plan experiment'
    next.onclick=()=>planForm(input.value,data)
    $('#uploadError').append(next);return
   }
   const fields=[...form.querySelectorAll('[data-field]')]
   const mapping=fields.length?Object.fromEntries(fields.map(x=>[x.dataset.field,x.value])):null
   const validated=await api('/api/import',{upload:data,mapping})
   if(!isCurrent())return
   if(b.value==='save'||mapping){
    const source={uuid:crypto.randomUUID(),upload:validated.upload,sourceOnly:true,rows:validated.rows,date:validated.date,updated:Date.now()}
    await storage('put',source)
    savedImports=[source,...savedImports]
    if(!isCurrent())return
    if(b.value==='save'){
     sourcesMenu()
     return
    }
   }
   await start('custom','How should we allocate this campaign budget?',validated.upload)
  }catch(err){if(isCurrent())$('#uploadError').textContent=userError(err)}
  finally{validating=false;submitButtons.forEach(button=>button.disabled=false)}
 }
}
function details(action,r){
 if(action==='sources'){
  modal('Evidence sources','<p>Reported through '+date(r.date)+' / '+r.evidence.length+' records</p><div id="evidenceLibrary"></div>')
  browse($('#evidenceLibrary'),r.evidence.map(x=>({...x,search:x.source_id+' '+x.detail})),{
   searchLabel:'Search evidence sources',render:x=>recordCard(x.source_id,{Detail:x.detail})})
 }
 if(action==='brief')modal('Original brief',`<p class="copy">${esc(r.question)}</p><div class="copy">${esc(r.brief)}</div>`)
}
const drafts=new Map()
function switchChat(chat){
 drafts.set(active?.uuid||'welcome',input.value)
 active=chat
 input.value=drafts.get(chat?.uuid||'welcome')||''
 input.oninput()
 document.body.classList.remove('show-panel')
 render()
 if(chat)scrollTurn()
 else $('#scroll').scrollTop=0
 input.focus()
}
const chatFilter=$('#filter')
chatFilter.oninput=historyList
function toggleSearch(open){
 const button=$('[data-action=search]')
 $('.recent').classList.toggle('searching',open)
 button.setAttribute('aria-expanded',String(open))
 button.setAttribute('aria-label',open?'Close search':'Search conversations')
 button.innerHTML=icon(open?'close':'search')
 chatFilter.inert=!open
 if(open)chatFilter.focus()
 else{
  if(chatFilter.value){chatFilter.value='';historyList()}
  button.focus()
 }
}
function navigation(open){
 if(!open&&!chatFilter.inert)toggleSearch(false)
 document.body.classList.toggle('menu',open)
 $('header [data-action=menu]').setAttribute('aria-expanded',String(open))
 $(open?'#sidebar [data-action=new]':'header [data-action=menu]').focus()
}
document.addEventListener('keydown',e=>{
 if(e.key!=='Escape'||dialog.open)return
 if(document.body.classList.contains('menu'))navigation(false)
 else if(!chatFilter.inert)toggleSearch(false)
 else if(document.body.classList.contains('show-panel')){
  document.body.classList.remove('show-panel')
  $('header [data-action=panel]').focus()
 }
})
document.addEventListener('click',async e=>{
 const b=e.target.closest('[data-action]')
 if(!b)return
 const {action:a,id,index}=b.dataset
 if(a==='close')return dialog.close()
 if(a==='menu')return navigation(!document.body.classList.contains('menu'))
 if(a==='panel')return document.body.classList.toggle(matchMedia('(max-width:1030px)').matches?'show-panel':'hide-panel')
 if(b.closest('#sidebar')&&a!=='search'&&document.body.classList.contains('menu'))navigation(false)
 if(a==='stop')return run?.abort()
 if(a==='reconnect')return connect()
 if(offline&&['library','example','pick','upload','reuse','prompt','reset'].includes(a))return toast('Reconnect to analyze a campaign.')
 if(busy&&!['sources','copy','export','settings','search'].includes(a))return toast('Finish this analysis or stop waiting before starting another.')
 const r=index==null?last():active.turns[index].r
 if(a==='new'){if(!chatFilter.inert)toggleSearch(false);switchChat(null)}
 if(a==='library')library()
 if(a==='studio')creativeLibrary()
 if(a==='inspectNew')studio()
 if(a==='data')sourcesMenu()
 if(a==='inspectCSV')inspectCSV(id)
 if(a==='campaignView')campaignView(id)
 if(a==='creativeView')campaignView(id,true)
 if(a==='scenario')scenarioForm(id)
 if(a==='experimentStatus')editExperiment(r,index)
 if(a==='newplan')planForm(input.value)
 if(a==='deleteSource'&&confirm('Remove this saved source from this browser?')){
  await storage('delete',id)
  savedImports=savedImports.filter(c=>c.uuid!==id)
  sourcesMenu()
 }
 if(a==='saved'){
  const title=$('#modalTitle').textContent
  const n=Number(b.dataset.turn)
  openSaved(chats.find(c=>c.uuid===id),n)
  const el=document.querySelectorAll('#messages .turn')[n]
  const target=title==='Evaluation & audit'?'.timeline':title==='Reports & exports'?'.links':'.proposal'
  const section=el?.querySelector(target)
  if(section){
   if(section.tagName==='DETAILS')section.open=true
   requestAnimationFrame(()=>section.scrollIntoView({block:'center'}))
  }
 }
 if(a==='intent')return classifyQuestion(b)
 if(a==='experiments')experimentList()
 if(a==='audit'||a==='reports')return reports(a)
 if(a==='plan'){
  const saved=chats.filter(c=>c.plan)
  if(b.closest('#sidebar')){
   modal('Budget planner','<div class="links"><button class="primary" data-action="scenario">Preview a budget scenario</button><button class="link" data-action="library">Choose another campaign</button><button class="link" data-action="newplan">Plan a new campaign</button></div><h3>Saved budgets</h3><div id="savedBudgets"></div>')
   mountSaved('#savedBudgets',saved.map(c=>({c,index:c.turns.length-1,r:c.turns.at(-1).r})),
    x=>moneyFor(x.r.plan)(+x.r.plan.budget)+' total / '+moneyFor(x.r.plan)(+x.r.plan.pilot)+' pilot','Search saved budgets')
  }else planForm(input.value)
 }
 if(a==='editPlan')planForm('',r.plan)
 if(a==='results')upload(r.plan)
 if(a==='pick')pick(id)
 if(a==='example')start('case_161','Which Nike ad should we fund in California, and why?')
 if(a==='reuse')resumeCampaign(id,b.closest('#library')?input.value:'')
 if(a==='upload')upload(active?.plan)
 if(a==='select'){
  if(!chatFilter.inert)toggleSearch(false)
  switchChat(chats.find(c=>c.uuid===id))
 }
 if(a==='delete'){
  modal('Delete conversation?',`<p>Remove the chat, its settings and any attached CSV from this browser?</p><button class="primary" data-action="confirm" data-id="${id}">Delete chat</button>`)
 }
 if(a==='confirm'){
  await storage('delete',id);chats=chats.filter(c=>c.uuid!==id)
  if(active?.uuid===id)switchChat(chats[0])
  drafts.delete(id)
  dialog.close();render();scrollTurn()
 }
 if(a==='search')toggleSearch(chatFilter.inert)
 if(a==='prompt')ask(b.textContent)
 if(a==='reset')ask('Reset to the original constraints')
 if(['sources','brief'].includes(a))details(a,r)
 if(a==='copy'){try{await navigator.clipboard.writeText(heading(r)+'\n'+describe(r));toast('Copied answer')}catch{toast('Clipboard unavailable. Select the text to copy it.')}}
 if(a==='export')await savePdf(b,'Campaign analysis',makeReport(r,'budget'), 'adgrove-'+r.id+'.pdf')
 if(a==='settings')modal('About AdGrove',(preview?'<a href="/">Go to main workspace</a>':'')+'<p>AdGrove compares campaign performance, checks spending limits and recommends where to invest. Open “How AdGrove reached this recommendation” to review each check.</p><h3>How your data is used</h3><p>Groq processes your question, up to three recent exchanges, scenario settings and relevant campaign evidence. This may include values from uploaded files. Only share information you have permission to use.</p><p>Conversations are saved in this browser. Delete a conversation to remove its saved copy.</p>')
})
const input=$('#question')
input.oninput=()=>{input.style.height='auto';input.style.height=input.scrollHeight+'px'}
input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('#composer').requestSubmit()}}
$('#composer').onsubmit=e=>{e.preventDefault();route(input.value)}
async function connect(){
 const result=await api('/api/catalog').catch(()=>null)
 offline=!result
 if(result){catalog=result.cases;available=result.groq}
 else toast('Unable to reach the campaign server.')
 render()
}
const preview=new URLSearchParams(location.search).get('demo')==='1'
const seedMarker='workspace-examples-v1'
async function seedExamples(){
 const results=await api('/api/examples')
 const template=await fetch('/template.csv')
 if(!template.ok||!Array.isArray(results)||!results.length)throw Error('Saved examples unavailable.')
 const csv=await template.text()
 // Keep starter conversations below conversations already in use.
 const now=preview?Date.now():0
 const samples=results.map((r,i)=>({uuid:'example-'+r.id,id:r.id,updated:now-i,
  name:r.brand+' - '+(r.placements[0]?.region||r.id),turns:[{q:r.question,r}]}))
 const drafts=[
  {name:'Motorcycle accessories',market:'India',audience:'Motorcycle enthusiasts',currency:'INR',budget:'100000',pilot:'30000',channels:'Meta, Google Search',weights:'3,2,1',creativeShare:'yes',maxCost:'500'},
  {name:'Summer running shoes',market:'London',audience:'City runners',currency:'USD',budget:'500',pilot:'120',channels:'Search, Social',weights:'1,1'},
  {name:'Coffee subscription',market:'Seattle',audience:'Home brewers',currency:'USD',budget:'3000',pilot:'600',channels:'Video'}
 ]
 for(const [i,fields] of drafts.entries()){
  const plan={days:'30',assets:i===2?'Video':'Image',brief:'Illustrative planning exercise. No historical results.',outcome:'Orders',constraints:'No discounting',metric:'Returns',limit:'5',operator:'<=',visual:'',...fields}
  const sources=i===1?[{uuid:'example-csv',upload:{name:'Sample - Summer orders',csv,currency:'USD',budget:'500',metric:'Returns',outcome:'Orders',operator:'<=',limit:'5'}}]:[]
  samples.splice(i*3+1,0,{uuid:'example-plan-'+i,id:'draft',plan,sources,updated:now-3*i-.5,name:'Sample - '+plan.name,turns:[{q:'Sample proposal - '+plan.name,r:pilot(plan)}]})
 }
 await new Promise((resolve,reject)=>{
  const tx=db.transaction('chats','readwrite')
  const entries=tx.objectStore('chats')
  const marker=entries.get(seedMarker)
  marker.onsuccess=()=>{
   if(marker.result)return
   for(const sample of samples)entries.add(sample)
   entries.add({uuid:seedMarker,seedOnly:true})
  }
  tx.oncomplete=resolve
  tx.onabort=()=>reject(Error('Workspace examples could not be saved.'))
 })
}

function savedResults(){
 return chats.flatMap(c=>c.turns.map((t,index)=>({c,index,r:t.r}))).filter(x=>!x.r.plan)
}
function openSaved(c,index){
 if(!c)return
 dialog.close()
 if(!chatFilter.inert)toggleSearch(false)
 switchChat(c)
 requestAnimationFrame(()=>document.querySelectorAll('#messages .turn')[index]?.scrollIntoView({block:'start'}))
}

function browse(element, items, options){
 const {render:renderCard, searchLabel, pageSize=6, empty='No results found.'}=options
 let page=0
 element.classList.add('collection')
 element.innerHTML=(searchLabel?'<label class="collection-search">'+esc(searchLabel)+'<input type="search" placeholder="Search by name or keyword"></label>':'')+
  '<div class="collection-cards"></div><div class="collection-footer" hidden>'+
  '<small role="status"></small><div><button type="button" class="link" data-page="-1">Previous</button>'+
  '<button type="button" class="link" data-page="1">Next</button></div></div>'
 const input=element.querySelector('input')
 const cards=element.querySelector('.collection-cards')
 const footer=element.querySelector('.collection-footer')
 function draw(){
  const term=normalizeName(input?.value||'')
  const results=term?items.filter(item=>term.split(' ').every(word=>normalizeName(item.search||'').includes(word))):items
  const start=page*pageSize
  cards.innerHTML=results.slice(start,start+pageSize).map(renderCard).join('')||
   '<p class="collection-empty">'+esc(empty)+'</p>'
  footer.hidden=results.length<=pageSize
  footer.querySelector('small').textContent=(start+1)+'-'+Math.min(start+pageSize,results.length)+' of '+results.length
  footer.querySelector('[data-page="-1"]').disabled=page===0
  footer.querySelector('[data-page="1"]').disabled=start+pageSize>=results.length
 }
 if(input)input.oninput=()=>{page=0;draw()}
 footer.onclick=event=>{
  const button=event.target.closest('[data-page]')
  if(!button||button.disabled)return
  page+=Number(button.dataset.page)
  draw()
  if(button.disabled)footer.querySelector('[data-page="'+(-Number(button.dataset.page))+'"]').focus()
 }
 draw()
}
function collectionCard(title,meta,description,attrs){
 return '<button type="button" class="choice collection-card" '+attrs+'><b>'+esc(title)+'</b>'+
  (meta?'<small>'+esc(meta)+'</small>':'')+(description?'<p>'+esc(description)+'</p>':'')+'</button>'
}
function analysisSearch(x){
 return [x.r.brand,x.r.title,x.c.name,x.r.id,x.r.date,...(x.r.regions||[])].join(' ')
}
function savedButton(x,detail){
 const r=x.r
 const kind=r.plan?'Proposal':r.id==='custom'?'Imported':r.scenario?'Scenario':plain(r.id)
 const attrs='data-action="saved" data-id="'+esc(x.c.uuid)+'" data-turn="'+x.index+'"'
 return collectionCard(r.brand||x.c.name,[kind,r.date?date(r.date):''].filter(Boolean).join(' / '),detail,attrs)
}
function mountSaved(id,items,detail,searchLabel){
 const target=$(id)
 if(target)browse(target,items.map(x=>({...x,search:analysisSearch(x)})),
  {render:x=>savedButton(x,detail(x)),searchLabel,empty:'No matching analyses.'})
}

function sourcesMenu(){
 const sources=localCampaigns().filter(c=>c.upload)
 modal('Data sources','<button class="choice" data-action="library"><b>Campaign catalog</b><p>'+catalog.length+' briefs - '+new Set(catalog.map(c=>c.campaign)).size+' campaigns</p></button>'+
 '<button class="choice" data-action="upload"><b>Import settled results</b><p>Add a CSV and set the business constraints.</p></button>'+
 '<button class="choice" data-action="studio"><b>Briefs and creatives</b><p>Review creative evidence or inspect a new asset.</p></button>'+
 '<h3>Saved CSVs</h3><div id="sourceLibrary"></div>')
 browse($('#sourceLibrary'),sources.map(c=>({...c,search:[c.upload.name,c.upload.outcome,c.upload.currency].join(' ')})),{
  searchLabel:'Search saved CSVs',empty:'No matching saved imports.',
  render:c=>collectionCard(c.upload.name,[c.upload.currency||'USD',c.upload.outcome].join(' / '),
   c.rows!=null?c.rows+' validated rows through '+c.date:'','data-action="inspectCSV" data-id="'+esc(c.uuid)+'"')})
}
function csvRecords(csv){
 const rows=[]
 let row=[],field='',quoted=false
 for(let i=0;i<csv.length;i++){
  const c=csv[i]
  if(quoted){
   if(c==='"'&&csv[i+1]==='"'){field+='"';i++}
   else if(c==='"')quoted=false
   else field+=c
  }else if(c==='"'&&!field)quoted=true
  else if(c===','){row.push(field);field=''}
  else if(c==='\r'||c==='\n'){
   if(c==='\r'&&csv[i+1]==='\n')i++
   rows.push([...row,field]);row=[];field=''
  }else field+=c
 }
 if(row.length||field)rows.push([...row,field])
 return rows
}
function inspectCSV(id){
 const source=localCampaigns().find(c=>c.uuid===id)
 if(!source)return
 const u=source.upload
 const [headers=[],...rows]=csvRecords(u.csv.replace(/^\uFEFF/,''))
 modal(u.name,'<p>Budget '+moneyFor(u)(+u.budget)+' / '+esc(u.metric)+' '+esc(u.operator)+' '+esc(u.limit)+'%</p>'+
  '<div id="sourceRecords"></div><p>Analyzing shares these results with Groq.</p><button class="primary" data-action="reuse" data-id="'+esc(id)+'">Analyze results</button>'+
  (source.sourceOnly?'<button class="link" data-action="deleteSource" data-id="'+esc(id)+'">Remove saved source</button>':''))
 browse($('#sourceRecords'),rows.map((values,i)=>({values,index:i,search:values.join(' ')})),{
  searchLabel:'Search imported records',pageSize:4,
  render:x=>recordCard('Record '+(x.index+1),Object.fromEntries(headers.map((key,i)=>[key,x.values[i]])))})
}
function creativeLibrary(){
 const items=savedResults().filter(x=>x.r.creative?.length||x.r.image)
 const drafts=localCampaigns().filter(c=>c.plan?.visual)
 if(!items.length&&!drafts.length){
  if(catalog.some(c=>c.id===active?.id))return campaignView(active.id,true)
  return studio()
 }
 modal('Creative studio','<button class="primary" data-action="inspectNew">Inspect a new asset</button><h3>Saved creative evidence</h3><div id="creativeLibrary"></div>')
 const entries=drafts.map(c=>({draft:c,search:c.plan.name})).concat(items.map(x=>({...x,search:analysisSearch(x)})))
 browse($('#creativeLibrary'),entries,{searchLabel:'Search creative evidence',empty:'No matching creative evidence.',render:x=>{
  if(x.draft)return collectionCard(x.draft.plan.name,'Draft','','data-action="reuse" data-id="'+esc(x.draft.uuid)+'"')
  const detail=x.r.creative?.[0]?.element||x.r.title
  if(catalog.some(c=>c.id===x.r.id))return collectionCard(x.r.brand,plain(x.r.id),detail,'data-action="creativeView" data-id="'+esc(x.r.id)+'"')
  return savedButton(x,detail)
 }})
}
function recordedNotes(r){
 const details=(r.creative||[]).map(c=>[c.element||'Creative recommendation',[c.proposed_change,c.reference].filter(Boolean).join(' - ')])
 for(const t of r.comparisons||[])if(t.status==='analyzed')details.push([t.comparison_id,t.finding||t.decision_rule||'See evidence sources for the completed comparison.'])
 return details.map(([name,text])=>'<details class="proposal"><summary>'+esc(plain(name))+'</summary><div class="copy">'+esc(text)+'</div></details>').join('')
}


async function campaignView(id, gallery=false){
 const item=catalog.find(c=>c.id===id)
 if(!item)return
 modal(gallery?'Creative comparison':item.title,'<p id="detailStatus" role="status">Reading campaign evidence...</p>')
 const status=$('#detailStatus')
 try{
  const result=await api('/api/campaign',{id})
  if(!status.isConnected)return
  const card=c=>'<article class="view-card">'+
   (c.image?'<img loading="lazy" src="/'+esc(c.image)+'" alt="'+esc(displayAd(c.ad))+' creative">':'')+
   '<h3>'+esc(displayAd(c.ad))+'</h3><small>'+esc(c.region||'')+' &middot; '+esc(c.source)+'</small><p>'+esc(c.observation||'No reviewed observation for this asset.')+'</p>'+
   (c.primary?.value!=null?'<p>'+esc(readable(c.primary.name))+' '+esc(c.primary.unit==='USD'?usd(c.primary.value):c.primary.value)+'</p>':'')+
   (c.secondary?.value!=null?'<small>'+esc(readable(c.secondary.name))+' '+esc(c.secondary.value)+'%</small>':'')+'</article>'
  $('#modalBody').innerHTML='<p>'+esc(item.title)+' &middot; Evidence through '+date(item.date)+'</p>'+
   '<div class="links"><button class="primary" data-action="pick" data-id="'+esc(id)+'">Analyze with AI</button><button class="link" data-action="scenario" data-id="'+esc(id)+'">Preview budget</button></div>'+
   '<details '+(gallery?'':'open')+'><summary>Brief and constraints</summary><p class="copy">'+esc(result.brief)+'</p></details>'+
   '<div id="campaignCreatives"></div>'
  browse($('#campaignCreatives'),result.creatives.map(c=>({...c,search:[c.ad,c.region,c.source,c.observation].join(' ')})),{
   pageSize:4,searchLabel:'Search eligible creatives',render:card,empty:'No eligible creatives for this brief.'})
 }catch(e){status.textContent=userError(e)}
}
function scenarioForm(id=active?.id){
 const baseline=last()?.id===id?last():null
 const isUpload=id==='custom'&&active?.upload
 const item=catalog.find(c=>c.id===id)
 if(!item&&!isUpload){
  modal('Budget planner','<p>Choose a campaign brief to calculate a budget scenario.</p><button class="choice" data-action="library">Browse campaign briefs</button><button class="choice" data-action="newplan">Plan without performance history</button>')
  return
 }
 const original=baseline?.budget??+(item?.budget??isUpload.budget)
 const marketOptions=(baseline?.regions||item?.regions||[]).map(x=>'<option>'+esc(x)+'</option>').join('')
 modal('Budget scenario','<p>Changes apply to this scenario. The original brief remains available.</p><form id="scenarioForm">'+
  '<div class="fields"><label>Total budget<input name="budget" type="number" required min="0" max="100000000" step=".01" value="'+original+'"></label>'+
  '<label>Market<select name="region"><option value="">All eligible markets</option>'+marketOptions+'</select></label>'+
  '<label>Scenario guardrail (%)<input name="limit" type="number" min="0" max="100" step=".01" placeholder="Original limit"></label></div>'+
  '<button class="primary">Calculate allocation</button><button type="reset" class="link">Reset scenario</button></form><div id="scenarioResult" aria-live="polite"></div>')
 const form=$('#scenarioForm')
 form.onreset=()=>{$('#scenarioResult').replaceChildren()}
 form.onsubmit=async e=>{
  e.preventDefault()
  const settings=Object.fromEntries([...new FormData(form)].filter(([,value])=>value!==''))
  const result=$('#scenarioResult')
  const proposedLimit=settings.limit
  const button=e.submitter
  button.disabled=true
  result.textContent='Checking allocations against the brief...'
  try{
   const r=await api('/api/budget',{id,settings,upload:isUpload||undefined})
   if(!result.isConnected)return
   result.innerHTML='<p>Previous budget '+moneyFor(r)(original)+' &middot; Scenario budget '+moneyFor(r)(r.budget)+'</p>'+factTable(r)+
    '<div class="links"><button class="primary" id="saveScenario">Save scenario to chat</button></div>'
   $('#saveScenario').onclick=async e=>{
    if(proposedLimit!==undefined&&!confirm('Save this changed guardrail in a separate scenario?'))return
    const save=e.currentTarget
    save.disabled=true
    try{
     const chat={uuid:crypto.randomUUID(),id,name:r.brand+' &middot; Budget scenario',upload:isUpload||undefined,updated:Date.now(),
      turns:[{q:'Budget scenario',r}]}
     await storage('put',chat)
     chats=[chat,...chats]
     openSaved(chat,0)
    }catch(err){toast(userError(err));save.disabled=false}
   }
  }catch(err){result.textContent=userError(err)}
  finally{button.disabled=false}
 }
}
function auditControls(){
 return '<form id="auditForm"><label>Evaluate saved requests<select name="scope">'+
  '<option value="all">All scored cases</option><option value="case">Selected request</option><option value="campaign">Selected campaign</option></select></label>'+
  '<input name="id" type="hidden"><details class="audit-picker" hidden><summary>Choose a scored request</summary><p id="selectedAudit"></p><div id="auditLibrary"></div></details>'+
  '<button class="primary">Rerun evaluation</button></form><div id="auditResult" aria-live="polite"></div>'+
  '<details><summary>Evaluation history</summary><div id="auditHistory"></div></details>'
}
function reportControls(){
 const analyses=savedResults()
 if(!analyses.length)return '<p>Run or open a saved campaign analysis to build a report.</p>'
 return '<form id="reportForm"><input type="hidden" name="analysis">'+
  '<div class="report-selection"><small>Selected analysis</small><strong id="selectedAnalysis"></strong></div>'+
  '<details id="reportSelector"><summary>Choose an analysis</summary><div id="reportLibrary"></div></details>'+
  '<div class="fields"><label>Report<select name="type"><option value="budget">Budget recommendation</option>'+
  '<option value="performance">Performance</option><option value="creative">Creative analysis</option>'+
  '<option value="experiment">Experiments</option></select></label>'+
  '<label>Format<select name="format"><option value="pdf">PDF</option><option value="txt">Readable text</option><option value="json">JSON</option><option value="csv">CSV</option></select></label></div>'+
  '<button class="primary">Preview report</button></form><div id="reportPreview"></div>'
}
function makeReport(r,type){
  const base={campaign:r.title,cutoff:r.date,currency:r.currency||'USD',requirement:readable(r.condition)}
  const metric=goal(r)||'Primary result'
  const guardrail=shortMetric(r)+' (%)'
  const rows=type==='creative'?(r.creative||[]).map(x=>({element:x.element,change:x.proposed_change,evidence:x.reference})):
   type==='experiment'?(r.comparisons||[]).map(x=>({status:x.status,comparison:x.comparison_id||'',finding:x.finding||x.decision_rule||'',cost:x.estimated_cost_usd??''})):
   (r.placements||[]).map(x=>({ad:x.ad,market:x.region,allocated:x.booked,
     [metric]:x.primary?.value??'Pending',[guardrail]:x.secondary?.value??'Pending',
     ...(type==='performance'?{outcomes:x.count??''}:{reason:x.reason})}))
  return {...base,recommendation:describe(r),budget:r.budget,
    allocated:Number((r.budget-r.remaining).toFixed(2)),remaining:r.remaining,items:rows,evidence:r.evidence}
}
function bindReports(){
 const form=$('#reportForm')
 if(!form)return
 const analyses=savedResults()
 const picker=$('#reportLibrary')
 function select(index){
  form.elements.analysis.value=index
  const selected=analyses[index].r
  $('#selectedAnalysis').textContent=selected.title+' / '+date(selected.date)
  $('#reportPreview').replaceChildren()
 }
 const current=analyses.findIndex(x=>x.r===last())
 select(current<0?0:current)
 browse(picker,analyses.map((x,index)=>({...x,index,search:analysisSearch(x)})),{
  searchLabel:'Search saved analyses',pageSize:4,render:x=>collectionCard(x.r.brand,
   [plain(x.r.id),date(x.r.date)].join(' / '),x.r.headline,'data-analysis="'+x.index+'"')})
 picker.onclick=event=>{
  const option=event.target.closest('[data-analysis]')
  if(!option)return
  select(Number(option.dataset.analysis))
  $('#reportSelector').open=false
  $('#reportSelector summary').focus()
 }
 form.onchange=()=>$('#reportPreview').replaceChildren()
 form.onsubmit=e=>{
  e.preventDefault()
  const fields=Object.fromEntries(new FormData(form))
  const r=analyses[+fields.analysis].r
  const report=makeReport(r,fields.type)
  const {items:rows,...base}=report
  const preview=$('#reportPreview')
  const label=form.elements.type.selectedOptions[0].textContent
  const money=moneyFor(base)
  const totals=[['Budget',base.budget],['Allocated',base.allocated],['Remaining',base.remaining]]
  preview.innerHTML='<article class="report-paper" aria-label="Report preview"><div class="report-banner">'+
   '<small>AdGrove / '+esc(label)+'</small><h2>'+esc(base.campaign)+'</h2>'+
   '<p>Evidence through '+esc(date(base.cutoff))+'</p></div><div class="report-content">'+
   '<button class="primary" type="button" id="downloadReport">Download '+esc(fields.format.toUpperCase())+'</button>'+
   '<div class="report-totals">'+totals.map(([key,n])=>'<div><small>'+key+'</small><strong>'+esc(money(n))+'</strong></div>').join('')+'</div>'+
   '<h3>Recommendation</h3><p class="copy">'+esc(base.recommendation)+'</p><p class="report-limit"><strong>Guardrail</strong> '+esc(base.requirement)+'</p>'+
   '<h3>Supporting results <small>'+rows.length+'</small></h3><div id="reportResults"></div>'+
   '<details class="report-evidence"><summary>Evidence sources ('+(report.evidence||[]).length+')</summary><div id="reportSources"></div></details></div></article>'
  browse($('#reportResults'),rows,{pageSize:4,empty:'No supporting records for this report type.',
   render:row=>recordCard(row.ad?displayAd(row.ad):row.element||row.comparison||'Experiment',row,['ad','element','comparison'])})
  browse($('#reportSources'),(report.evidence||[]).map(ref=>({...ref,search:ref.source_id+' '+ref.detail})),{
   searchLabel:'Search evidence sources',render:ref=>recordCard(ref.source_id,{Detail:ref.detail}),empty:'No source references recorded.'})
  preview.scrollIntoView({block:'start'})
  $('#downloadReport').onclick=e=>{
   if(fields.format==='pdf')return savePdf(e.currentTarget,label,report,'adgrove-'+fields.type+'.pdf')
   const metadata={campaign:base.campaign,cutoff:base.cutoff,currency:base.currency,requirement:base.requirement}
   const values=rows.map(row=>({...metadata,...row}))
   const keys=Object.keys(values[0]||metadata)
   const csvCell=value=>'"'+String(value??'').replace(/^[=+@\-\\t\\r]/,match=>"'"+match).replaceAll('"','""')+'"'
   const text=fields.format==='csv'?[keys.map(csvCell).join(','),...values.map(row=>keys.map(k=>csvCell(row[k])).join(','))].join('\r\n'):
    fields.format==='json'?JSON.stringify(report,null,2):
    [base.campaign,'Evidence through '+base.cutoff,base.requirement,r.answer,...rows.map(x=>Object.values(x).join(' / ')),
     'Sources',...(r.evidence||[]).map(x=>x.source_id+' / '+x.detail)].join('\n\n')
   downloadFile('adgrove-'+fields.type+'.'+fields.format,text,fields.format==='csv'?'text/csv':fields.format==='json'?'application/json':undefined)
  }
 }
}
function recordCard(title,row,skip=[]){
 const fields=Object.entries(row).filter(([key,value])=>!skip.includes(key)&&value!=null&&value!=='')
 return '<article class="view-card record-card">'+(title?'<h4>'+esc(title)+'</h4>':'')+'<dl>'+
  fields.map(([key,value])=>'<div><dt>'+esc(plain(key).replace(/^./,c=>c.toUpperCase()))+'</dt><dd>'+esc(value)+'</dd></div>').join('')+'</dl></article>'
}
function renderAuditHistory(){
 const target=$('#auditHistory')
 if(target)browse(target,auditHistory,{pageSize:4,empty:'Reruns will appear here.',
  render:x=>recordCard(new Date(x.updated).toLocaleString(),{Scope:x.scope,Checked:x.count,Passed:x.passed,Review:x.review,Failed:x.failed})})
}
function bindAudit(){
 renderAuditHistory()
 const f=$('#auditForm')
 if(!f)return
 const list=$('#auditLibrary')
 function selectCase(c){
  if(!c)return
  f.elements.id.value=c.id
  $('#selectedAudit').textContent=c.title+' / '+plain(c.id)
 }
 selectCase(catalog.find(c=>c.id===active?.id)||catalog[0])
 browse(list,catalog.map(c=>({...c,search:[c.title,c.id,c.regions.join(' ')].join(' ')})),{
  searchLabel:'Search scored requests',pageSize:4,render:c=>collectionCard(c.title,plain(c.id),c.regions.join(', '),'data-audit="'+esc(c.id)+'"')})
 list.onclick=event=>{
  const option=event.target.closest('[data-audit]')
  if(!option)return
  selectCase(catalog.find(c=>c.id===option.dataset.audit))
  f.querySelector('.audit-picker').open=false
  f.querySelector('summary').focus()
 }
 f.elements.scope.onchange=()=>{f.querySelector('.audit-picker').hidden=f.elements.scope.value==='all'}
 f.onsubmit=async e=>{
  e.preventDefault()
  const button=e.submitter
  const output=$('#auditResult')
  const {scope,id}=Object.fromEntries(new FormData(f))
  button.disabled=true
  output.textContent='Checking the saved outputs against source evidence...'
  try{
   const campaign=catalog.find(c=>c.id===id)?.campaign
   const keys=scope==='case'?[id]:scope==='campaign'?catalog.filter(c=>c.campaign===campaign).map(c=>c.id):null
   const rows=await api('/api/audit',{keys})
   const run={uuid:crypto.randomUUID(),auditOnly:true,scope:scope==='all'?'All scored cases':scope==='case'?id:campaign,
    updated:Date.now(),count:rows.length,passed:rows.filter(r=>r.verdict==='PASS').length,
    review:rows.filter(r=>r.verdict==='REVIEW').length,failed:rows.filter(r=>r.verdict==='FAIL').length}
   await storage('put',run)
   auditHistory=[run,...auditHistory]
   if(!output.isConnected)return
   renderAuditHistory()
   output.innerHTML='<div class="report-totals">'+[['Passed',run.passed],['Review',run.review],['Failed',run.failed]].map(([label,value])=>'<div><small>'+label+'</small><strong>'+value+'</strong></div>').join('')+'</div><div id="verdicts"></div>'
   const ranked=[...rows].sort((a,b)=>['FAIL','REVIEW','PASS'].indexOf(a.verdict)-['FAIL','REVIEW','PASS'].indexOf(b.verdict))
   browse($('#verdicts'),ranked.map(r=>({...r,search:[r.case_id,r.verdict,...r.reasons].join(' ')})),{
    pageSize:4,searchLabel:'Filter by case, verdict or finding',
    render:r=>'<details class="view-card"><summary>'+esc(plain(r.case_id))+' / '+esc(r.verdict)+'</summary><p>'+esc(r.reasons.join(' '))+'</p><small>'+esc(r.steps.join(' / '))+'</small></details>'})
   output.insertAdjacentHTML('afterbegin','<button class="link" id="downloadAudit">Download evaluation JSON</button>')
   $('#downloadAudit').onclick=()=>downloadFile('adgrove-evaluation.json',JSON.stringify(rows,null,2),'application/json')
  }catch(e){output.textContent=userError(e)}
  finally{button.disabled=false}
 }
}
async function savePdf(button,label,report,name){
 button.disabled=true
 try{
  const res=await fetch('/api/report',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({label,report})})
  if(!res.ok){
   const error=await res.json().catch(()=>({}))
   throw Error(error.error||'PDF export is unavailable.')
  }
  downloadFile(name,await res.blob(),'application/pdf')
 }catch(error){toast(userError(error))}
 finally{button.disabled=false}
}
function downloadFile(name,data,type='text/plain;charset=utf-8'){
 const url=URL.createObjectURL(new Blob([data],{type}))
 const link=document.createElement('a')
 link.href=url;link.download=name;link.click()
 setTimeout(()=>URL.revokeObjectURL(url),2000)
}

async function init(){
 db=await new Promise((resolve,reject)=>{
  // Keep the original database name so existing conversations survive the rebrand.
  const req=indexedDB.open(preview?'adgrove-preview-v1':'pace-workspace',1)
  req.onupgradeneeded=()=>req.result.createObjectStore('chats',{keyPath:'uuid'})
  req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error)
 })
 let records=await storage('getAll')
 const seeded=records.some(c=>c.uuid===seedMarker)
 if(!seeded&&(!preview||!records.some(c=>c.turns?.length))){
  try{
   await seedExamples()
   records=await storage('getAll')
  }catch{
   // The live workspace is still usable before the scored files are generated.
  }
 }
 savedImports=records.filter(c=>c.sourceOnly)
 auditHistory=records.filter(c=>c.auditOnly).sort((a,b)=>b.updated-a.updated)
 chats=records.filter(c=>!c.sourceOnly&&!c.auditOnly&&!c.seedOnly).sort((a,b)=>b.updated-a.updated)
 if(preview){
  $('.crumb').innerHTML='<a href="/">Exit demo</a>'
 }
 active=chats[0]
 await connect()
 scrollTurn()
}
init().catch(()=>toast('Could not load local storage or campaign data. Check your browser settings.'))
