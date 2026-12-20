"use strict";
const extraKind="comprehensive"
const requestsFor=(kind,id)=>kind===extraKind?data.extra[id].requests:data[kind].requests.filter(r=>r.project===id)
const shortKind=k=>k==="evm"?"EVM":types[k]
const requestStatus=r=>({draft:"Review draft",approved:"Review delivery",sent:"Awaiting response"})[r.status]||label(r.status)
function requestLabel(kind,id,r){
 let category=shortKind(kind)
 if(kind===extraKind){
  const items=data.extra[id].requirements.filter(q=>r.fields.includes(q.id))
  const sources=new Set(items.map(q=>q.finding.categories[0]))
  category=sources.size===1&&items[0]?.finding.categories[0]?label(items[0].finding.categories[0]):"Supplementary"
 }
 return [category,shortPeriod(r.period),r.channel].join(" · ")
}
const recipientLine=r=>hint("Recipient · "+person(r.recipient)+" ("+r.recipient+")")
const requestSummary=(kind,id,r)=>'<div class="request-label">'+esc(requestLabel(kind,id,r))+'</div>'+
 hint(title(id)+" · #"+r.id+" · v"+r.version)+recipientLine(r)
const routeInfo=r=>r?'<div class="route">'+hint("Accountable · "+(r.accountable_owner||"Unassigned")+"  /  Acting · "+(r.acting_contact||"Needs clarification"))+
 hint((r.role||"Routing")+" · "+r.reason)+'</div>':""
