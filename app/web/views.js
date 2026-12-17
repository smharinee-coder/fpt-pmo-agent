"use strict";
function filter(key,values){
 return pick(key,[["","All "+key.toLowerCase()],...[...new Set(values)].map(v=>[v,label(v)])],filters[key]||"")
}
const match=(key,value)=>!filters[key]||filters[key]===value
const progress=(n,d)=>'<progress aria-label="Progress" value="'+Number(n)+'" max="'+Number(d)+'"></progress>'
function observations(id){
 const x=data.extra[id], notes=[]
 for(const k of ["margin","evm"]){
  const p=data[k].summary.projects[id]
  for(const [field,issue] of Object.entries(p.gaps))notes.push([k,field,issue])
 }
 const waiting=[...data.margin.requests,...data.evm.requests,...x.requests].filter(r=>r.project===id&&r.status==="sent").length
 return {notes,waiting,review:x.requirements.filter(r=>r.status==="awaiting_pmo_acceptance").length,
  required:x.readiness.required-x.readiness.accepted, rec:x.readiness.recommendations}
}
function overview(){
 const rows=[],pending=[]
 for(const id of ids()){
  const p=data.overview[id].records[0],o=observations(id)
  if(![p.name,p.manager,p.unit,id].join(" ").toLowerCase().includes(search)||!match("Health",p.reported_status))continue
  const states=o.notes.map(n=>n[2])
  if(o.waiting)states.push("awaiting response")
  if(o.review)states.push("awaiting acceptance")
  if(o.required)states.push("required context")
  if(!states.length)states.push("ready")
  if(o.rec)states.push("recommended")
  if(filters.Information&&!states.includes(filters.Information))continue
  const state=join([...new Set(states)].map(x=>tag(x)))
  rows.push([projectButton(id)+hint(id+" · "+p.unit),esc(p.manager),tag(p.reported_status),
    '<b>'+p.progress_pct+'%</b>'+progress(p.progress_pct,100),
    '<b>'+fieldCount("margin",id)+'</b>'+hint("Margin")+hint("EVM · "+fieldCount("evm",id)),
    '<div class="badges">'+state+'</div>'+hint((o.notes.length+o.required)+" required gaps · "+o.rec+" suggested"),
    esc(p.updated.slice(0,10))+hint(p.updated.slice(11,16)+" UTC")])
  for(const [kind,f,issue] of o.notes)pending.push('<div class="item">'+icon(issue==="conflict"?"warn":issue==="stale"?"time":"request")+
   '<div><b>'+esc(fields[f])+'</b>'+hint(p.name+" · "+kind.toUpperCase())+'</div>'+tag(issue)+openView("requests","Review",id,kind)+'</div>')
  if(o.required||o.review)pending.push('<div class="item">'+icon("inbox")+'<div>Supplementary information'+hint(p.name)+'</div>'+openView("requests","Review",id,"comprehensive")+'</div>')
 }
 const toolbar=actions(filter("Health",allIds().map(id=>data.overview[id].records[0].reported_status))+filter("Information",["ready","missing","stale","conflict","required context","recommended","awaiting response","awaiting acceptance"]))
 const readiness=["margin","evm"].map(k=>{
  const count=fieldCount(k), [n,d]=count.split(" ")[0].split("/")
  return '<div class="meter">'+actions('<b>'+types[k]+'</b><strong>'+count+'</strong>')+progress(n,d)+'</div>'
 }).join("")
 const extra=ids().reduce((a,id)=>{const r=data.extra[id].readiness;return [a[0]+r.accepted,a[1]+r.required,a[2]+r.recommendations]},[0,0,0])
 return card(ui.scope===portfolio?"Projects · "+rows.length:"Project details",table(["Project / Unit","Project manager","PM status","Delivery","Readiness","Information status","Updated"],rows,"overview"),toolbar)+
 '<div class="split">'+card("Required follow-ups",pending.join("")||empty("Up to date","No outstanding required items."),openView("requests","All requests"))+
 card("Reporting readiness",content(readiness+actions("<b>Required context</b>"+tag(extra[1]?extra[0]+"/"+extra[1]+" accepted":"None required"))+hint(extra[2]+" optional recommendations")+openView("financial","Financial information")),"","Validated inputs · "+title(ui.scope))+'</div>'+
 (ui.scope!==portfolio?card("Supporting evidence",content(keyValues(data.overview[ui.scope].records[0])+openView("documents","Supporting documents")+openView("org","Inspect owners")))+supplementPanel(ui.scope):"")
}
function keyValues(obj){
 return '<dl>'+Object.entries(obj).map(([key,value])=>'<dt>'+esc(label(key))+'</dt><dd>'+esc(value==null?"—":typeof value==="object"?JSON.stringify(value):value)+'</dd>').join("")+'</dl>'
}
const columns={
 tickets:["ticket_id","issue_type","summary","status","priority","assignee","created","due","completed","dependencies"],
 milestones:["milestone_id","description","planned","actual","status","delay_days","dependencies"],
 daily:["date","reported_health","commentary","blockers","next_steps","author","ref"],
 worklogs:["month","team","planned","actual","variance","unit","ref"],
 quality:["defect_id","severity","status","opened","resolved","passed","failed","ref"],
 risks:["description","owner","reported_severity","mitigation","due","status","ref"],
 documents:["month","document","status","document_ref","ref"]
}
function categoryView(){
 const category=ui.tab==="daily"?ui.cadence:ui.tab
 const records=ids().flatMap(id=>views[id][category].records)
 let tools=ui.tab==="daily"?segment({daily:"Daily",weekly:"Weekly"},ui.cadence,"cadence"):""
 if(category==="tickets")tools=filter("Status",["Open","Completed","Overdue","Blocked"])+filter("Priority",records.map(r=>r.priority))
 if(category==="quality")tools=filter("Status",records.map(r=>r.status))+filter("Severity",records.map(r=>r.severity))
 const result=records.filter(r=>{
  const state=filters.Status
  if(category==="tickets")return match("Priority",r.priority)&&(!state||(state==="Open"?!r.completed:state==="Overdue"?!r.completed&&r.due<data.margin.context.cutoff:state===r.status))
  return match("Status",r.status)&&match("Severity",r.severity)
 })
 const cols=columns[ui.tab]
 const rows=result.map(r=>[projectButton(r.project),...cols.map(k=>{
  const v=r[k]
  if(k==="status"||k==="reported_health"||k==="severity")return tag(v)
  if(k==="variance")return signed(v)
  if(Array.isArray(v))return esc(v.join(", ")||"—")
  if(k==="document")return esc(label(v))+(r.optional?hint("Optional"):"")
  return esc(v??"—")
 })])
 let summary=""
 if(["tickets","quality","worklogs"].includes(category)){
  const keys=Object.keys(views[ids()[0]][category].summary).filter(k=>k!=="unit")
  summary=card("Period summary",table(["Project",...keys.map(label),...(category==="worklogs"?["Variance %"]:[])],ids().map(id=>{
   const m=views[id][category].summary
   return [projectButton(id),...keys.map(k=>category==="worklogs"?(k==="variance"?signed(m[k]):num(m[k]))+" "+esc(m.unit):num(m[k])),
    ...(category==="worklogs"?[m.planned?(m.variance>=0?"+":"")+num(m.variance/m.planned*100,Math.abs(m.variance*100%m.planned)?2:0)+"%":"—"]:[])]
  })),category==="worklogs"?btn("ask","Explain variance",{text:ui.scope===portfolio?"Show worklogs":"Explain the effort variance"},"","chat"):"")
 }
 const related=ids().flatMap(id=>data.extra[id].requirements.filter(q=>q.finding.categories.includes(category)).map(q=>requirementCard(id,q)))
 return summary+card(label(category)+" · "+result.length,table(["Project",...cols.map(label)],rows),tools,views[ids()[0]][category].notes.join(" "))+
  (related.length?card("Related requirements",content(related.join("")),openView("requests","Supplementary collection",ui.scope,extraKind)):"")
}
function organization(){
 const records=data.org.filter(r=>ids().some(id=>r.projects.split("|").includes(id)))
 return card("Project assignments",table(["Name","Role","Unit","Projects","Reports to","Status","Delegate"],records.map(r=>[
  esc(r.name)+hint(r.id),esc(r.role),esc(r.unit),esc(r.projects.replaceAll("|",", ")),esc(person(r.reports_to)),tag(r.status),esc(r.delegate||"—")
 ])),"","Synthetic responsibilities · assessed "+data.rules.assessment_date)+card("Routing decisions",table(["Project","Information","Role precedence","Accountable","Acting contact","Routing reason"],
 ids().flatMap(id=>Object.entries({...data.margin.summary.projects[id].routing,...data.evm.summary.projects[id].routing,...data.contacts[id]}).map(([key,r])=>[
 esc(title(id)),esc(fields[key]||label(key)),esc(data.rules.roles[key].join(" → ")),esc(r.accountable_owner),esc(r.acting_contact)+hint(r.role),tag(r.status)+hint(r.reason)
 ]))),"","Escalation · "+data.rules.escalation_role)
}
function auditRows(){
 return [...["margin","evm","comprehensive"].flatMap(k=>data[k].audit.map(a=>({time:a.time||a.utc,scope:a.project||a.scope,kind:k,
  action:a.detail?.summary||a.note||a.action,detail:a.detail||a}))),...ids().flatMap(id=>data.extra[id].audit.map(a=>({...a,kind:"Context",scope:id})))]
 .filter(a=>ui.scope===portfolio||a.scope.split(":").pop()===ui.scope).sort((a,b)=>b.time.localeCompare(a.time))
}
function audit(limit){
 const rows=auditRows()
 return card(limit?"Recent local execution":"Workflow events",table(["UTC","Scope","Workflow","Action"],rows.slice(0,limit||rows.length).map(a=>[
 esc(a.time),esc(a.scope),esc(label(a.kind)),details(a.action,"<pre>"+esc(JSON.stringify(a.detail,null,2))+"</pre>")
 ])))
}
function diagnostics(){
 const d=data.diagnostics
 return card("Agent connection",content(keyValues({provider:ui.live?"Microsoft 365 Copilot":d.label,local_provider:d.provider,connection:ui.live?d.copilot.status:d.connection,method:d.method,
  ...d.copilot,vision:d.vision,local_OCR:d.screenshot,permitted_proposals:d.proposal_tools.join(", "),available_views:d.capabilities.join(", "),tools:d.tools.join(", ")})),tag(ui.live?d.copilot.status:"Active"))+
 card("Session errors",content(errors.map(note).join("")||hint("No recorded errors in this browser session.")))+audit(12)
}
