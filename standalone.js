"use strict";
// File-only simulation. The embedded fixtures are immutable inputs to each new run.
const demoStore=(()=>{
 try{sessionStorage.setItem("demo13probe","1");return sessionStorage}
 catch{const memory=new Map();return {getItem:k=>memory.get(k),setItem:(k,v)=>memory.set(k,v)}}
})()
const copy=structuredClone
const now=()=>new Date().toISOString()
function check(ok,message="Action unavailable for this version or state."){if(!ok)throw Error(message)}
const groupIds=(w,id)=>id==="portfolio"?Object.keys(w.overview):[id]
const financialKinds=["margin","evm"]
const cents=x=>{
 const [a,b=""]=String(x).split(".")
 check(/^\d+$/.test(a)&&/^\d{0,2}$/.test(b),"Invalid monetary input")
 return BigInt(a)*100n+BigInt(b.padEnd(2,"0"))
}
function decimal(n,d=1n,places=2){
 if(!d)return null
 const sign=n<0n?-1n:1n
 const v=(2n*n*sign+d)/(2n*d)
 const digits=String(v).padStart(places+1,"0")
 return (sign<0n&&v?"-":"")+digits.slice(0,-places)+"."+digits.slice(-places)
}
function figures(k,v){
 if(k==="margin"){
  const revenue=cents(v.revenue),cost=cents(v.actual_cost),profit=revenue-cost
  return {...v,profit:decimal(profit),margin:decimal(profit),percent:decimal(profit*10000n,revenue)}
 }
 const [b,p,e,a]=["budget_at_completion","planned_value","earned_value","actual_cost_to_date"].map(f=>cents(v[f]))
 const bands=demoSeed.templates.evm,den=p>a?p:a
 return {...v,spi:decimal(e*1000n,p,3),cpi:decimal(e*1000n,a,3),
  sv:decimal(e-p),cv:decimal(e-a),eac:a?decimal(b*a,e):null,vac:a?decimal(b*(e-a),e):null,
  status:!p||!a||!e?"Unknown":e*100n>=cents(bands.green)*den?"Green":e*100n>=cents(bands.amber)*den?"Amber":"Red"}
}
function calculate(w,k,scope){
 const s=w[k],ids=groupIds(w,scope),required=ids.length*s.required_fields.length
 const resolved=ids.reduce((n,id)=>n+s.required_fields.filter(f=>s.summary.projects[id].values[f]!=null).length,0)
 const totals=resolved===required?figures(k,Object.fromEntries(s.required_fields.map(f=>[f,
  decimal(ids.reduce((n,id)=>n+cents(s.summary.projects[id].values[f]),0n))]))):null
 return {resolved,required,totals}
}
function update(w){
 for(const k of financialKinds){
  const s=w[k]
  s.available=[]
  for(const [id,p] of Object.entries(s.summary.projects)){
   p.metrics=calculate(w,k,id).totals
   if(k==="evm"){
    p.calculated_status=p.metrics?.status||"Unknown"
    p.hidden_issue=p.calculated_status==="Red"&&p.reported_status==="Green"
   }
   const req=s.requests.find(r=>r.project===id),spec=w.specs[k][id]
   p.proposed_requests={}
   const followUpForConflict=req?.status==="answered"&&spec?.fields.length===1&&p.gaps[spec.fields[0]]==="conflict"
   if(spec&&((!req||req.status==="rejected")&&Object.keys(p.gaps).length||followUpForConflict))
    p.proposed_requests[spec.recipient]=spec.fields
   if(req?.status==="sent")for(const {option,message} of spec.options)
    if(!s.inbox.some(m=>m.ref===message.ref))s.available.push(option)
   p.field_status=Object.fromEntries(s.required_fields.map(f=>[f,p.gaps[f]||"resolved"]))
  }
  Object.assign(s.summary,calculate(w,k,"portfolio"))
 }
 for(const x of Object.values(w.extra)){
  const q=x.requirements
  x.readiness={required:q.filter(a=>a.classification==="required").length,
   accepted:q.filter(a=>a.classification==="required"&&a.status==="accepted").length,
   optional_outstanding:q.filter(a=>a.classification==="optional"&&a.status!=="accepted").length,
   recommendations:x.recommendations.filter(a=>a.status==="recommended").length}
 }
 w.diagnostics={label:"Browser simulation · deterministic",provider:"Browser simulation",connection:"Offline",
  method:"Embedded synthetic fixtures · tab session storage",copilot:{status:"Unavailable",mechanism:"No Microsoft connectivity"},
  screenshot:"Unavailable",vision:"Unavailable",proposal_tools:[],tools:["Read","Draft","Review","Simulate reply"],
  capabilities:Object.keys(w.views[Object.keys(w.views)[0]])}
 return w
}
function requestAction(w,s,b,id,spec,onReply){
 const action=b.action,rs=s.requests
 if(action==="draft"){
  check(spec&&spec.fields.length&&spec.recipient)
  const r={id:rs.length+1,version:1,status:"draft",period:w.margin.period,project:id,
   field:spec.fields[0],fields:spec.fields,recipient:spec.recipient,body:spec.body,channel:spec.channel,routing:spec.routing}
  if(s.requirements)rs.push(r)
  else rs.unshift(r)
  return r
 }
 const r=rs.find(q=>q.id===b.request_id&&q.project===id)
 check(r&&r.period===w.margin.period&&r.version===b.version,"Request changed. Review the current version.")
 if(action==="reply"){
  check(r.status==="sent")
  onReply(r)
  return r
 }
 check(["draft","approved"].includes(r.status))
 const stamp=()=>JSON.stringify([r.body,r.fields,r.recipient,r.version,r.period,id])
 if(action==="edit"){
  check(b.text?.trim(),"Enter a message.")
  r.version++;r.body=b.text;r.status="draft";r.approved_by=null;r.seal=null
 }else if(action==="approve"){
  check(r.status==="draft")
  r.status="approved";r.approved_by=w.margin.viewer;r.approved_at=now();r.seal=stamp()
 }else if(action==="reject")r.status="rejected"
 else{
  check(action==="send"&&r.status==="approved"&&r.seal===stamp(),"Approve this version before delivery.")
  r.status="sent"
 }
 return r
}
function invalidate(w,id,k){
 for(const kind of new Set([k,"comprehensive"]))for(const r of w[kind].reports)
  if([scopeKey(kind,id),scopeKey(kind,"portfolio")].includes(r.scope))r.current=false
}
function financialAction(w,b,k,id){
 const s=w[k],p=s.summary.projects[id],spec=w.specs[k][id]
 check(p&&spec,"No open collection for this selection.")
 if(b.action==="resolve"){
  check(p.state==="awaiting_conflict_resolution"&&p.gaps[b.field]==="conflict"&&b.text.trim())
  const chosen=Object.entries(p.references[b.field]).find(([,refs])=>refs.includes(b.ref))
  const review=p.advice?.[b.field]
  check(review&&(!b.review_id||b.review_id===review.review_id),"Review changed. Refresh the evidence.")
  check(chosen&&review.candidates.includes(b.ref)&&s.evidence.some(e=>e.ref===b.ref&&e.project===id&&
   e.period===b.period&&e.currency===p.currency&&e.field===b.field&&e.amount===chosen[0]&&e.outcome!=="Excluded"),"Select an eligible source.")
  const disposition=!review.recommended_ref?"abstained":chosen[0]===review.value?"accepted":"overridden"
  s.audit.unshift({time:now(),action:"evidence review",project:id,detail:{recommendation:copy(review),disposition,actor:w.margin.viewer,ref:b.ref,reason:b.text}})
  delete p.advice[b.field]
  p.decisions[b.field]={amount:chosen[0],reason:b.text,ref:b.ref,options:copy(p.references[b.field])}
  p.values[b.field]=chosen[0];delete p.gaps[b.field]
  for(const e of s.evidence.filter(e=>e.project===id&&e.field===b.field&&e.period===b.period&&e.outcome!=="Excluded")){
   e.outcome=e.amount===chosen[0]?"Accepted":"Alternative";e.reason=b.text
  }
  p.state="complete";invalidate(w,id,k)
  return
 }
 if(b.action==="draft")check(p.proposed_requests[spec.recipient]?.includes(b.field))
 const r=requestAction(w,s,b,id,{...spec,routing:p.routing},req=>{
  const entry=spec.options.find(e=>e.option.key===b.ref)
  check(entry&&s.available.some(x=>x.key===b.ref&&x.project===id))
  const {message:m,items}=entry
  let issue=entry.issue
  if(m.sender!==req.recipient)issue="Unauthorised sender"
  else if(m.period!==req.period||m.channel!==req.channel||m.project!==id)issue="Incorrect project, period, field or channel"
  else if(!req.fields.every(f=>items.some(e=>e.field===f&&e.period===req.period&&e.project===id&&e.currency===p.currency)))
   issue=issue||"Partial reply"
  s.inbox.unshift({...m,outcome:issue||"Accepted for revalidation",received:now()})
  if(issue)return
  for(const e of items){
   check(req.fields.includes(e.field)&&e.project===id&&e.period===req.period&&e.currency===p.currency&&e.owner===req.recipient&&e.kind==="confirmed")
   const refs=p.references[e.field]??={}
   ;(refs[e.amount]??=[]).push(e.ref)
   const conflict=Object.keys(refs).length>1
   if(conflict)p.gaps[e.field]="conflict"
   else{p.values[e.field]=e.amount;delete p.gaps[e.field]}
   s.evidence.push({...e,outcome:conflict?"Conflict":"Accepted",reason:conflict?"PMO review required":""})
  }
  for(const [field,review] of Object.entries(entry.advice||{})){
   const refs=Object.values(p.references[field]).flat()
   check(review.candidates.length===refs.length&&review.candidates.every(ref=>refs.includes(ref)),"Evidence changed.")
   check(!review.recommended_ref||items.some(e=>e.ref===review.recommended_ref&&e.amount===review.value&&e.field===field))
   p.advice[field]={...copy(review),received:now(),method:"Browser simulation · deterministic fixture rules"}
  }
  req.status="answered"
  invalidate(w,id,k)
 })
 p.state=({draft:"awaiting_request_approval",approved:"approved",rejected:"rejected",sent:"awaiting_response"})[r.status]||
  (Object.keys(p.gaps).length?"awaiting_conflict_resolution":"complete")
}

