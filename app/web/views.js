"use strict";
function filter(key,values){
 return pick(key,[["","All "+key.toLowerCase()],...[...new Set(values)].map(v=>[v,label(v)])],filters[key]||"")
}
const match=(key,value)=>!filters[key]||filters[key]===value
const progress=(n,d)=>'<progress aria-label="Progress" value="'+Number(n)+'" max="'+Number(d)+'"></progress>'
const reviewNeeded="Needs PMO review",reviewClear="No PMO review required"
function reviewFor(id){
 const work=[],states=new Set()
 const add=(kind,subject,action,body="",waiting=false,tab="requests")=>{
  work.push({kind,subject,action,body,waiting,tab})
  if(waiting)states.add("awaiting response")
 }
 for(const kind of ["margin","evm"]){
  const s=data[kind],p=s.summary.projects[id],reqs=requestsFor(kind,id)
  const active=reqs.filter(r=>["draft","approved","sent"].includes(r.status))
  const groups=new Map()
  for(const [field,issue] of Object.entries(p.gaps)){
   states.add(["missing","stale"].includes(issue)?"gap":issue)
   const req=active.find(r=>r.fields.includes(field))
   const key=req||p.routing[field]?.acting_contact||field
   if(!groups.has(key))groups.set(key,[])
   groups.get(key).push(field)
  }
  for(const r of active)if(!groups.has(r))groups.set(r,r.fields)
  for(const [key,keys] of groups){
   const r=typeof key==="object"?key:null
   const action=r?requestStatus(r):p.state==="awaiting_conflict_resolution"?"Review conflict":"Review gaps"
   const body=keys.map(f=>'<b>'+esc(fields[f])+'</b>'+gapDetail(p,f)).join("")
   add(kind,keys.map(f=>fields[f]).join(" + "),action,body,r?.status==="sent")
  }
  const verified=s.required_fields.every(f=>p.values[f]!=null&&p.field_status?.[f]==="resolved")
  if(!groups.size&&(!verified||!["metrics_ready","complete"].includes(p.state)||!p.metrics))
   add(kind,"Information unverified","Inspect evidence","",false,"financial")
 }
 const x=data.extra[id]
 for(const q of x.requirements){
  if(q.status==="accepted")continue
  if(q.status==="awaiting_pmo_acceptance")states.add("awaiting acceptance")
  if(q.status==="missing")states.add("gap")
  const waiting=q.status==="awaiting_response"
  add(extraKind,q.title,waiting?"Awaiting response":q.status==="awaiting_pmo_acceptance"?"Review evidence":"Review requirement",
   hint(issueLabel(q.status)+" · "+label(q.classification)),waiting)
 }
 if(x.readiness.required>x.readiness.accepted&&!work.some(row=>row.kind===extraKind))
  add(extraKind,"Unresolved requirement","Review evidence")
 for(const k of Object.keys(types)){
  for(const r of reportList(k,id))if(r.current&&["draft","reviewed"].includes(r.status))
   add(k,"Report v"+r.version,r.status==="draft"?"Review report":r.complete?"Final decision":"Inspect gaps","",false,"reports")
 }
 const overview=data.overview[id],reported=overview.records[0]?.reported_status
 const calculated=data.evm.summary.projects[id].calculated_status
 const known=health=>["Green","Amber","Red"].includes(health)
 if(overview.availability!=="available"||!known(reported))
  add("evm","Project information unverified","Inspect sources","",false,"daily")
 if(!known(calculated)&&!work.some(row=>row.kind==="evm"))
  add("evm","Calculation unverified","Inspect evidence","",false,"financial")
 states.add(work.length?"review":"clear")
 return {work,states}
}
function overview(){
 const rows=[],pending=[]
 const toolbar=actions(filter("Health",allIds().map(id=>data.overview[id].records[0]?.reported_status).filter(Boolean))+
  pick("Information",[["","All review states"],["review",reviewNeeded],["clear",reviewClear],["gap","Missing / outdated"],
   ["conflict","Conflict"],["awaiting response","Awaiting response"],["awaiting acceptance","Awaiting acceptance"]],filters.Information))
 for(const id of ids()){
  const p=data.overview[id].records[0]||{name:title(id)},e=data.evm.summary.projects[id]
  if(![p.name,p.manager,p.unit,id].join(" ").toLowerCase().includes(search)||!match("Health",p.reported_status))continue
  const {work,states}=reviewFor(id)
  if(filters.Information&&!states.has(filters.Information))continue
  const categories=[]
  if(states.has("conflict"))categories.push("Conflict")
  if(states.has("gap"))categories.push("Missing / outdated")
  if(states.has("awaiting acceptance"))categories.push("Awaiting acceptance")
  const review=work.length?reviewNeeded:reviewClear
  const waiting=states.has("awaiting response")
  const operational=waiting?hint(work.every(x=>x.waiting)?"Awaiting response · no action now":"Awaiting response"):""
  const health=e.calculated_status||"Unverified"
  rows.push([projectButton(id)+hint(id+" · "+(p.manager||"Unassigned")),
   '<span class="review '+(work.length?"needs":"clear")+'">'+review+'</span>'+operational,
   categories.map(c=>'<div class="'+(c==="Conflict"?"conflict":"")+'">'+c+'</div>').join("")||
    (work.length?"Review pending":"None"),
   tag(p.reported_status||"Unverified"),tag(health),esc(e.metrics?.spi??"—"),esc(e.metrics?.cpi??"—")])
  for(const task of work){
   const meta=title(id)+" · "+shortKind(task.kind)
   const name=esc(task.subject)
   const detail=task.body?'<details><summary>'+name+'</summary>'+task.body+'</details>':'<b>'+name+'</b>'
   pending.push({waiting:task.waiting,html:'<div class="item follow">'+icon(task.waiting?"time":task.action==="Review conflict"?"warn":"request")+
    '<div>'+detail+hint(meta)+'</div>'+openView(task.tab,task.action,id,task.kind)+'</div>'})
  }
 }
 if(ui.scope===portfolio&&!search&&!filters.Health&&!filters.Information){
  for(const k of Object.keys(types))for(const r of reportList(k,portfolio))
   if(r.current&&["draft","reviewed"].includes(r.status))pending.push({waiting:false,html:'<div class="item">'+icon("report")+
    '<div>Portfolio · '+esc(shortKind(k))+' report v'+r.version+'</div>'+openView("reports","Review report",portfolio,k)+'</div>'})
 }
 const tableView=table(["Project","PMO Review Status","Outstanding information","Reported health","Calculated health","SPI","CPI"],rows,"overview")
 const tools=actions(openView("requests","Margin",ui.scope,"margin")+openView("requests","EVM",ui.scope,"evm")+openView("requests","Supplementary",ui.scope,extraKind))
 const follow=waiting=>pending.filter(t=>t.waiting===waiting).map(t=>t.html).join("")
 return card(ui.scope===portfolio?"Projects · "+rows.length:"Project details",tableView,toolbar)+
  (rows.length?card("PMO actions",follow(false)||empty("No immediate action","Check Information Requests for the collection history."),tools)+
   (follow(true)?card("Awaiting response",follow(true)):""):"")+
  (ui.scope===portfolio?"":actions(openView("documents","Supporting documents")+openView("org","Inspect owners")+openView("financial","Financial information")))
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
  if(k==="month")return esc(shortPeriod(v))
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
 const controls=d.provider==="Browser simulation"?"":actions(btn("offline","Use local demonstration")+btn("chooseLive","Choose Work IQ"))
 return card("Agent connection",controls+content(keyValues({provider:ui.live?"Microsoft 365 Copilot":d.label,local_provider:d.provider,connection:ui.live?d.copilot.status:d.connection,method:d.method,
  ...d.copilot,vision:d.vision,local_OCR:d.screenshot,permitted_proposals:d.proposal_tools.join(", "),available_views:d.capabilities.join(", "),tools:d.tools.join(", ")})),tag(ui.live?d.copilot.status:"Active"))+
 card("Session errors",content(errors.map(note).join("")||hint("No recorded errors in this browser session.")))+audit(12)
}
