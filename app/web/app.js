"use strict";
function save(){
 try{sessionStorage.setItem("workspace11",JSON.stringify({token:data.margin.token.split("_")[0],ui,conversation}))}catch{notice("Tab storage full. Conversation kept in memory.",true)}
}
const reportKinds=()=>["reports","requests"].includes(ui.tab)
function navigation(){
 $("nav").innerHTML=Object.entries(tabs).filter(([k])=>k!=="reports").map(([key,[text,symbol]],i)=>
  (i===0||i===7?'<h3>'+(i?"PMO operations":"Project workspace")+'</h3>':"")+
  '<button aria-label="'+text+'" title="'+text+'" data-act="tab" data-key="'+key+'" '+(ui.tab===key?'aria-current="page"':'')+'>'+icon(symbol)+'<span>'+text+'</span></button>').join("")+
  '<div class="bottom">'+btn("reset","Reset demo",{},"","reset")+hint("Synthetic workspace · Local")+'</div>'
}
function render(scroll=false){
 const origin=ui.thread?.origin
 if(origin&&(origin.period!==ui.period||origin.scope!==ui.scope||origin.type!==ui.kind))ui.thread=null
 navigation()
 $("Project").innerHTML=[portfolio,...allIds()].map(id=>'<option value="'+esc(id)+'">'+esc(id===portfolio?"All projects":title(id))+'</option>').join("")
 $("Project").value=ui.scope
 $("period").value=ui.period
 $("profile").textContent=person(data.margin.viewer).split(" ").map(x=>x[0]).join("")
 $("connection").innerHTML='<i></i>Deterministic demo'
 if(ui.live)$("connection").textContent="Work IQ · "+(data.diagnostics.copilot.status.startsWith("Verified")?"Verified":"Check status")
 $("connection").title=ui.live?data.diagnostics.copilot.status:data.diagnostics.label
 $("bell").innerHTML=icon("bell")+(notifications().length?'<sup>'+notifications().length+'</sup>':"")
 const back=ui.scope!==portfolio?btn("portfolio","Portfolio",{},"link","back"):""
 const tools=ui.tab==="overview"?openView("visual","Visualise data",ui.scope):ui.tab==="reports"?btn("refresh","Refresh"):openView("reports","Report history",ui.scope,ui.kind)
 const header='<div class="page-head"><div>'+actions(back+hint((ui.scope===portfolio?"All projects":title(ui.scope))+"  /  "+data.margin.month))+
 '<h1>'+tabs[ui.tab][0]+'</h1></div>'+tools+'</div>'
 const view={overview,visual,org:organization,requests:collectionView,reports:reportsView,audit:()=>audit(),diagnostics}
 $("workspace").innerHTML=header+(view[ui.tab]||categoryView)()
 drawChat(scroll);save()
}
async function loadViews(){
 if(ui.tab==="visual")return loadChart()
 const category=ui.tab==="daily"?ui.cadence:ui.tab
 if(!columns[ui.tab])return
 await Promise.all(ids().map(async id=>{
  views[id]??={}
  if(category==="risks"&&!views[id].tickets)views[id].tickets=await api("/api/projects/"+id+"/tickets?period="+ui.period)
  if(!views[id][category])views[id][category]=await api("/api/projects/"+id+"/"+category+"?period="+ui.period)
 }))
}
async function refresh(restart=false,scroll=false){
 ui.generated=false
 if(!Object.hasOwn(tabs,ui.tab))ui.tab="overview"
 const next=await api("/api/workspace?period="+ui.period)
 if(restart||data&&next.margin.token.split("_")[0]!==data.margin.token.split("_")[0]){
  ui.subset=null;ui.thread=null;conversation=[];ui.version=null;ui.open=false;ui.live=false;$("question").value=""
  $("messages").replaceChildren()
  document.body.classList.remove("expanded")
 }
 data=next
 if(![portfolio,...allIds()].includes(ui.scope))ui.scope=portfolio
 await loadViews()
 render(scroll)
}
async function setPeriod(value){
 ui.period=value;ui.version=null;filters={};views={}
 await refresh(false,true)
}
async function navigate(tab,scope=ui.scope,kind=ui.kind,version=null){
 if($("modal").open)$("modal").close()
 ui.generated=false
 if(tab!==ui.tab||scope!==ui.scope){ui.thread=null;ui.subset=null}
 if(!Object.hasOwn(tabs,tab))tab="overview"
 if(!["reports","requests"].includes(tab))kind="margin"
 Object.assign(ui,{tab,scope,kind,version})
 filters={};search="";$("search").value=""
 document.body.classList.remove("mobile-nav")
 await loadViews()
 render();$("workspace").scrollTop=0
 if(!ui.open)$("workspace").focus()
}
async function run(job){
 if(busy)return
 busy=true;$("loader").hidden=false
 $("workspace").setAttribute("aria-busy","true")
 try{await job()}
 catch(err){
  errors.push(err.message)
  const stale=/changed|stale|version|reset|refresh/i.test(err.message)
  if(data&&stale){try{await refresh(false,true)}catch{}}
  if(!data||err instanceof TypeError&&err.message.includes("fetch")){
   $("connection").textContent="Disconnected"
   $("workspace").innerHTML=empty("Cannot load workspace",err.message,btn("retry","Retry"))
  }
  notice(stale?"State refreshed. Review the current version before trying again. "+err.message:err.message,true)
 }finally{busy=false;$("loader").hidden=true;$("workspace").removeAttribute("aria-busy")}
}
function post(body){
 return api("/api/action",{period:ui.period,revision:data.margin.revision,...body})
}
async function extra(id,body,message){
 const result=await api("/api/requirements",{period:ui.period,project:id,revision:data.margin.revision,...body})
 const req=body.request_id?result.requests.find(r=>r.id===body.request_id):
  body.action==="draft"?result.requests.at(-1):result.requests.slice().reverse().find(r=>body.ids?.some(key=>r.fields.includes(key)))
 if(!ui.open){ui.kind=extraKind;ui.tab="requests";ui.scope=id}
 remember({kind:"requirements",type:extraKind,scope:ui.scope,project:id,rid:req?.id,version:req?.version,answer:message})
 await refresh(false,true)
 notice(message)
}
async function financialStep(kind,id,body,message){
 const result=await post({scope:id,report_type:kind,...body})
 const r=result.data.requests.filter(r=>r.project===id).sort((a,b)=>b.id-a.id)[0]
 if(!ui.open){ui.tab="requests";ui.kind=kind}
 remember({kind:"requests",scope:ui.scope,project:id,type:kind,rid:r?.id,version:r?.version,answer:message+" · "+title(id)})
 await refresh(false,true)
 notice(message)
}
async function approveAndSend(p){
 const params={request_id:p.rid,version:p.version,text:""}
 if(p.kind===extraKind){
  const approve=await api("/api/requirements",{period:ui.period,project:p.id,revision:data.margin.revision,action:"approve",...params})
  data.margin.revision=approve.revision
  await api("/api/requirements",{period:ui.period,project:p.id,revision:approve.revision,action:"send",...params})
 }else{
  const approve=await post({scope:p.id,report_type:p.kind,action:"approve",...params})
  data.margin.revision=approve.data.revision
  await post({scope:p.id,report_type:p.kind,action:"send",...params})
 }
 if(!ui.open){ui.tab="requests";ui.scope=p.id;ui.kind=p.kind}
 await refresh(false,true)
 notice("Approved and sent. Simulated responses are available from Notifications.")
}
function requestStep(p,text){
 const message={approve:"Approval recorded",reject:"Request declined",send:"Simulated delivery recorded",edit:"New draft saved. Review required.",reply:"Reply processed"}[p.op]
 const body={action:p.op,version:p.version,request_id:p.rid,text:text||""}
 if(p.kind===extraKind)return extra(p.id,{...body,fixture:p.key},message)
 return financialStep(p.kind,p.id,{...body,ref:p.key||""},message)
}
async function handle(b){
 const act=b.dataset.act,p=JSON.parse(b.dataset.props||"{}")
 const dialog=$("modal")
 if(dialog.open&&b.closest("dialog"))dialog.close()
 switch(act){
  case "chartDownload":return downloadChart()
  case "plotAsk":showChat(true);return

  case "approveSend":return approveAndSend(p)
  case "followupDraft":return financialStep(p.kind,p.id,{action:"draft",field:p.field},"Follow-up drafted for review")
  case "generateVisualisation":await loadVisualFacts();ui.generated=true;render();return
  case "tab":return navigate(b.dataset.key)
  case "view":if(b.closest("#assistant"))showChat(false);return navigate(p.tab,p.scope,p.kind,p.version)
  case "project":return navigate("overview",p.id)
  case "portfolio":return navigate(ui.tab,portfolio,ui.kind)
  case "kind":return navigate(ui.tab,ui.scope,p.id)
  case "cadence":ui.cadence=p.id;return navigate("daily")
  case "reset":return modal("Reset demonstration?",note("Start a new run for all periods. Earlier databases stay archived locally."),"Reset demo",async()=>{
   await post({action:"reset",confirm:true})
   Object.assign(ui,{tab:"overview",scope:portfolio,kind:"margin",period:calendar.default,audience:"pmo"})
   views={};filters={};search="";$("search").value="";await refresh(true)
  })
  case "assistTools":return assistantTools()
  case "screen":return screenUpload()
  case "interpret":return ask(b.textContent,true)
  case "offline":ui.live=false;render();return
  case "chooseLive":return modal("Choose Microsoft Work IQ?",note("Only authorised synthetic objectives. Interactive sign-in may be required and usage may consume credits. No automatic fallback."),"Use Work IQ",()=>{ui.live=true;render()})
  case "ask":return ask(p.text)
  case "report":return reportStep(p)
  case "draft":return financialStep(p.kind,p.id,{action:"draft",field:p.field},"Draft saved")
  case "request":return requestDialog(p)
  case "reply":return requestStep({...p,op:"reply"})
  case "resolve":{
   const a=data[p.kind].summary.projects[p.id].advice[p.field]
   if(!a||a.review_id!==p.review_id)throw Error("Evidence changed. Refresh before deciding.")
   const agree=a.recommended_ref===p.ref
   return modal("Resolve conflict",note(title(p.id)+" · "+data.margin.month+" · "+fields[p.field]+" · "+a.currency+" "+money(p.amount)+" · "+p.ref)+
    hint(agree?"Review or edit the proposed reason.":a.recommended_ref?"Explain why you prefer this alternative.":"Explain why this source is appropriate.")+
    edit(agree?a.explanation+" "+a.supporting_refs.join(", "):""),"Record decision",
    v=>financialStep(p.kind,p.id,{action:"resolve",field:p.field,ref:p.ref,review_id:p.review_id,text:v.text},"Decision recorded"))
  }
  case "custom":return newRequirement(p.id,p.subject)
  case "manualReply":return manualReply(p)
  case "recommend":return extra(p.id,{action:p.op,topic:p.topic,classification:p.classification},p.op==="dismiss"?"Recommendation dismissed":"Requirement added")
  case "assign":return extra(p.id,{action:"assign",ids:[p.key],text:p.contact},"Delivery owner confirmed")
  case "bundle":return extra(p.id,{action:"draft",ids:p.keys},"Combined request drafted")
  case "requirement":return p.op==="draft"?extra(p.id,{action:"draft",ids:[p.key]},"Request drafted"):evidenceDialog(p)
  case "prompts":return modal("Suggested actions",actions(starterButtons().join("")+btn("ask","Draft comprehensive report",{text:"Generate a comprehensive report"})+btn("ask","Which projects are behind schedule?",{text:"Which projects are behind schedule?"})))
  case "inspect":return inspectView()
  case "restore":{
   const c=conversation[p.index]
   ui.scope=c.scope;ui.kind=c.type;ui.tab=c.kind==="report"?"reports":c.category==="weekly"?"daily":tabs[c.category]?c.category:"requests"
   await setPeriod(c.period);anchor(c);save();drawChat(true);return
  }
  case "close":case "minimize":return showChat(false)
  case "expand":document.body.classList.toggle("expanded");return
  case "newChat":ui.thread=null;conversation=[];$("question").value="";drawChat();save();$("question").focus();return
  case "diagnostics":if(ui.open)showChat(false);return navigate("diagnostics")
  case "profile":return profile()
  case "notifications":return modal("Notifications and simulated responses",notifications().join("")||note("Nothing pending in this scope."))
  case "refresh":return refresh()
  case "retry":return location.reload()
 }
}
document.addEventListener("click",e=>{
 const b=e.target.closest("button[data-act]")
 if(b)run(()=>handle(b))
})
document.addEventListener("change",e=>{
 const el=e.target
 if(el.closest("dialog")||el.tagName!=="SELECT")return
 if(busy){render();return}
 run(async()=>{
  if(el.id.startsWith("chart")){
   if(el.id==="chartCategory")ui.metric=Object.keys(chartMeta()).find(k=>chartMeta()[k][0]===el.value)
   if(el.id==="chartMetric")ui.metric=el.value
   if(el.id==="chartCompare")ui.compare=el.value
   ui.style=el.id==="chartStyle"?el.value:"auto"
   await loadChart();render();return
  }
  if(el.id==="Project")return navigate(ui.tab,el.value,ui.kind)
  if(el.id==="period"){$("workspace").scrollTop=0;return setPeriod(el.value)}
  if(el.id==="Version")ui.version=Number(el.value)
  else if(el.id==="Audience"&&ui.tab==="visual"){ui.statementAudience=el.value;ui.generated=false}
  else if(el.id==="Audience")ui.audience=el.value
  else filters[el.id]=el.value
  render()
 })
})
$("search").oninput=e=>{
 if(!data||busy)return
 search=e.target.value.toLowerCase().trim();$("workspace").scrollTop=0;ui.tab="overview";ui.scope=portfolio;ui.kind="margin";filters={};render()
}
$("launcher").onclick=()=>{if(data)showChat(true)}
$("launcher").innerHTML=icon("chat")+"Ask PMO Assistant"
$("chat").onsubmit=e=>{e.preventDefault();run(()=>ask($("question").value))}
$("question").onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();$("chat").requestSubmit()}}
$("menu").innerHTML=icon("menu")
$("glass").innerHTML=icon("search")
document.querySelector(".send").innerHTML=icon("send")
$("menu").onclick=()=>document.body.classList.toggle(innerWidth<=900?"mobile-nav":"collapsed")
document.onkeydown=e=>{if(e.key==="Escape"&&!$("modal").open){document.body.classList.remove("mobile-nav");if(ui.open)showChat(false)}}
const resize=w=>document.body.style.setProperty("--assistant",Math.max(360,Math.min(innerWidth*.6,w))+"px")
$("resize").onpointerdown=e=>$("resize").setPointerCapture(e.pointerId)
$("resize").onpointermove=e=>{if($("resize").hasPointerCapture(e.pointerId))resize(innerWidth-e.clientX)}
$("resize").onkeydown=e=>{if(["ArrowLeft","ArrowRight"].includes(e.key))resize($("assistant").clientWidth+(e.key==="ArrowLeft"?24:-24))}
run(async()=>{
 calendar=await api("/api/periods")
 $("period").innerHTML=calendar.periods.map(p=>'<option value="'+esc(p.id)+'">'+esc(p.label)+'</option>').join("")
 const saved=JSON.parse(sessionStorage.getItem("workspace11")||"null")
 ui.period=calendar.default
 if(saved){Object.assign(ui,saved.ui);ui.live=false;conversation=saved.conversation}
 const prior=saved?.token
 await refresh(false,true)
 if(prior&&prior!==data.margin.token.split("_")[0]){ui.thread=null;conversation=[];showChat(false)}
})