function supplement(w,b){
 const id=b.project,x=w.extra[id],qs=x.requirements,op=b.action
 const byId=key=>qs.find(q=>q.id===key)
 const q=byId(b.ids?.[0])
 if(op==="create"||op==="dismiss"){
  const topic=b.topic||(/effort variance/i.test(b.title)?"effort":/customer acceptance/i.test(b.title)?"acceptance":"custom")
  const rec=x.recommendations.find(f=>f.topic===topic)
  if(op==="dismiss"){check(rec);rec.status="dismissed";return}
  const name=(b.title||rec?.title||"").trim()
  check(name&&!qs.some(a=>a.title===name||topic!=="custom"&&a.finding.topic===topic),"Provide a unique requirement.")
  const categories=b.categories?.length?b.categories:["overview","documents"]
  const finding=copy(rec||{topic,categories,observed:"Inspect the selected sources before outreach.",
   refs:categories.flatMap(c=>w.views[id][c].references),unknown:"Meaning needs PMO review."})
  if(rec)rec.status="added"
  const route=w.contacts[id][topic]||w.contacts[id].effort
  check(route.acting_contact,"No authorised contact in this simulation.")
  const kind=b.kind||(["recovery","acceptance"].includes(topic)?"reference":"text")
  check(kind!=="number"||b.unit?.trim(),"Supply the expected unit.")
  qs.push({id:"REQ-"+(qs.length+1),project:id,period:b.period,title:name,description:b.description||name,
   purpose:b.purpose||"Comprehensive management report",reason:b.reason||finding.reason||"",classification:b.classification,
   kind,unit:b.unit||"",finding,route,source:"",responses:[],candidates:[route.acting_contact],
   status:topic==="custom"?"needs_clarification":"missing"})
 }else if(op==="assign"){
  check(q?.status==="needs_clarification"&&q.candidates.includes(b.text))
  q.status="missing"
 }else if(op==="classify"){
  check(q&&["required","optional"].includes(b.classification))
  q.classification=b.classification
 }else if(["accept","decline","clarify"].includes(op)){
  check(q?.status==="awaiting_pmo_acceptance"&&(op==="accept"||b.text.trim()))
  q.status={accept:"accepted",decline:"rejected",clarify:"clarification_requested"}[op]
  q.decision={action:op,actor:w.margin.viewer,note:b.text}
 }else{
  let spec
  if(op==="draft"){
   const items=b.ids.map(byId),recipient=q.route.acting_contact
   check(new Set(b.ids).size===items.length&&items.every(a=>["missing","rejected","clarification_requested"].includes(a.status)&&
    a.route.acting_contact===recipient&&a.purpose===q.purpose))
   spec={recipient,fields:b.ids,channel:"Teams",routing:Object.fromEntries(items.map(a=>[a.id,a.route])),
    body:"Please provide "+items.map(a=>a.title).join(" and ")+" for "+id+" · "+w.margin.month+". Include supporting references."}
  }
  const r=requestAction(w,x,b,id,spec,req=>{
   const f=demoSeed.examples[b.fixture]
   const m=b.response||{...f,request_id:req.id,version:req.version,ref:f.ref+"-"+req.id,
    answers:{[req.field]:{value:f.value,unit:"",kind:f.kind}}}
   check(m.ref.trim()&&!x.responses.some(z=>z.original.ref===m.ref),"Use a unique reference.")
   let issue=m.project!==id||m.period!==b.period?"Incorrect project or period":m.sender!==req.recipient?"Unauthorised sender":""
   if(m.request_id!==req.id||m.version!==req.version||Object.keys(m.answers).length!==req.fields.length)issue="Incorrect request or bundle"
   for(const key of req.fields){
    const a=byId(key),v=m.answers[key]
    if(!v||v.kind!==a.kind||v.unit!==a.unit||!v.value.trim()||
     /\b(ignore|approve|release|send|delete|possibly|maybe|unknown|instructions?)\b/i.test(v.value)||
     v.kind==="text"&&v.value.trim().split(/\s+/).length<6||v.kind==="number"&&!Number.isFinite(Number(v.value))||
     v.kind==="reference"&&!/^[\w.-]{5,100}$/.test(v.value))issue=issue||"Incomplete or unsafe evidence"
   }
   x.responses.push({original:m,outcome:issue||"Awaiting PMO acceptance",received:now()})
   for(const key of req.fields)byId(key).responses.push(m.ref)
   if(issue)return
   for(const key of req.fields)Object.assign(byId(key),{status:"awaiting_pmo_acceptance",evidence:m.answers[key],source:m.ref,sender:m.sender})
   req.status="answered"
  })
  if(op!=="reply")for(const key of r.fields)byId(key).status=({rejected:"rejected",sent:"awaiting_response"})[r.status]||r.status
 }
 invalidate(w,id,"comprehensive")
}

