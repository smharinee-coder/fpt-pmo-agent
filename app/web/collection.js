"use strict";
const extraKind="comprehensive"
const collectionScopeLabel=id=>ui.scope===portfolio?title(id)+" · ":""
const requestsFor=(kind,id)=>kind===extraKind?data.extra[id].requests:data[kind].requests.filter(r=>r.project===id)
const routeInfo=r=>r?'<div class="route">'+hint("Accountable · "+(r.accountable_owner||"Unassigned")+"  /  Acting · "+(r.acting_contact||"Needs clarification"))+
 hint((r.role||"Routing")+" · "+r.reason)+'</div>':""
const box=(heading,body,badge="")=>'<div class="message-card">'+actions('<b>'+esc(heading)+'</b>'+badge)+body+'</div>'
function gapCards(kind,id){
 const state=data[kind],p=state.summary.projects[id],sent=requestsFor(kind,id)
 const groups=Object.entries(p.proposed_requests)
 let cards=groups.map(([contact,keys])=>{
  const open=keys.filter(f=>!sent.some(r=>r.status==="answered"&&r.fields.includes(f)))
  if(!open.length)return ""
  return box(collectionScopeLabel(id)+open.map(f=>fields[f]).join(" + "),routeInfo(p.routing[open[0]])+
   open.map(f=>hint(fields[f]+" · "+label(p.gaps[f])+" "+(p.stale[f]||[]).map(r=>r.period+" ("+r.ref+")").join(", "))).join("")+
   actions(btn("draft","Draft request",{kind,id,field:open[0]},"primary","request")+openView("financial","View evidence",id,kind)),tag(open.length>1?open.length+" items":p.gaps[open[0]]))
 }).join("")
 if(p.state==="awaiting_conflict_resolution"){
  for(const [field,issue] of Object.entries(p.gaps)){
   if(issue!=="conflict")continue
    const candidates=Object.entries(p.references[field])
    const suggested=candidates.find(([,refs])=>refs.some(ref=>state.inbox.some(message=>ref===message.ref||ref.startsWith(message.ref+"#"))))
    const alternative=candidates.find(([amount])=>amount!==suggested?.[0])
    const options=candidates.map(([amount,refs])=>{
     const ref=refs.find(k=>state.inbox.some(m=>k===m.ref||k.startsWith(m.ref+"#")))||refs[0]
     if(suggested?.[0]===amount&&alternative){
      const otherRef=alternative[1][0]
      return '<div class="option recommended"><div class="recommendation-label">'+icon("check")+'Recommended · confirmed in reply</div><strong>'+esc(p.currency)+" "+money(amount)+'</strong>'+hint(refs.join(", "))+
      actions(btn("conflictDecision","Approve recommendation",{kind,id,field,ref,amount,decision:"approve"},"primary")+
       btn("conflictDecision","Reject recommendation",{kind,id,field,ref:otherRef,amount:alternative[0],decision:"reject"}))+'</div>'
     }
     return '<div class="option"><strong>'+esc(p.currency)+" "+money(amount)+'</strong>'+hint(refs.join(", "))+btn("resolve","Select this value",{kind,id,ref,amount,field})+'</div>'
    }).join("")
    cards+=box(collectionScopeLabel(id)+fields[field],note(suggested?"The highlighted figure is supported by a confirmed simulated response. Review and approve or reject the recommendation.":"Compare the available sources and record the PMO decision." )+'<div class="options">'+options+'</div>',tag("Conflict"))
  }
 }
 return cards
}
function requestCard(kind,id,r){
 const extra=kind===extraKind,x=data.extra[id],params={kind,id,rid:r.id,version:r.version}
 const item=f=>x.requirements.find(q=>q.id===f)
 const refs=r.fields.flatMap(f=>extra?item(f).finding.refs:data[kind].evidence.filter(e=>e.project===id&&e.field===f).map(e=>e.ref))
 const control=(op,label,cls="")=>btn(op==="approveSend"?"approveSend":"request",label,{...params,op},cls)
 let controls=""
 if(["draft","approved"].includes(r.status)){
  controls=control("edit","Edit")+control("reject","Decline")+(r.status==="draft"?control("approveSend","Approve & send","primary"):control("send","Send request","primary"))
 }
 if(r.status==="sent"){
  if(extra){
   const q=item(r.field)
   controls=Object.entries(data.fixtures).filter(([key,m])=>r.fields.length===1&&m.topic===q.finding.topic&&
    (m.project===id||key==="wrong-project")&&(m.period===r.period||key==="wrong-period")&&
    !q.responses.includes(m.ref+"-"+r.id)).map(([key])=>btn("reply",label(key),{...params,key})).join("")+
    btn("manualReply","Enter synthetic reply",params)
  }else controls=data[kind].available.filter(m=>m.project===id).map(m=>btn("reply",m.description+(ui.scope===portfolio?" · "+title(id):"")+(m.attachment?" + CSV":""),{...params,key:m.key})).join("")
 }
 const titles=r.fields.map(f=>extra?item(f).title:fields[f])
 return box(collectionScopeLabel(id)+"#"+r.id+" · v"+r.version,
  hint(types[kind]+" · "+data.margin.month+" · "+r.channel+" to "+person(r.recipient)+" ("+r.recipient+")")+
  '<ol>'+titles.map(t=>'<li>'+esc(t)+'</li>').join("")+'</ol>'+
  routeInfo(r.routing[r.field])+refList([...new Set(refs)])+note(r.body)+
  (r.approved_by?hint("Approved by "+r.approved_by+" · "+r.approved_at+" UTC"):"")+
  (r.status==="sent"?"<h4>Simulated responses</h4>":"")+actions(controls),tag(r.status))
}
function repliesFor(kind,id){
 if(kind===extraKind)return data.extra[id].responses.slice().reverse().map(r=>box(r.original.ref,
  hint(r.original.sender+" · "+r.original.period+" · request #"+r.original.request_id+" v"+r.original.version)+
  Object.values(r.original.answers).map(a=>note(a.value+" "+a.unit)).join("")+hint(r.received+" UTC"),tag(r.outcome))).join("")
 const state=data[kind],p=state.summary.projects[id]
 return state.inbox.filter(m=>m.project===id).map(m=>{
  const items=state.evidence.filter(e=>e.ref===m.ref||e.ref.startsWith(m.ref+"#")||(m.attachment&&e.ref.startsWith(m.attachment)))
  const attached=m.attachment?items.filter(e=>e.ref.startsWith(m.attachment)):[]
  const attachment=attached.length?'<section class="attachment-preview"><div class="attachment-heading">'+icon("evidence")+'<div><b>'+esc(m.attachment)+'</b><small>Parsed attachment evidence · '+attached.length+' row'+(attached.length===1?"":"s")+'</small></div></div>'+table(["Source row","Field","Period","Value","Type","Owner"],attached.map(e=>[
   esc(e.ref),esc(fields[e.field]||label(e.field)),esc(e.period),esc(e.currency||"")+" "+money(e.amount),esc(e.kind),esc(person(e.owner))
  ]),"attachment-table")+'</section>':(m.attachment?'<div class="attachment-preview missing">'+icon("evidence")+'<div><b>'+esc(m.attachment)+'</b><small>Attachment referenced; no parsed rows are available in this snapshot.</small></div></div>':"")
  return box(m.ref,hint(m.sender+" · "+m.period+" · "+m.channel)+note(m.text)+(m.attachment?hint(m.attachment):"")+
   items.map(e=>hint(e.ref+" · "+fields[e.field]+" · "+e.currency+" "+money(e.amount)+" · "+e.outcome)).join("")+
   attachment+hint("Current gaps · "+(Object.keys(p.gaps).map(f=>fields[f]).join(", ")||"None")),tag(m.outcome))
 }).join("")
}
function recommendation(id,f){
 const params={id,topic:f.topic}
 return box(f.title,note(f.observed)+hint(f.reason)+hint(f.unknown)+refList(f.refs)+routeInfo(data.contacts[id][f.topic])+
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
 return box(r.title,hint((ui.scope===portfolio?title(id)+" · ":"")+data.margin.month+" · "+r.classification+" · "+r.kind+" "+r.unit)+
 routeInfo(r.route)+note(r.finding.observed)+candidate+(r.decision?hint(r.decision.action+" · "+r.decision.actor+" · "+r.decision.note):"")+
 details("Requirement details",hint(r.id)+note(r.description)+hint(r.purpose+" · "+r.reason)+hint(r.finding.unknown)+refList(r.finding.refs))+
 actions(controls),tag(r.status))
}
function supplementPanel(id){
 const x=data.extra[id],c=x.readiness
 const recs=x.recommendations.filter(r=>!["added","dismissed"].includes(r.status))
 const draftable=x.requirements.filter(q=>["missing","rejected","clarification_requested"].includes(q.status))
 const bundles=draftable.map((q,i)=>draftable.filter(a=>a.route.acting_contact===q.route.acting_contact&&a.purpose===q.purpose)).filter((g,i)=>g.length>1&&g[0]===draftable[i])
 return card("Additional context",content(
  x.requirements.map(q=>requirementCard(id,q)).join("")+bundles.map(g=>btn("bundle","Draft combined request · "+g.length+" items",{id,keys:g.map(a=>a.id)})).join("")+
  recs.map(f=>recommendation(id,f)).join("")+(!x.requirements.length&&!recs.length?hint("No additional items."):"")),
  btn("custom","New requirement",{id},"","plus"),c.accepted+"/"+c.required+" required accepted · "+c.recommendations+" suggested")
}
function collectionView(){
 const kind=ui.kind
 return actions(segment({...types,comprehensive:"Supplementary"},kind,"kind")+btn("custom","New requirement",{},"primary","plus"))+
 ids().map(id=>{
  const reqs=requestsFor(kind,id).slice().sort((a,b)=>b.id-a.id)
  const history=reqs.map(r=>requestCard(kind,id,r)).join("")+repliesFor(kind,id)
  const body=kind===extraKind?"":gapCards(kind,id)
  return (kind===extraKind?supplementPanel(id):"")+(body||history?card("Information register",content(body+history),openView("audit","Activity history",id),kind===extraKind?"Supplementary":fieldCount(kind,id)):"")
 }).join("")+(!ids().some(id=>requestsFor(kind,id).length||kind===extraKind||gapCards(kind,id))?empty("No requests needed","The selected inputs are resolved."):"")
}
function notifications(){
 const rows=[]
 for(const id of ids()){
  for(const kind of Object.keys(types)){
   for(const r of requestsFor(kind,id))if(["draft","approved","sent"].includes(r.status))rows.push(openView("requests",title(id)+" · "+types[kind]+" · #"+r.id+" "+label(r.status),id,kind))
    if(kind!==extraKind)for(const response of data[kind].available.filter(reply=>reply.project===id))rows.push(openView("requests","Simulated response · "+response.description+" · "+title(id),id,kind))
    else for(const response of data.extra[id].responses)rows.push(openView("requests","Simulated response · "+response.original.ref+" · "+title(id),id,kind))
  }
  for(const q of data.extra[id].requirements)if(q.status==="awaiting_pmo_acceptance")rows.push(openView("requests",title(id)+" · Need PM review · "+q.title,id,extraKind))
  for(const kind of ["margin","evm"])if(data[kind].summary.projects[id].state==="awaiting_conflict_resolution")rows.push(openView("financial",title(id)+" · "+types[kind]+" conflict",id,kind))
 }
 return rows
}
