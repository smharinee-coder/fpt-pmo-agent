"use strict";
function modal(title,html,submit,callback){
 const dialog=$("modal")
 if(dialog.open)dialog.close()
 dialog.innerHTML='<form id="dialogForm"><h2 id="dialogTitle">'+esc(title)+'</h2>'+html+
 '<footer>'+btn("cancel",submit?"Cancel":"Close")+(submit?'<button class="primary">'+esc(submit)+'</button>':"")+'</footer></form>'
 $("dialogForm").onsubmit=e=>{
  e.preventDefault()
  const values=Object.fromEntries(new FormData(e.target))
  values.categories=new FormData(e.target).getAll("category")
  dialog.close()
  if(callback)run(()=>callback(values))
 }
 dialog.showModal()
}
const input=(title,key,init="",required=false)=>'<label>'+esc(title)+'<input name="'+key+'" maxlength="400" '+(required?"required ":"")+'value="'+esc(init)+'"></label>'
const edit=(value="",title="Reason")=>'<label>'+esc(title)+'<textarea name="text" id="editText" maxlength="1500" required rows="5">'+esc(value)+'</textarea></label>'
const selectField=(title,key,options,value)=>'<label>'+esc(title)+pick(key,options,value).replace("<select","<select name="+key)+'</label>'
function newRequirement(id){
 const category=data.margin.categories.map(k=>'<label class="checkbox"><input type="checkbox" name="category" value="'+esc(k)+'">'+esc(label(k))+'</label>').join("")
 modal("New information requirement",selectField("Project","project",allIds().map(k=>[k,title(k)]),id||ui.scope)+
 selectField("Reporting period","period",calendar.periods.map(p=>[p.id,p.label]),ui.period)+
 input("Title","title","",true)+input("Description","description")+input("Reason for asking","reason")+
 input("Visualisation purpose","purpose","Audience-ready PMO visualisation",true)+
 selectField("Evidence type","kind",[["","Detect from title"],["text","Text explanation"],["reference","Document reference"],["number","Numeric value"]],"")+
 input("Unit for numeric value","unit")+selectField("Classification","classification",[["optional","Optional"],["required","Required"]],"optional")+
 '<fieldset><legend>Relevant sources</legend>'+category+'</fieldset>',"Inspect and create",async values=>{
  delete values.category
  for(const key of ["kind","description","reason"])if(!values[key])delete values[key]
  const {period,project}=values
  if(period!==ui.period)await setPeriod(period)
  ui.scope=project
  await extra(project,{action:"create",...values},"Requirement created")
 })
}
function requestDialog(p){
 const r=requestsFor(p.kind,p.id).find(x=>x.id===p.rid)
 if(!r||r.version!==p.version)throw Error("Request changed. Refresh and review again.")
 const titleText={edit:"Edit request",approve:"Approve request",reject:"Decline request",send:"Send request"}[p.op]
 modal(titleText,hint(title(p.id)+" · "+data.margin.month+" · v"+r.version+" · "+r.channel+" to "+r.recipient)+
 routeInfo(r.routing[r.field])+(p.op==="edit"?edit(r.body,"Message · editing clears approval"):note(r.body))+
 hint("The assigned owner and approved request version will be used."),titleText,
 v=>requestStep(p,v.text))
}
function manualReply(p){
 const x=data.extra[p.id],r=x.requests.find(t=>t.id===p.rid)
 const items=r.fields.map(id=>x.requirements.find(q=>q.id===id))
 modal("Synthetic response",hint("Simulation only · "+r.recipient+" · "+r.period)+
 input("Response reference","ref","",true)+items.map(q=>input(q.title+" · "+q.kind+" "+q.unit,q.id,"",true)).join(""),"Submit for validation",v=>{
  const answers=Object.fromEntries(items.map(q=>[q.id,{kind:q.kind,unit:q.unit,value:v[q.id]}]))
  return extra(p.id,{action:"reply",request_id:r.id,version:r.version,response:{request_id:r.id,version:r.version,project:p.id,
   period:r.period,sender:r.recipient,ref:v.ref,answers}},"Response processed")
 })
}
function evidenceDialog(p){
 const r=data.extra[p.id].requirements.find(q=>q.id===p.key)
 const text={accept:"Accept information",decline:"Reject information",clarify:"Request clarification",classify:r.classification==="required"?"Make optional":"Make required"}[p.op]
 modal(text,note(r.title)+hint(r.source)+(r.evidence?note(r.evidence.value+" "+r.evidence.unit):"")+
 (["clarify","decline"].includes(p.op)?edit():hint("This decision is logged. Regenerate visualisations after evidence changes.")),text,v=>
 extra(p.id,{action:p.op,ids:[r.id],text:v.text||"",classification:r.classification==="required"?"optional":"required"},text+" · recorded"))
}
function profile(){
 modal("Synthetic PMO profile",keyValues({name:person(data.margin.viewer),viewer:data.margin.viewer,period:data.margin.month})+btn("reset","Reset demo"),null)
}
