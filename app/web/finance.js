"use strict";
function quadrant(){
 const points=ids().map(id=>({id,...data.evm.summary.projects[id].metrics})).filter(p=>p.spi!=null&&p.cpi!=null)
 if(!points.length)return empty("No complete indices","Resolve outstanding inputs to plot performance.")
 const range=Math.max(.1,...points.flatMap(p=>[Math.abs(p.spi-1),Math.abs(p.cpi-1)]))*1.28
 const dots=points.map((p,i)=>{
  const x=320+(p.spi-1)*224/range,y=151-(p.cpi-1)*105/range,ty=57+30*i
  return '<path class="leader" d="M'+x+' '+y+' L'+(553+i*5)+' '+ty+'"/><circle class="'+statusColor(p.status)+'" cx="'+x+'" cy="'+y+'" r="6"/><text x="569" y="'+(ty+4)+'">'+esc(title(p.id))+'</text>'
 }).join("")
 return '<svg class="plot" role="img" aria-label="SPI and CPI comparison. Exact values in the project table." viewBox="0 0 680 302">'+
 '<rect x="96" y="46" width="448" height="210" fill="#f5f8fc"/><path d="M96 151H544M320 46V256" stroke="#6d829e" stroke-dasharray="5 3"/>'+
 '<text x="98" y="282">Behind schedule</text><text x="438" y="282">Ahead of schedule</text><text x="292" y="282">SPI 1.0</text>'+
 '<text x="12" y="54">Under cost</text><text x="12" y="254">Over cost</text><text x="12" y="154">CPI 1.0</text>'+
 '<text x="95" y="33">'+(1-range).toFixed(3)+'</text><text x="501" y="33">'+(1+range).toFixed(3)+'</text>'+dots+'</svg>'
}
function metrics(kind,scope){
 const state=data[kind],p=state.summary.projects[scope]
 const t=p?p.metrics:state.summary.totals
 if(kind==="evm")return strip([["SPI",t?.spi],["CPI",t?.cpi],["EAC · USD",money(t?.eac)],["VAC · USD",money(t?.vac)]].map(([k,v])=>[k,v??"—"]))
 return strip([["Revenue · USD",money(p?p.values.revenue:t?.revenue)],["Actual cost",money(p?p.values.actual_cost:t?.actual_cost)],["Profit",money(p?t?.margin:t?.profit)],[p?"Margin":"Weighted margin",pct(t?.percent)]])
}
function comparison(kind,scope){
 const evm=kind==="evm"
 return table(evm?["Project","Reported health","Calculated health","SPI","CPI","Readiness","Inputs"]:["Project","Revenue","Actual cost","Profit","Margin","Readiness"],ids(scope).map(id=>{
  const p=data[kind].summary.projects[id],m=p.metrics
  return evm?[projectButton(id)+(p.hidden_issue?hint("Reported Green, calculated EVM Red. PMO review recommended."):""),tag(p.reported_status),tag(p.calculated_status),esc(m?.spi??"—"),esc(m?.cpi??"—"),fieldCount(kind,id),
   details("BAC / PV / EV / AC",data.evm.required_fields.map(f=>hint(fields[f]+" · "+money(p.values[f]))).join("")+hint("EAC "+money(m?.eac)+" · VAC "+money(m?.vac)))]:
   [projectButton(id),money(p.values.revenue),money(p.values.actual_cost),money(m?.margin),pct(m?.percent),fieldCount(kind,id)]
 }))
}
function financial(){
 const kind=ui.kind, state=data[kind],evm=kind==="evm"
 const list=ids().map(id=>gapCards(kind,id)).join("")
 return actions(segment({margin:types.margin,evm:types.evm},kind,"kind")+openView("reports","Report history",ui.scope,kind))+
 card(title(ui.scope)+" · "+fieldCount(kind),metrics(kind,ui.scope)+comparison(kind,ui.scope),
 draftReport(kind,ui.scope),evm?"Cumulative values · "+data.margin.context.cutoff+" · Calculated "+((ui.scope===portfolio?state.summary.totals:state.summary.projects[ui.scope].metrics)?.status||"pending"):"USD · period flows")+
 (evm?card("Schedule and cost performance",quadrant()+content(details("Calculation rules",hint(state.summary.assumptions))),"","Reference lines at 1.0 · dot colours use the configured EVM bands"):"")+
 (list?card("Outstanding evidence",content(list)):"")+
 card("Evidence explorer",table(["Reference","Project","Field","Period","USD","Validation"],state.evidence.filter(e=>ids().includes(e.project)).map(e=>[
 esc(e.ref)+hint(e.source),esc(title(e.project)),esc(fields[e.field])+hint(e.kind),esc(shortPeriod(e.period)),money(e.amount),tag(e.outcome)+hint(e.reason)
 ]))+content(ids().map(id=>Object.values(state.summary.projects[id].decisions).map(d=>note(title(id)+" · "+d.ref+" · "+d.reason)).join("")).join("")))+historyTable(kind)
}
function reportList(kind,scope){
 return data[kind].reports.filter(r=>r.scope===scopeKey(kind,scope))
}
function draftReport(kind,id){
 return btn("report","Draft report",{kind,id,decision:"draft"},"primary","plus")
}
function historyTable(kind){
 const rows=reportList(kind,ui.scope).map(r=>["v"+r.version,tag(r.status)+(r.current?"":hint("Historical")),r.resolved+"/"+r.required,openView("reports","Open report",ui.scope,kind,"link",r.version)])
 return rows.length?card("Report history",table(["Version","Status","Coverage",""],rows)):""
}
function reportCard(kind,id,version,compact=false){
 const r=reportList(kind,id).find(x=>x.version===version)
 if(!r)return note("Report unavailable. Refresh this period.")
 const choice=(decision,name)=>btn("report",name,{kind,id,version,decision},decision==="approve"||decision==="review"?"primary":"")
 let controls="",explanation=""
 if(!r.current)explanation="Historical version. Draft again to use current evidence."
 else {
  controls+=choice("edit","Edit commentary")
  if(r.status==="draft")controls+=choice("review","Record review")
  if(["draft","reviewed"].includes(r.status))controls+=choice("reject","Reject report")
  if(r.status==="reviewed"&&r.complete)controls+=choice("approve","Final approval")
  if(r.status==="approved")controls+=choice("release","Simulate release")
  if(!r.complete)explanation="Required information is unresolved. Final approval is blocked."
 }
 const downloads=["html","json"].map(f=>'<a class="button" download="'+esc(kind+"-"+id+"-"+ui.period+"-v"+version+"."+f)+'" href="'+esc(reportURL(kind,id,version,f,true))+'">'+icon("download")+f.toUpperCase()+'</a>').join("")
 return '<div class="message-card">'+actions('<b>'+esc(title(id))+' · v'+version+'</b>'+tag(r.status)+tag(r.complete?"Complete":"Incomplete")+(r.current?"":tag("Historical")))+
 hint(types[kind]+" · "+data.margin.month+" · cutoff "+data.margin.context.cutoff+" · "+r.resolved+"/"+r.required+" covered")+ (r.text?note(r.text):"")+
 (explanation?note(explanation):"")+actions(controls+downloads+(compact?openView("reports","Open report",id,kind,"link",version):"")+
 (!r.complete&&r.current?openView("requests","Review outstanding evidence",id,kind):""))+'</div>'
}
function reportsView(){
 const k=ui.kind,id=ui.scope,list=reportList(k,id),r=list.find(v=>v.version===ui.version)||list[0]
 const options=actions(segment(types,k,"kind")+draftReport(k,id))
 const x=ids().map(id=>data.extra[id].readiness)
 const checks=x.reduce((a,b)=>[a[0]+b.accepted,a[1]+b.required,a[2]+b.optional_outstanding+b.recommendations],[0,0,0])
 const coverage=k==="comprehensive"?strip([["Margin",fieldCount("margin")],["EVM",fieldCount("evm")],["Context accepted",checks[0]+"/"+checks[1]],["Optional open",checks[2]]]):metrics(k,id)
 return options+card("Current readiness",coverage,openView(k==="comprehensive"?"requests":"financial","Inspect inputs",id,k),(k==="comprehensive"?"":fieldCount(k)+" · ")+"Live data · separate from frozen versions")+
 (!r?empty("No report yet","Generate a draft for this scope and period."):card(types[k]+" report",reportCard(k,id,r.version)+
 '<iframe title="Report preview" sandbox="allow-same-origin" src="'+esc(reportURL(k,id,r.version,"html"))+'"></iframe>',
 actions(pick("Version",list.map(v=>[v.version,"v"+v.version+" · "+label(v.status)+(v.current?"":" · Historical")]),r.version)+pick("Audience",[["pmo","PMO review"],["senior","Senior management"]],ui.audience))))
}