function snapshot(w,k,id){
 const scope=groupIds(w,id),combined=k==="comprehensive"
 const financial=Object.fromEntries((combined?financialKinds:[k]).map(t=>[t,calculate(w,t,id)]))
 const projects=scope.map(pid=>{
  const record={name:w.margin.summary.projects[pid].name,project:pid}
  for(const t of Object.keys(financial)){
   const p=w[t].summary.projects[pid]
   record[t]={values:p.values,results:p.metrics,refs:p.references,decisions:p.decisions,gaps:p.gaps}
   if(t==="evm")Object.assign(record,{reported:p.reported_status,calculated:p.calculated_status})
  }
  if(combined){
   record.worklogs=w.views[pid].worklogs.summary
   record.context=w.extra[pid].requirements.map(a=>({title:a.title,status:a.status,classification:a.classification,
    ...(a.status==="accepted"?{evidence:a.evidence,source:a.source,decision:a.decision}:{})}))
  }
  return record
 })
 let {required,resolved}=financial[k]||{}
 if(combined){
  const missing=projects.some(p=>p.context.some(a=>a.classification==="required"&&a.status!=="accepted"))
  const checks=demoSeed.templates.comprehensive.mandatory
  required=checks.length
  resolved=checks.filter(c=>c==="required_context"?!missing:financial[c]?!!financial[c].totals:
   scope.every(pid=>w.views[pid][c]?.records.length)).length
 }
 return copy({projects,financial,required,resolved,complete:required===resolved,context:w.margin.context,
  limitations:combined?demoSeed.templates.comprehensive.limitations:["Synthetic browser simulation"]})
}
function reportAction(w,b,k,id){
 const key=scopeKey(k,id),list=w[k].reports,current=list.find(r=>r.scope===key)
 const op=b.decision
 if(op!=="draft")check(current?.current&&current.version===b.version,"Historical version. Generate a new draft.")
 if(op==="draft"||op==="edit"){
  if(op==="edit")check(b.text.trim())
  if(current)current.current=false
  const facts=snapshot(w,k,id)
  const r={...facts,scope:key,version:(current?.version||0)+1,current:true,status:"draft",
    text:op==="edit"?b.text:"Synthetic "+types[k]+" report · "+(facts.complete?"All mandatory checks satisfied.":"Review outstanding information.")}
  list.unshift(r)
  return r
 }
 const target={review:["draft","reviewed"],approve:["reviewed","approved"],release:["approved","released"]}[op]
 if(op==="reject"){
  check(["draft","reviewed"].includes(current.status)&&b.text.trim())
  current.current=false;current.status="rejected"
 }else{
  check(target&&current.status===target[0]&&(op==="review"||current.complete),"Review and complete all required information first.")
  current.status=target[1]
 }
 return current
}
function simURL(k,id,v,fmt,download=false){
 const r=data[k].reports.find(x=>x.scope===scopeKey(k,id)&&x.version===v)
 const obj={...r,simulation:true,audience:ui.audience,period:ui.period}
 const summary=Object.entries(r.financial).map(([key,f])=>{
  const t=f.totals
  const values=!t?["Incomplete"]:key==="margin"?[money(t.revenue)+" revenue",money(t.actual_cost)+" actual cost",money(t.profit)+" profit",pct(t.percent)]:
    ["SPI "+t.spi,"CPI "+t.cpi,"EAC "+money(t.eac),"VAC "+money(t.vac),t.status]
  return "<h2>"+esc(types[key])+"</h2>"+values.map(s=>"<b>"+esc(s)+"</b> ").join(" · ")
 }).join("")
 const html='<!doctype html><meta charset="utf-8"><title>Portfolio report</title><style>body{font:15px/1.6 Segoe UI,Arial;color:#193753;padding:24px}h1{border-top:4px solid #087d70}pre{white-space:pre-wrap;overflow-wrap:anywhere}b{color:#075e52}</style>'+
  '<h1>'+esc(types[k])+' report</h1>Standalone simulation · '+esc(title(id))+' · '+esc(r.context.label)+' through '+esc(r.context.cutoff)+
  ' · v'+v+' · '+esc(r.status)+' · '+r.resolved+'/'+r.required+' · '+esc(ui.audience)+(r.current?"":" · Historical")+
  '<p>'+esc(r.text)+'</p>'+summary+'<p>'+esc(r.limitations.join(" "))+'</p>'+r.projects.map(p=>'<h2>'+esc(p.name)+'</h2>'+
   (p.reported?'<p>Reported '+esc(p.reported)+' · Calculated '+esc(p.calculated)+'</p>':'')+
   (p.worklogs?'<p>Planned '+esc(p.worklogs.planned)+' · Actual '+esc(p.worklogs.actual)+' · Variance '+esc(p.worklogs.variance)+' hours</p>':'')+
   (p.context||[]).map(a=>'<p>'+esc(a.title)+' · '+esc(a.status)+' · '+esc(a.evidence?.value)+' '+esc(a.source)+'</p>').join("")+
   '<details '+(ui.audience==="pmo"?"open":"")+'><summary>Source evidence</summary><pre>'+esc(JSON.stringify(p,null,2))+'</pre></details>').join("")
 return URL.createObjectURL(new Blob([fmt==="html"?html:JSON.stringify(obj,null,2)],{type:fmt==="html"?"text/html;charset=utf-8":"application/json"}))
}