const box=(heading,body,badge="")=>'<div class="message-card">'+actions('<b>'+esc(heading)+'</b>'+badge)+body+'</div>'
function gapCards(kind,id){
 const state=data[kind],p=state.summary.projects[id],sent=requestsFor(kind,id)
 const groups=Object.entries(p.proposed_requests)
 let cards=groups.map(([contact,keys])=>{
  const open=keys.filter(f=>!sent.some(r=>r.status==="answered"&&r.fields.includes(f)))
  if(!open.length)return ""
  const issues=[...new Set(open.map(f=>issueLabel(p.gaps[f])))]
  return box(title(id)+" · "+open.map(f=>fields[f]).join(" + "),routeInfo(p.routing[open[0]])+
   open.map(f=>details(fields[f]+" · "+issueLabel(p.gaps[f]),gapDetail(p,f))).join("")+
   actions(btn("draft","Draft request",{kind,id,field:open[0]},"primary","request")),issues.map(i=>helpFor(i)).join(""))
 }).join("")
 for(const a of Object.values(p.advice||{})){
  const canDecide=p.state==="awaiting_conflict_resolution"
  const opts=Object.entries(p.references[a.field]).map(([amount,refs])=>{
   const recommended=refs.includes(a.recommended_ref)
   const ref=recommended?a.recommended_ref:refs[0]
   const sources=refs.map(key=>{
    const e=state.evidence.find(e=>e.project===id&&e.ref===key)
    return hint((e?.source==="jira"?"Jira":label(e?.source))+" · "+label(e?.kind)+" · "+key)
   }).join("")
   const select=canDecide?btn("resolve",recommended?"Accept recommendation":"Select this value",
    {kind,id,field:a.field,ref,amount,review_id:a.review_id},recommended?"primary":""):""
   return '<div class="candidate '+(canDecide?"option ":"")+(recommended?"supported":"")+'">'+
    (recommended?'<b>Recommended by assistant</b>':"")+'<strong>'+esc(a.currency)+" "+money(amount)+'</strong>'+
    hint(shortPeriod(a.period))+sources+select+'</div>'
  }).join("")
  const extra=a.supporting_refs.map(ref=>state.evidence.find(e=>e.ref===ref&&e.project===id)?.note).filter(Boolean)
  const proof=hint(a.uncertainty)+hint(a.supporting_refs.join(" · "))+extra.map(hint).join("")+
   (a.received?hint("Received · "+a.received):"")+routeInfo(p.routing[a.field])
  cards+=box(title(id)+" · "+fields[a.field],
   hint(a.method)+(a.recommended_ref?"":"<b>Further clarification required</b>")+note(a.explanation)+
   '<div class="options">'+opts+'</div>'+details("Supporting evidence and authority",proof)+
   (canDecide&&sent.some(r=>r.status==="answered"&&r.fields.includes(a.field))?
    btn("custom","Additional clarification",{id,subject:"Reconcile "+fields[a.field]+" for "+shortPeriod(a.period)},"link"):"")+
   (canDecide&&kind==="margin"&&a.recommended_ref?btn("followupDraft","Reject recommendation",{kind,id,field:a.field},"link"):"")+
   hint(canDecide?"Leave open or record a PMO decision. Both values stay on file.":"Complete the current request before deciding."),
   tag("Conflict")+helpFor("Evidence recommendation"))
 }
 return cards
}
function requestCard(kind,id,r,chat=false){
 const extra=kind===extraKind,x=data.extra[id],params={kind,id,rid:r.id,version:r.version}
 const item=f=>x.requirements.find(q=>q.id===f)
 const refs=r.fields.flatMap(f=>extra?item(f).finding.refs:data[kind].evidence.filter(e=>e.project===id&&e.field===f).map(e=>e.ref))
 const control=(op,label,cls="")=>btn("request",label,{...params,op},cls)
 let controls=""
 if(["draft","approved"].includes(r.status)){
  controls=control("edit","Edit")+control("reject",chat?"Reject":"Decline")+(r.status==="draft"?control("approve","Approve","primary"):control("send","Simulate delivery","primary"))
 }
 if(r.status==="sent"){
  if(extra){
   const q=item(r.field)
   controls=Object.entries(data.fixtures).filter(([key,m])=>r.fields.length===1&&m.topic===q.finding.topic&&
    (m.project===id||key==="wrong-project")&&(m.period===r.period||key==="wrong-period")&&
    !q.responses.includes(m.ref+"-"+r.id)).map(([key])=>btn("reply",label(key),{...params,key})).join("")+
    btn("manualReply","Enter synthetic reply",params)
  }else controls=data[kind].available.filter(m=>m.project===id).map(m=>btn("reply",m.description+" · "+title(id)+(m.attachment?" + CSV":""),{...params,key:m.key})).join("")
 }
 if(!chat&&r.status==="draft")controls+=btn("approveSend","Approve & send",params)
 const titles=r.fields.map(f=>extra?item(f).title:fields[f])
 return box(requestLabel(kind,id,r),hint(title(id)+" · #"+r.id+" · v"+r.version)+recipientLine(r)+
  '<ol>'+titles.map(t=>'<li>'+esc(t)+'</li>').join("")+'</ol>'+
  (chat?details("Routing and delegation",routeInfo(r.routing[r.field])):routeInfo(r.routing[r.field]))+refList([...new Set(refs)])+(chat&&r.body.includes(" Inspected: ")?note(r.body.split(" Inspected: ")[0])+details("Full message",note(r.body)):note(r.body))+
  (r.approved_by?hint("Approved by "+r.approved_by+" · "+r.approved_at+" UTC"):"")+
  (r.status==="sent"?(chat?"<h4>Simulated inbox</h4>":"<h4>Simulated inbox · Simulated responses</h4>"):"")+actions(controls),tag(r.status==="sent"?"Awaiting response":r.status))
}
function repliesFor(kind,id){
 if(kind===extraKind)return data.extra[id].responses.slice().reverse().map(r=>box(r.original.ref,
  hint(r.original.sender+" · "+shortPeriod(r.original.period)+" · request #"+r.original.request_id+" v"+r.original.version)+
  Object.values(r.original.answers).map(a=>note(a.value+" "+a.unit)).join("")+hint(r.received+" UTC"),tag(r.outcome))).join("")
 const state=data[kind],p=state.summary.projects[id]
 return state.inbox.filter(m=>m.project===id).map(m=>{
  const items=state.evidence.filter(e=>e.ref===m.ref||e.ref.startsWith(m.ref+"#")||(m.attachment&&e.ref.startsWith(m.attachment)))
  const attached=m.attachment?items.filter(e=>e.ref.startsWith(m.attachment)):[]
  const attachment=attached.length?'<section class="attachment-preview"><div class="attachment-heading">'+icon("evidence")+'<div><b>'+esc(m.attachment)+'</b><small>Parsed attachment evidence · '+attached.length+' row'+(attached.length===1?"":"s")+'</small></div></div>'+table(["Source row","Field","Period","Value","Type","Owner"],attached.map(e=>[
   esc(e.ref),esc(fields[e.field]||label(e.field)),esc(e.period),esc(e.currency||"")+" "+money(e.amount),esc(e.kind),esc(person(e.owner))
  ]),"attachment-table")+'</section>':(m.attachment?'<div class="attachment-preview missing">'+icon("evidence")+'<div><b>'+esc(m.attachment)+'</b><small>Attachment referenced; no parsed rows are available in this snapshot.</small></div></div>':"")
  return box(m.ref,hint(m.sender+" · "+shortPeriod(m.period)+" · "+m.channel)+note(m.text)+(m.attachment?hint(m.attachment):"")+
   items.map(e=>hint(e.ref+" · "+fields[e.field]+" · "+e.currency+" "+money(e.amount)+" · "+e.outcome)).join("")+
   attachment+hint("Current gaps · "+(Object.keys(p.gaps).map(f=>fields[f]).join(", ")||"None")),tag(m.outcome))
 }).join("")
}
function recommendation(id,f,chat=false){
 const params={id,topic:f.topic}
 return box(f.title,(chat?details("Routing and delegation",routeInfo(data.contacts[id][f.topic])):note(f.observed)+hint(f.reason)+hint(f.unknown)+refList(f.refs)+routeInfo(data.contacts[id][f.topic]))+
 actions(btn("recommend","Add as required",{...params,op:"create",classification:"required"})+
 btn("recommend","Add as optional",{...params,op:"create",classification:"optional"})+
 btn("recommend","Dismiss",{...params,op:"dismiss"})+openView("org","Inspect owner",id)),tag(f.status))
}
function requirementCard(id,r){
 const params={id,key:r.id}
 const control=(op,text,cls="")=>btn("requirement",text,{...params,op},cls)
 let controls=""
 if(["missing","clarification_requested","rejected"].includes(r.status)&&r.route.acting_contact)controls+=control("draft","Draft request","primary")
 if(r.status==="needs_clarification")controls+=r.candidates.map(c=>btn("assign","Confirm delivery owner · "+c,{...params,contact:c})).join("")||hint("No eligible contact. Clarify with the PMO.")
 if(r.status==="awaiting_pmo_acceptance")controls+=control("accept","Accept information","primary")+control("decline","Reject information")+control("clarify","Request clarification")
 controls+=control("classify",r.classification==="required"?"Make optional":"Make required")
 const candidate=r.evidence?'<h4>'+esc(r.status==="accepted"?"Accepted evidence":"Evidence for review")+'</h4>'+note(r.evidence.value+" "+r.evidence.unit)+hint(r.sender+" · "+r.source):""
 return box(r.title,hint(title(id)+" · "+data.margin.month+" · "+r.classification+" · "+r.kind+" "+r.unit)+
 routeInfo(r.route)+note(r.finding.observed)+candidate+(r.decision?hint(r.decision.action+" · "+r.decision.actor+" · "+r.decision.note):"")+
 details("Requirement details",hint(r.id)+note(r.description)+hint(r.purpose+" · "+r.reason)+hint(r.finding.unknown)+refList(r.finding.refs))+
 actions(controls),tag(r.status))
}
function supplementPanel(id){
 const x=data.extra[id],c=x.readiness
 const recs=x.recommendations.filter(r=>!["added","dismissed"].includes(r.status))
 const draftable=x.requirements.filter(q=>["missing","rejected","clarification_requested"].includes(q.status))
 const bundles=draftable.map((q,i)=>draftable.filter(a=>a.route.acting_contact===q.route.acting_contact&&a.purpose===q.purpose)).filter((g,i)=>g.length>1&&g[0]===draftable[i])
 return card(title(id)+" · Supplementary requirements",content(
  x.requirements.map(q=>requirementCard(id,q)).join("")+bundles.map(g=>btn("bundle","Draft combined request · "+g.length+" items",{id,keys:g.map(a=>a.id)})).join("")+
  recs.map(f=>recommendation(id,f)).join("")+(!x.requirements.length&&!recs.length?hint("No additional items."):"")),
  btn("custom","New requirement",{id},"","plus"),c.accepted+"/"+c.required+" required accepted · "+c.recommendations+" suggested")
}
function collectionView(){
 const kind=ui.kind
 return (ui.scope===portfolio?"":projectSubtabs("information"))+actions(segment({...types,comprehensive:"Supplementary"},kind,"kind")+btn("custom","New requirement",{},"primary","plus"))+
 ids().map(id=>{
  const reqs=requestsFor(kind,id).slice().sort((a,b)=>b.id-a.id)
  const history=reqs.map(r=>requestCard(kind,id,r)).join("")+repliesFor(kind,id)
  const body=kind===extraKind?"":gapCards(kind,id)
  return (kind===extraKind?supplementPanel(id):"")+(body||history?card(title(id)+" · Collection",content(body+history),openView("audit","Audit history",id),kind===extraKind?"Supplementary":fieldCount(kind,id)):"")
 }).join("")+(!ids().some(id=>requestsFor(kind,id).length||kind===extraKind||gapCards(kind,id))?empty("No requests needed","The selected inputs are resolved."):"")+(kind===extraKind?"":evidenceReview())
}
function notifications(){
 const rows=[]
 for(const id of ids()){
  for(const kind of Object.keys(types)){
   for(const r of requestsFor(kind,id))if(["draft","approved","sent"].includes(r.status))rows.push(openView("requests",requestLabel(kind,id,r)+" · "+title(id)+" · "+requestStatus(r),id,kind)+recipientLine(r))
   if(kind!==extraKind)for(const m of data[kind].available.filter(r=>r.project===id))rows.push(openView("requests","Simulated response · "+m.description+" · "+title(id),id,kind))
   for(const r of reportList(kind,id))if(r.current&&["draft","reviewed"].includes(r.status))rows.push(openView("reports",title(id)+" · "+types[kind]+" v"+r.version+" "+r.status,id,kind))
  }
  for(const q of data.extra[id].requirements)if(q.status==="awaiting_pmo_acceptance")rows.push(openView("requests",title(id)+" · Review "+q.title,id,extraKind))
  for(const kind of ["margin","evm"])if(data[kind].summary.projects[id].state==="awaiting_conflict_resolution")rows.push(openView("requests",title(id)+" · "+types[kind]+" conflict",id,kind))
 }
 if(ui.scope===portfolio)for(const kind of Object.keys(types))for(const r of reportList(kind,portfolio))if(r.current&&["draft","reviewed"].includes(r.status))rows.push(openView("reports",types[kind]+" portfolio v"+r.version+" "+r.status,portfolio,kind))
 return rows
}
