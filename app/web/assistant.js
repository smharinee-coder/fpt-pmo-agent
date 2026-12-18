"use strict";
const contextLabel=c=>title(c.scope)+" · "+calendar.periods.find(p=>p.id===c.period)?.label
const chatting=()=>({period:ui.period,scope:ui.scope,type:ui.kind})
const typeHere=()=>ui.kind===extraKind?"margin":ui.kind
function remember(entry){
 const c={...chatting(),...entry}
 anchor(c)
 conversation.push(c)
 save()
}
function starterButtons(){
 if(ui.tab==="visual")return ["Explain the chart","Show the underlying figures","Plot SPI against CPI","Compare project margins","Download this visualisation"].map(text=>btn("ask",text,{text}))
 const questions=[btn("inspect","Inspect current view",{},"","search")]
 if(ui.tab==="worklogs"&&ui.scope!==portfolio)questions.push(btn("ask","Explain effort variance",{text:"Explain the effort variance"}))
 if(ui.tab==="documents"&&ui.scope!==portfolio)questions.push(btn("ask","Find acceptance",{text:"Find customer acceptance confirmation"}))
 questions.push(btn("ask","Identify missing information",{text:"What information is missing?"}))
 if(ui.kind==="evm")questions.push(btn("ask","Behind schedule?",{text:"Which projects are behind schedule?"}))
 if(ui.kind===extraKind)questions.push(btn("ask","Outstanding requirements",{text:"Show my outstanding information requirements"}))
 questions.push(btn("ask","Draft "+types[ui.kind]+" report",{text:"Prepare the "+(ui.kind===extraKind?"comprehensive":ui.kind)+" report"}))
 return questions
}
async function attachViews(c){
 if(c.kind!=="view")return
 const category=c.category
 c.records=await Promise.all(ids(c.scope).map(id=>api("/api/projects/"+id+"/"+category+"?"+new URLSearchParams({period:c.period,report_type:c.type==="evm"?"evm":"margin"}))))
}
function chatContent(c,index){
 const active=c.period===ui.period&&(c.scope===ui.scope||c.scope===portfolio&&ui.scope===portfolio)
 const stamp=hint((c.provider||(c.question?"Local · deterministic":"Workspace"))+" · "+contextLabel(c)+" · "+(c.category?label(c.category):types[c.type])+(c.project&&c.project!==c.scope?" · "+title(c.project):"")+(c.version?" · v"+c.version:""))
 const restore=btn("restore","Return to scope",{index},"link","back")
 const chatQuestion=c.question?'<div class="user">'+esc(c.question)+'</div>':""
 const answer=c.kind==="gaps"?c.answer?.replace(/ (missing|stale)$/gim," · Missing / outdated"):c.answer
 let html=stamp+(c.screen?'<img alt="Synthetic screenshot" style="max-width:100%" src="data:image/png;base64,'+esc(c.screen)+'">':"")+(c.answer?'<p class="answer">'+esc(answer)+'</p>':"")
 const newer=conversation.slice(index+1).some(other=>other.period===c.period&&other.scope===c.scope&&other.type===c.type&&
   ["requests","requirements","gaps","finding"].includes(other.kind))
 html+=disclosures(c,active&&index===conversation.length-1)
 if(!active&&c.kind!=="text")html+=restore
 else if(c.kind==="report")html+=reportCard(c.type,c.scope,c.version,true)
 else if(c.kind==="metrics")html+=openView("financial","View evidence",c.scope,c.type)
 else if(c.kind==="source")html+=openView(c.tab,"Open "+tabs[c.tab][0],c.scope,c.type)
 else if(c.kind==="finding"&&!newer){
  const x=data.extra[c.scope],f=x.recommendations.find(r=>r.topic===c.topic)
  const q=x.requirements.find(r=>r.finding.topic===c.topic)
  if(q)html+=requirementCard(c.scope,q)
  else if(f&&f.status!=="dismissed")html+=recommendation(c.scope,f,true)
  else html+=openView(c.topic==="effort"?"worklogs":"documents","Inspect evidence",c.scope)+btn("custom","New requirement",{id:c.scope})
 }
 else if(["requirements","requests","gaps"].includes(c.kind)&&!newer){
  const kind=c.kind==="requirements"?extraKind:c.type
  for(const id of ids(c.scope)){
   if(c.project&&c.project!==id)continue
   const reqs=requestsFor(kind,id),r=reqs.find(v=>v.id===c.rid)
   if(c.rid&&(!r||r.version!==c.version)){html+=note("Earlier version. Review the current request.")+openView("requests","Open request",id,kind);continue}
   if(kind!==extraKind)html+=gapCards(kind,id)
   for(const req of reqs)if((!r||r.id===req.id)&&["draft","approved","sent"].includes(req.status))html+=requestCard(kind,id,req,true)
   html+=repliesFor(kind,id)
   if(kind===extraKind){
    const selected=r?data.extra[id].requirements.filter(q=>r.fields.includes(q.id)):[]
    html+=selected.length?selected.filter(q=>q.evidence||q.status==="clarification_requested").map(q=>requirementCard(id,q)).join(""):supplementPanel(id)
   }
  }
  html+=openView("requests","All requests",c.scope,kind)
 }
 return chatQuestion+'<div class="reply '+(c.question?'assistant-answer':'event')+'">'+(c.question?icon("chat"):"")+html+'</div>'
}
function drawChat(scroll=false){
 $("assistant").hidden=!ui.open
 $("launcher").hidden=ui.open
 document.body.classList.toggle("docked",ui.open)
 $("launcher").setAttribute("aria-expanded",ui.open)
 if(!ui.open)return
 const button=(act,text,symbol)=>'<button data-act="'+act+'" aria-label="'+text+'" title="'+text+'">'+icon(symbol)+'</button>'
 $("head").innerHTML='<div><b>PMO Assistant</b>'+hint(ui.live?"Microsoft · "+data.diagnostics.copilot.status:data.diagnostics.label)+'</div>'+button("newChat","New conversation","plus")+button("minimize","Minimise assistant","minus")+button("expand","Expand or restore","expand")+button("close","Close assistant","close")
 $("context").innerHTML=tag(ui.live?"Work IQ":"Active")+" "+esc(contextLabel(chatting()))+hint(tabs[ui.tab][0]+(reportKinds()?" · "+types[ui.kind]:""))
 if(ui.thread&&(ui.thread.scope!==ui.scope||ui.thread.period!==ui.period))$("context").innerHTML+=hint("Follow-ups · "+contextLabel(ui.thread))
 const starters=starterButtons(),list=$("messages"),old=list.scrollTop
 list.innerHTML=conversation.map(chatContent).join("")||'<div class="welcome">'+icon("chat")+'<h2>What would you like to check?</h2>'+hint("Using authorised synthetic records for "+title(ui.scope)+".")+starters.join("")+
  (ui.tab==="overview"?btn("ask","Retrieve project overview",{text:"Retrieve project overview data".replace("project overview","overview")}):"")+'</div>'
 $("suggestions").innerHTML=(conversation.length?starters.slice(0,2).join(""):"")+btn("assistTools","Tools & image")+btn("custom","New requirement",{},"","plus")+
  (conversation.length?btn("prompts","More prompts"):"")
 list.scrollTop=scroll?list.scrollHeight:old
}
function showChat(open){
 ui.open=open
 if(!open)document.body.classList.remove("expanded")
 drawChat(true);save()
 ;(open?$("question"):$("launcher")).focus()
}
async function ask(text,interpret=false){
 if(!text.trim())return
 if(!ui.open)showChat(true)
 const kind=ui.kind
 if(!ui.live&&!interpret&&await chartQuestion(text))return
 if(ui.live||interpret||/last quarter|spent more effort|spend more effort|mixed confirmation|^interpret .* reply$|draft commentary|suggest wording/i.test(text)){
  let item
  try{
   item=await api("/api/interpret",{text,scope:ui.scope,period:ui.period,revision:data.margin.revision,report:kind,provider:ui.live?"workiq":"local",synthetic:true})
   await attachViews(item)
  }catch(err){
   if(ui.live){
    remember({kind:"text",question:text,provider:"Work IQ · stopped",answer:err.message+" No local retry. Switch in Agent Connections and Diagnostics."})
    await refresh(false,true)
    return
   }
   throw err
  }
  remember({...item,question:text})
  $("question").value=""
  await refresh(false,true)
  return
 }
 if(await follow(text)!==false){
  $("question").value=""
  await refresh(false,true)
  $("question").focus()
  return
 }
 let query=text
 if(/exceeded .*hours|planned working hours|extra hours/i.test(text))query+=" explain effort"
 if(/customer .*approved|deliverable .*approved/i.test(text))query+=" customer acceptance"
 if(/performance|discrepancy/i.test(text)&&!/margin/i.test(text))query+=" EVM status"
 const result=await post({action:"chat",text:query,scope:ui.scope,report_type:kind})
 const item=result.navigation.card||{kind:"text"}
 if(result.navigation.audience)ui.audience=result.navigation.audience
 item.answer=result.data.chat.at(-1).answer
 item.question=text
 if(item.kind==="text"){
  ui.thread=null
  if(/(I can check missing|Choose one listed project and period)/.test(item.answer))item.answer="I can only check authorised project information. Try worklogs, outstanding inputs or EVM. Select one project and reporting period."
 }
 if(item.kind==="requirements"||item.kind==="finding")item.type=extraKind
 if(item.kind==="view"&&item.category==="milestones"&&/delay|why/i.test(text)&&item.scope!==portfolio){
  item.kind="finding";item.topic="recovery";item.type=extraKind
 }
 await attachViews(item)
 if(["view","finding","metrics","gaps"].includes(item.kind)){
  const current=await api("/api/workspace?period="+item.period)
  describe(item,current)
  if(item.kind==="metrics"&&/difference|discrepancy/i.test(text)){
   item.answer+="\nThe reason is unconfirmed. Use New requirement to request an explanation."
   item.explanation="Explain the difference between reported health and calculated EVM performance"
  }
  if(item.topic==="recovery")item.explanation="Confirm the reason for the milestone delay"
  if(item.kind==="finding"&&item.scope!==portfolio&&!current.extra[item.scope].recommendations.some(f=>f.topic===item.topic)){
   item.category=({effort:"worklogs",acceptance:"documents",recovery:"milestones"})[item.topic]
   item.kind="view"
   await attachViews(item)
   describe(item,current)
   item.answer+="\nReview the records for confirmation before opening a new requirement."
  }
  if(/details?|breakdown/i.test(text))item.intent="details"
 }
 remember(item)
 $("question").value=""
 await refresh(false,true)
 $("question").focus()
}
async function inspectView(){
 const c={...chatting(),question:"Inspect current view · "+tabs[ui.tab][0],tab:ui.tab}
 if(columns[ui.tab]||ui.tab==="overview"){
  c.kind="view";c.category=ui.tab==="daily"?ui.cadence:ui.tab
  await attachViews(c)
 }else if(ui.tab==="financial")c.kind="metrics"
 else if(ui.tab==="requests")c.kind="requests"
 else if(ui.tab==="reports"&&reportList(ui.kind,ui.scope).length){
  c.kind="report";c.version=ui.version||reportList(ui.kind,ui.scope)[0].version
 }else{
  c.kind="source";c.answer=ui.tab==="audit"?auditRows().length+" recorded events":ui.tab==="org"?
   ids().map(id=>Object.values(data.contacts[id])[0].reason).join(" "):ui.tab==="diagnostics"?data.diagnostics.method:"No report for this selection."
 }
 describe(c,data);remember(c);drawChat(true)
}
function assistantTools(){
 const d=data.diagnostics
 modal("Assistant tools",btn("diagnostics","Agent Connections and Diagnostics")+
  actions(btn("interpret","Interpret mixed confirmation")+btn("interpret","Draft commentary")+btn("interpret","Suggest wording for draft request"))+
  '<h3>Local screenshot · '+esc(d.screenshot)+'</h3>'+hint("PNG or JPEG up to 3 MiB. The preview stays in this browser tab. No cloud vision.")+
  '<label>Source view<input id="imageSource" maxlength="80" value="'+esc(tabs[ui.tab][0])+'"></label>'+
  '<input type="file" id="imageFile" accept="image/png,image/jpeg" aria-label="Synthetic screenshot">'+
  '<label class="checkbox"><input type="checkbox" id="fictional">I confirm this image is synthetic</label>'+
  btn("screen","Inspect screenshot",{},"primary"))
}
async function screenUpload(){
 const file=$("imageFile").files[0],source=$("imageSource").value
 if(!$("fictional").checked||!file||file.size>3145728)throw Error("Confirm a synthetic image up to 3 MiB.")
 const r=await fetch("/api/screen?synthetic=true&source="+encodeURIComponent(source),{method:"POST",body:file,headers:{"X-PMO":"local"}})
 const s=await r.json()
 if(!r.ok)throw Error(s.detail)
 remember({kind:"text",provider:"Local image · "+s.engine,screen:s.thumbnail,question:s.source,
 answer:(s.text||"No readable text returned.")+"\n"+(s.candidates.length?"Visible numeric candidates\n"+s.candidates.join("\n")+"\n":"")+s.limits+"\n"+s.next})
 drawChat(true)
}