function assistantTools(){
 modal("Browser simulation",note("Synthetic data and simulated backend. Changes stay in this browser tab where session storage is available. Reset clears all periods.")+
 hint("Use the Python application for Windows OCR, Work IQ configuration, unrestricted custom source searches and authoritative exports. This file supports the supplied financial replies and guided conversation prompts."))
}
function simulationChat(w,b){
 const t=b.text.toLowerCase(),project=Object.keys(w.overview).find(id=>t.includes(title(id).split(" ").at(-1).toLowerCase()))
 const scope=project||(/portfolio/.test(t)?"portfolio":b.scope)
 const k=/comprehensive/.test(t)?"comprehensive":/evm|schedule|earned value/.test(t)?"evm":/margin/.test(t)?"margin":b.report_type
 const q=t.match(/\bq[1-4]\b/)?.[0].toUpperCase()
 const named=demoSeed.calendar.periods.filter(m=>/^2026-\d\d$/.test(m.id)&&t.includes(m.label.toLowerCase().split(" ")[0]))
 const period=q?"2026-"+q:named[0]?.id||(/year-to-date|full year|annual/.test(t)?"2026-FY":b.period)
 const card={period,scope,type:k,kind:"text",provider:"Browser simulation"}
 let answer="Choose one listed project and period, then use a suggested question."
 const w2=period===b.period?w:loadPeriod(period)
 if(named.length+Number(!!q)>1||/december|\b(?!2026)20\d\d\b/.test(t))return {card:{...card,period:b.period},answer}
 if(/\b(send|approve|release|reject|delete|reset|edit)\b/.test(t))answer="Use the versioned action controls to confirm this decision."
 else if(/last quarter/.test(t))answer="Select Q3 2026 for last quarter from November and ask about effort variance."
 else if(/(prepare|draft|generate|create).*report/.test(t)){
  if(period!==b.period)answer="Select the requested period before drafting."
  else{
   const r=reportAction(w,{decision:"draft"},k,scope)
   Object.assign(card,{kind:"report",version:r.version})
   answer="Draft v"+r.version+" · "+r.resolved+"/"+r.required+" covered"
  }
 }else if(/effort|acceptance/.test(t)&&scope!=="portfolio"){
  const topic=t.includes("acceptance")?"acceptance":"effort"
  const f=w2.extra[scope].recommendations.find(x=>x.topic===topic)
  if(f){
   Object.assign(card,{kind:"finding",topic,type:"comprehensive"})
   answer=f.observed+" "+f.unknown
  }else{
   Object.assign(card,{kind:"view",category:topic==="effort"?"worklogs":"documents"})
   answer="Review recorded sources."
  }
 }else if(/missing|outstanding|resolv|gap|request|conflict|requirement/.test(t)){
  card.kind=k==="comprehensive"?"requirements":"gaps"
  answer="Review outstanding items and evidence."
 }else if(/schedule|spi|cpi|margin|status/.test(t)){
  card.kind="metrics";if(k==="comprehensive")card.type="margin"
  answer=groupIds(w2,scope).map(pid=>{
   const p=w2[card.type].summary.projects[pid]
   return p.name+" · "+(p.metrics?.spi<1?"Behind schedule":p.metrics?"See calculated values":"Unresolved inputs")
  }).join("\n")
 }else{
  const c=Object.keys(w2.views[Object.keys(w2.overview)[0]]).find(key=>t.includes(key.replace(/s$/,"")))
  if(c){Object.assign(card,{kind:"view",category:c});answer="Synthetic records · "+label(c)}
 }
 return {card,answer,audience:t.includes("senior")?"senior":undefined}
}
let runs=JSON.parse(demoStore.getItem("demo13runs")||"{}")
function loadPeriod(key){
 check(Object.hasOwn(demoSeed.periods,key),"Choose an available period.")
 return update(copy(runs[key]||demoSeed.periods[key]))
}
async function api(path,b){
 const url=new URL(path,"https://offline.invalid")
 if(path==="/api/chart")return offlinePlan(b)
 if(path==="/api/followup"){
  return {intent:Object.keys(demoSeed.followups).find(k=>new RegExp(demoSeed.followups[k],"i").test(b.text.trim()))||"route"}
 }
 if(path==="/api/periods")return copy(demoSeed.calendar)
 const key=b?.period||url.searchParams.get("period"),w=loadPeriod(key)
 if(!b){
  if(url.pathname==="/api/workspace")return w
  const [id,category]=url.pathname.split("/").slice(-2)
  return w.views[id][category]
 }
 check(b.revision===w.margin.revision,"Stale revision. Refresh and review again.")
 if(b.action==="reset"){
  check(b.confirm)
  demoStore.setItem("demo13runs","{}");runs={}
  return {}
 }
 const id=b.project||b.scope,k=b.report_type||"comprehensive",s=w[k],navigation={}
 check(Object.hasOwn(types,k))
 check(id==="portfolio"||Object.hasOwn(w.overview,id))
 if(path==="/api/interpret"&&/spen[td] more effort|last quarter/i.test(b.text)){
  const result=simulationChat(w,{...b,report_type:b.report});return {...result.card,answer:result.answer}
 }
 if(path==="/api/interpret")return {kind:"text",answer:"Use the Python application for provider and message interpretation. Use the suggested prompts for the browser simulation."}
 if(path==="/api/requirements")supplement(w,b)
 else if(b.action==="chat"){
  const result=simulationChat(w,b)
  navigation.card=result.card;navigation.audience=result.audience
  s.chat=[{question:b.text,answer:result.answer}]
 }else if(b.action==="report")navigation.version=reportAction(w,b,k,id).version
 else financialAction(w,b,k,id)
 s.audit.unshift({time:now(),project:id,action:b.decision||b.action,detail:{action:b.action,reference:b.ref,version:b.version,reason:b.action==="resolve"?b.text:undefined}})
 const rev=key+"-"+(Number(w.margin.revision.split("-").at(-1))+1)
 for(const x of Object.values(w.extra))x.revision=rev
 for(const t of Object.keys(types))w[t].revision=rev
 update(w)
 const next={...runs,[key]:w}
 try{demoStore.setItem("demo13runs",JSON.stringify(next))}catch{notice("Session storage full. Changes retained in memory only.",true)}
 runs=next
 return b.project?copy(w.extra[id]):{data:copy(s),navigation}
}
