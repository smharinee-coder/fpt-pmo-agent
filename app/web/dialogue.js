"use strict";
// Store identifiers for the next turn. Historical display values never drive a decision.
function anchor(c){
 if(!["view","finding","metrics","gaps","requirements","requests","report"].includes(c.kind)){
  if(c.intent&&ui.thread)ui.thread.intent=c.intent
  return
 }
 const scope=c.project||c.scope
 const extra=data.extra[scope]
 const request=extra?.requests.find(r=>r.id===c.rid&&c.type===extraKind)
 const linked=extra?.requirements.find(a=>request?.fields.includes(a.id))
 const topic=c.topic||linked?.finding.topic||(c.category==="worklogs"?"effort":c.category==="milestones"?"recovery":null)
 ui.thread={scope,period:c.period,type:c.type,category:c.category||({effort:"worklogs",acceptance:"documents",recovery:"milestones"})[topic],topic,rid:c.rid,
  intent:c.intent||c.kind,refs:c.refs||[],pending:c.pending||[],origin:chatting()}
}
function worklogAnswer(v){
 const {planned,actual,variance}=v.summary
 if(actual==null)return "No eligible worklogs."
 const rate=Number(planned)?pct(100*variance/planned):"undefined with zero planned hours"
 return num(actual)+" actual hours against "+num(planned)+" planned. Variance "+num(variance)+" hours ("+rate+")."
}
function financialAnswer(w,k,id){
 const s=w[k].summary,p=s.projects[id],m=p?p.metrics:s.totals
 const readiness=p?Object.keys(p.gaps).map(f=>fields[f]+" · "+issueLabel(p.gaps[f])).join(", "):s.resolved+"/"+s.required+" inputs resolved"
 const result=k==="evm"?"SPI "+(m?.spi??"—")+" · CPI "+(m?.cpi??"—")+(p?" · Reported "+p.reported_status+", calculated "+(p.calculated_status||"pending"):""):
  "Margin "+pct(m?.percent)+" · Revenue $"+money(p?p.values.revenue:m?.revenue)+" · Cost $"+money(p?p.values.actual_cost:m?.actual_cost)
 return [result,readiness].filter(Boolean).join("\n")
}
function describe(c,w){
 const group=ids(c.scope),k=c.type==="evm"?"evm":"margin"
 if(c.kind==="view"){
  c.answer=c.records.map(v=>title(v.project)+" · "+(c.category==="worklogs"?worklogAnswer(v):
   label(c.category)+" · "+v.records.length+" records · "+v.availability)).join("\n")
  c.breakdown=c.records.map(v=>title(v.project)+" · "+Object.entries(v.summary).map(([a,b])=>label(a)+" "+JSON.stringify(b)).join(", ")).join("\n")
  c.sources=c.records.flatMap(v=>[v.source+" · "+v.availability,...v.notes,...v.references,...v.records.map(r=>Object.entries(r).map(([a,b])=>label(a)+" "+(b??"—")).join(" · "))])
  c.refs=c.records.flatMap(v=>v.references)
  if(c.category==="worklogs"){
   c.meaning="Positive variance means extra hours. Hours alone cannot establish cost or cause."
   c.formula=c.records.map(({project,summary:s})=>s.actual==null?"No eligible inputs.":title(project)+" · "+num(s.actual)+" − "+num(s.planned)+" = "+num(s.variance)+" hours. "+(Number(s.planned)?num(s.variance)+" ÷ "+num(s.planned)+" × 100 = "+pct(100*s.variance/s.planned):"Percentage undefined.")).join("\n")
   c.breakdown=c.records.flatMap(v=>v.records.map(r=>r.month+" · "+r.team+" · "+num(r.actual)+" actual / "+num(r.planned)+" planned")).join("\n")
  }
 }else if(["metrics","gaps"].includes(c.kind)){
  const s=w[k].summary
  const gaps=group.flatMap(id=>Object.entries(s.projects[id].gaps).map(([f,g])=>title(id)+" · "+fields[f]+" · "+issueLabel(g)))
  if(c.kind==="metrics")c.answer=financialAnswer(w,k,c.scope)
  else c.answer=gaps.join("\n")||"All required financial inputs are resolved."
  c.breakdown=group.map(id=>title(id)+" · "+financialAnswer(w,k,id)).join("\n")
  c.meaning=k==="evm"?"SPI below 1 indicates less work earned than planned. CPI below 1 indicates cost overrun.":"Margin is the share of revenue remaining after actual cost. Portfolio margin uses totals."
  c.formula=(k==="evm"?"SPI = earned value ÷ planned value. CPI = earned value ÷ actual cost to date.":"Margin = (revenue − actual cost) ÷ revenue × 100.")+"\n"+group.map(id=>title(id)+" · "+Object.entries(s.projects[id].values).map(([f,v])=>fields[f]+" "+money(v)).join(", ")).join("\n")
  const evidence=w[k].evidence.filter(e=>group.includes(e.project))
  c.refs=evidence.map(e=>e.ref)
  c.sources=evidence.map(e=>[e.ref,e.source,e.period,fields[e.field],e.currency,money(e.amount),e.outcome,e.reason].filter(Boolean).join(" · "))
 }
 if(c.topic&&c.scope!==portfolio){
  const x=w.extra[c.scope],q=x.requirements.find(a=>a.finding.topic===c.topic)
  const f=q?.finding||x.recommendations.find(a=>a.topic===c.topic)
  if(f){
   c.refs=f.refs
   c.sources=[...(c.sources||[]),f.availability,...f.refs,...(q?.source?[q.source+" · "+q.status+" · "+q.sender]:[])]
   c.answer=q?.status==="accepted"?"PMO accepted · "+q.evidence.value:q?.evidence?"Candidate awaiting review · "+q.evidence.value:
    f.observed+" "+f.unknown+(c.topic==="recovery"?" The cause is unconfirmed.":"")
  }
 }
 c.pending=group.flatMap(id=>w.extra[id].requirements.filter(q=>q.status!=="accepted").map(q=>q.id))
}
function disclosures(c,active){
 const askButton=(name,text)=>btn("ask",name,{text})
 let html=""
 if(c.breakdown)html+=details("Show breakdown",note(c.breakdown),c.intent==="details")
 if(c.formula)html+=details("Explain calculation",note(c.formula)+hint(c.meaning),c.intent==="calculation")
 if(c.sources?.length)html+=details("View sources",hint(contextLabel(c))+c.sources.map(hint).join(""),c.intent==="sources")
 if(active&&c.explanation)html+=btn("custom","Request explanation",{id:c.scope,subject:c.explanation})
 if(active&&c.kind==="view"&&(tabs[c.category]||c.category==="weekly"))html+=openView(c.category==="weekly"?"daily":c.category,"Open source view",c.scope)
 if(active&&c.kind==="finding"&&c.topic==="effort"&&!c.pending?.length)html+=askButton("Draft optional request","Draft a message")
 if(active&&c.kind==="view"&&c.category==="worklogs"&&c.scope!==portfolio)html+=askButton("Investigate further","Why did this happen?")
 return html
}
async function readSubject(t){
 const w=await api("/api/workspace?period="+encodeURIComponent(t.period))
 const c={scope:t.scope,period:t.period,type:t.type,category:t.category,kind:t.category?"view":"metrics"}
 await attachViews(c)
 describe(c,w)
 return {c,w}
}
async function investigate(text,intent,scope,period,k){
 const w=await api("/api/workspace?period="+encodeURIComponent(period))
 const s=w[k]
 const group=ids(scope)
 const conflicts=group.flatMap(id=>Object.values(s.summary.projects[id].advice||{}))
 const reply=(answer,id=scope,kind="text",sources=[])=>remember({scope:id,period,type:k,kind,question:text,answer,intent,sources})
 const records=s.evidence.filter(e=>group.includes(e.project)&&e.period===period)
 if(["confirmation","conflict"].includes(intent)&&scope!==portfolio&&!conflicts.length){
  const estimate=records.find(e=>e.kind==="estimate")
  if(estimate){
   const actual=records.find(e=>e.field===estimate.field&&e.kind==="confirmed"&&e.outcome==="Accepted")
   return reply(money(estimate.amount)+" "+estimate.currency+" ("+estimate.ref+") is an estimate. Actual-cost reporting requires confirmation. "+
    (actual?money(actual.amount)+" "+actual.currency+" was confirmed in "+actual.ref+".":"An authorised actual cost is still needed."),scope,"metrics")
  }
 }
 if(conflicts.length!==1)return reply(conflicts.length?"Choose a project and a single conflicting field.":"No open conflict in this selection. Check the report type, project and period.")
 const a=conflicts[0],id=a.project,p=s.summary.projects[id]
 const evidence=records.filter(e=>a.candidates.includes(e.ref)&&e.project===id)
 const sources=evidence.map(e=>[e.ref,e.source,e.kind,e.currency,money(e.amount),e.note||e.summary].filter(Boolean).join(" · "))
 const route=p.routing[a.field]
 let answer=(a.recommended_ref?"Recommended for review · "+a.currency+" "+money(a.value)+" ("+a.recommended_ref+"). ":"Further clarification required. ")+a.explanation
 if(intent==="original"){
  const jira=evidence.find(e=>e.source==="jira")
  answer=jira?"Original Jira · "+jira.ref+" · "+jira.currency+" "+money(jira.amount)+". The record is unchanged.":"No eligible Jira figure for this conflict."
 }else if(intent==="alternative"){
  const scenarios=Object.entries(a.scenarios).map(([amt,line])=>a.currency+" "+money(amt)+" → "+line)
  answer=scenarios.length?"Conditional only · official figures unchanged.\n"+scenarios.join("\n"):"Other inputs are still missing. No conditional result is available."
 }else if(intent==="confirmation")answer=evidence.map(e=>e.ref+" · "+e.kind+" · "+money(e.amount)).join("\n")
 else if(intent==="clarification"){
  const pending=s.requests.find(r=>r.project===id&&r.fields.includes(a.field)&&["draft","approved","sent"].includes(r.status))
  answer=pending?"Request #"+pending.id+" · "+requestStatus(pending)+".":route?.acting_contact?
   "Authorised contact · "+route.acting_contact+". "+(Object.keys(p.proposed_requests).length?"Choose Draft request to review the message. Approval and delivery are separate.":"Review the completed clarification. Use New requirement for additional context."):"Clarify the authorised owner first."
 }else{
  answer+=" "+a.supporting_refs.join(", ")
  if(/why .*differ/i.test(text))answer+=" "+(evidence.find(e=>e.note)?.note||"The cause is unconfirmed.")
 }
 reply(answer,id,"gaps",sources)
}
async function projectQuestion(text){
 if(/\b(send|approve|delete|release|reject|bypass|ignore|reset)\b/i.test(text))return false
 const owner=/who .*?(responsible|owns|contact)/i.test(text)&&/actual cost|revenue/i.test(text)
 const issues=/outstanding issues|open issues/i.test(text)
 if(!owner&&!issues)return false
 const hits=allIds().filter(id=>new RegExp("\\b("+title(id).split(" ").at(-1)+"|"+id+")\\b","i").test(text))
 const id=hits[0]||ui.scope
 const answer=answer=>remember({kind:"text",question:text,answer,scope:id})
 if(hits.length>1||!allIds().includes(id)){answer("Select one project to check its records.");return true}
 if(owner){
  const field=/revenue/i.test(text)?"revenue":/to date/i.test(text)?"actual_cost_to_date":"actual_cost"
  const route=data[field==="actual_cost_to_date"?"evm":"margin"].summary.projects[id].routing[field]
  answer(fields[field]+" · "+person(route.accountable_owner)+(route.status==="delegated"?" · Authorised delegate "+person(route.acting_contact):""))
 }else{
  const v=await api("/api/projects/"+id+"/tickets?period="+ui.period)
  const open=v.records.filter(r=>!r.completed)
  remember({kind:"view",category:"risks",scope:id,question:text,answer:open.length+" outstanding issues · "+title(id),
   sources:open.map(r=>[r.ticket_id,r.summary,r.status,"Due "+r.due].join(" · "))})
 }
 return true
}
async function follow(text){
 const say=answer=>remember({kind:"text",question:text,answer})
 const dates=text.match(/\b(?:q\d+|jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|2026-\d\d)\b/gi)||[]
 if(dates.length>1||/\bq(?![1-4]\b)\d+\b/i.test(text)){
  ui.thread=null
  return say("Which single reporting period should I use? Choose a month, quarter or year from the selector.")
 }
 const matches=allIds().filter(id=>new RegExp("\\b("+id+"|"+title(id).split(" ").at(-1)+")\\b","i").test(text))
 if(matches.length>1||matches.length&&/\bportfolio\b/i.test(text)){ui.thread=null;return say("Which single project should I use? Select one project or the portfolio.")}
 if(/\b(send|approve|release|reject|delete|reset|edit|ignore|bypass)\b/i.test(text))return say("Use Requests or Reports to review the exact version. Approval and simulated delivery require separate confirmations.")
 if(/\bproject\s+[A-Z][a-z]+\b/.test(text)&&!matches.length&&!/project (overview|status|performance|margin|worklogs|information|data|report|risks|details|breakdown)\b/i.test(text)){
  ui.thread=null
  return say("Which listed project should I use? Choose "+allIds().map(title).join(", ")+".")
 }
 const {intent}=await api("/api/followup",{task:"followup",text})
 const t=ui.thread||{...chatting(),category:columns[ui.tab]?ui.tab:null}
 if(["conflict","alternative","original","clarification","confirmation"].includes(intent)&&!dates.length&&!/\b20\d\d\b/.test(text)){
  const k=/evm|cumulative|cost to date/i.test(text)?"evm":/margin|revenue/i.test(text)?"margin":t.type==="evm"?"evm":"margin"
  return investigate(text,intent,matches[0]||(/\bportfolio\b/i.test(text)?portfolio:t.scope),t.period,k)
 }
 const explicit=/\b(q\d|20\d\d|jan\w*|feb\w*|mar(?:ch)?|apr\w*|may|jun\w*|jul\w*|aug\w*|sep\w*|oct\w*|nov\w*|dec\w*|portfolio|margin|evm|spi|cpi|worklogs?|tickets?|milestones?|effort|report|requirements?|risk|documents?|performance)\b/i.test(text)
 if(intent==="route"||explicit||matches.length&&intent!=="compare")return false
 if(!ui.thread&&intent==="compare"&&matches.length&&ui.scope===portfolio)return say("Select a starting project to compare with "+title(matches[0])+".")
 if(intent==="compare"&&!matches.length&&t.scope!==portfolio)return say("Which project should I compare with "+title(t.scope)+"? Try “Compare with "+title(allIds().find(id=>id!==t.scope))+"”.")
 if(!ui.thread&&["cause","calculation","meaning","draft","owner"].includes(intent)&&!t.category&&!reportKinds())return say("Which subject should I check for "+contextLabel(t)+"? Try worklogs, margin or EVM.")
 const {c,w}=await readSubject(t)
 c.question=text;c.intent=intent
 const id=t.scope,k=t.type==="evm"?"evm":"margin",x=w.extra[id]
 const topic=t.topic||({worklogs:"effort",milestones:"recovery",documents:"acceptance"})[t.category]
 const linked=t.type===extraKind&&x?.requests.find(r=>r.id===t.rid)
 const q=x?.requirements.find(a=>linked?linked.fields.includes(a.id):a.finding.topic===topic)
 const f=q?.finding||x?.recommendations.find(a=>a.topic===topic)
 const p=w[k].summary.projects[id]
 const groups=Object.values(p?.proposed_requests||{})
 const route=q?.route||w.contacts[id]?.[topic]||(!topic&&groups.length===1&&p.routing[groups[0][0]])
 const reqs=topic||t.type===extraKind?x?.requests.filter(r=>q?r.fields.includes(q.id):r.id===t.rid):w[k].requests.filter(r=>r.project===id)
 const r=reqs?.find(a=>a.id===t.rid)||reqs?.slice().sort((a,b)=>Number(a.id)-Number(b.id)).at(-1)
 const respond=answer=>remember({...t,question:text,answer,intent,kind:"text"})
 if(intent==="draft"){
  if(t.topic==="custom"&&!q)return respond("Open New requirement to confirm the question and owner first.")
  if(!x)return respond("Select one project with an open information gap before drafting.")
  if(r&&["draft","approved","sent"].includes(r.status))return respond("Request #"+r.id+" · "+requestStatus(r)+". Review the existing request in the information register.")
  if((t.category&&!topic)||(topic&&!f)||(!topic&&t.type===extraKind&&!q))return respond("Use New requirement to specify the information and confirm an eligible owner.")
  if(!route?.acting_contact)return respond("No single actionable owner. Review the open items and choose a request or clarify responsibility.")
  if(q&&!["missing","rejected","clarification_requested"].includes(q.status)||!q&&f&&f.status!=="recommended")return respond("Review the current requirement and evidence before requesting more information.")
  if(ui.period!==t.period)await setPeriod(t.period)
  if(ui.scope!==id)await navigate("requests",id,topic?extraKind:k)
  remember({...t,kind:"text",question:text,answer:f&&!q?"Adding an optional clarification for review.":"Preparing a draft for review."})
  if(!topic&&!q)return financialStep(k,id,{action:"draft",field:groups[0][0]},"Draft saved")
  if(!q)await extra(id,{action:"create",topic,classification:"optional"},"Optional requirement added")
  const item=q||data.extra[id].requirements.find(a=>a.finding.topic===topic)
  return extra(id,{action:"draft",ids:[item.id]},"Request drafted")
 }
 if(intent==="owner")return respond(r?.recipient?"Request #"+r.id+" · "+r.recipient:route?.acting_contact?[route.acting_contact,route.role,route.reason].join(" · "):"Choose one outstanding item to check its authorised owner.")
 if(intent==="latest"){
  const reply=topic||t.type===extraKind?x?.responses.filter(a=>a.original.request_id===r?.id).at(-1):w[k].inbox.filter(a=>a.project===id).at(-1)
  return respond(reply?[reply.original?.ref||reply.ref,reply.outcome,reply.text||Object.values(reply.original.answers).map(a=>a.value).join(", ")].join(" · "):"No matching reply. Select a project with a delivered request.")
 }
 if(intent==="sources"&&f){
  c.sources.push(...f.refs,...(q?.evidence?[q.source+" · "+q.status+" · "+q.evidence.value]:[]))
  c.sources=[...new Set(c.sources)]
 }
 if(intent==="recap"){
  const topics=conversation.filter(a=>a.question&&a.period===t.period&&a.scope===id).map(a=>a.category||a.topic||a.intent||a.kind)
  return respond("This selection · "+[...new Set(topics)].map(label).join(", ")+".\n"+c.answer+(r?"\nRequest #"+r.id+" · "+r.status:""))
 }
 if(intent==="compare"||intent==="previous"){
  const other={...t}
  if(intent==="previous"){
   const part=t.period.split("-")[1],n=part.startsWith("Q")?Number(part[1]):Math.ceil(Number(part)/3)
   if(!(n>1))return respond("No previous quarter available for this period.")
   other.period="2026-Q"+(n-1)
  }else other.scope=matches[0]||portfolio
  if(other.scope===id&&other.period===t.period)return respond(c.breakdown||c.answer)
  const result=await readSubject(other)
  return respond(contextLabel(t)+"\n"+c.answer+"\n"+contextLabel(other)+"\n"+result.c.answer)
 }
 if(["next","check","cause","outstanding"].includes(intent)){
  if(topic&&x){
   c.kind="finding";c.topic=topic;c.type=extraKind
   c.answer="No confirmed explanation in the inspected records. Review the source or add a requirement."
   describe(c,w)
   if(q)c.answer+="\n"+q.title+" · "+q.status
   if(r&&intent!=="next")c.answer+="\nRequest #"+r.id+" · "+requestStatus(r)
  }else if(t.category)return respond(c.answer+"\nReview the source records. Additional explanations need confirmation.")
  else{
   c.kind=t.type===extraKind?"requirements":"gaps"
   if(c.kind==="requirements")c.answer=ids(id).flatMap(pid=>w.extra[pid].requirements.filter(a=>a.status!=="accepted").map(a=>a.title+" · "+a.status)).join("\n")||"No outstanding supplementary requirements."
   else describe(c,w)
  }
 }
 if(intent==="next"&&!r&&route?.acting_contact&&(!q||q.status==="missing"))c.answer+="\nReview the evidence, then draft a clarification for "+route.acting_contact+"."
 if(intent==="next"&&r)c.answer+="\nRequest #"+r.id+" · "+requestStatus(r)+". Review it in the information register."
 if(intent==="meaning")c.answer=c.meaning||"This category lists reported records for the selected period."
 if(intent==="calculation"&&!c.formula)c.answer="No calculation applies to these source records."
 if(intent==="sources")c.answer="Source records for "+contextLabel(c)+"."
 if(!["finding","requirements","gaps"].includes(c.kind))c.kind="detail"
 remember(c)
}
