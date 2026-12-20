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
 return table(evm?["Project","Status","Calculated health","SPI","CPI","Readiness","Inputs"]:["Project","Revenue","Actual cost","Profit","Margin","Readiness"],ids(scope).map(id=>{
  const p=data[kind].summary.projects[id],m=p.metrics
  return evm?[projectButton(id)+(p.hidden_issue?hint("Reported Green, calculated EVM Red. PMO review recommended."):""),tag(p.reported_status),tag(p.calculated_status),esc(m?.spi??"—"),esc(m?.cpi??"—"),fieldCount(kind,id),
   details("BAC / PV / EV / AC",data.evm.required_fields.map(f=>hint(fields[f]+" · "+money(p.values[f]))).join("")+hint("EAC "+money(m?.eac)+" · VAC "+money(m?.vac)))]:
   [projectButton(id),money(p.values.revenue),money(p.values.actual_cost),money(m?.margin),pct(m?.percent),fieldCount(kind,id)]
 }))
}
function evidenceReview(){
 const kind=ui.kind, state=data[kind],evm=kind==="evm"
 return card(title(ui.scope)+" · "+fieldCount(kind),metrics(kind,ui.scope)+comparison(kind,ui.scope),
 draftReport(kind,ui.scope),evm?"Cumulative values · "+data.margin.context.cutoff+" · Calculated "+((ui.scope===portfolio?state.summary.totals:state.summary.projects[ui.scope].metrics)?.status||"pending"):"USD · period flows")+
 (evm?card("Schedule and cost performance",quadrant()+content(details("Calculation rules",hint(state.summary.assumptions))),"","Reference lines at 1.0 · dot colours use the configured EVM bands"):"")+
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
 return options+card("Current readiness",coverage,openView("requests","Inspect inputs",id,k),(k==="comprehensive"?"":fieldCount(k)+" · ")+"Live data · separate from frozen versions")+
 (!r?empty("No report yet","Generate a draft for this scope and period."):card(types[k]+" report",reportCard(k,id,r.version)+
 '<iframe title="Report preview" sandbox="allow-same-origin" src="'+esc(reportURL(k,id,r.version,"html"))+'"></iframe>',
 actions(pick("Version",list.map(v=>[v.version,"v"+v.version+" · "+label(v.status)+(v.current?"":" · Historical")]),r.version)+pick("Audience",[["pmo","PMO review"],["senior","Senior management"]],ui.audience))))
}
function portfolioFinancialSummary(){
 const rows=ids().map(id=>{
  const p=data.margin.summary.projects[id],e=data.evm.summary.projects[id]
  const cell=(v,format=money)=>v==null?"Pending":format(v)
  return [projectButton(id),cell(p.values.revenue),cell(p.values.actual_cost),cell(p.metrics?.margin),cell(p.metrics?.percent,pct),cell(e.values.budget_at_completion),cell(e.values.actual_cost_to_date)]
 })
 return card("Portfolio financial summary",table(["Project","Revenue","Actual cost","Profit","Margin","Budget at completion","Cost to date"],rows,"portfolio-finance"),"","USD · validated inputs only")
}
const visualAudiences={bom:"Board of Management (BOM)",bod:"Board of Directors (BOD)",client:"Client",director:"Project Director"}
function evidenceGaps(id){
 const gaps=[]
 for(const kind of ["margin","evm"]){
  const project=data[kind].summary.projects[id]
  for(const [field,reason] of Object.entries(project?.gaps||{}))gaps.push({kind,field,reason})
 }
 const readiness=data.extra[id].readiness
 const outstanding=Math.max(0,readiness.required-readiness.accepted)
 if(outstanding)gaps.push({kind:"comprehensive",field:outstanding+" required context item(s)",reason:"Need PM review"})
 for(const category of ["milestones","tickets","worklogs"]){
  if(views[id]?.[category]?.availability!=="available")gaps.push({kind:"comprehensive",field:label(category),reason:views[id]?.[category]?.availability||"unavailable"})
 }
 return gaps
}
function visualizationRows(scope=ui.scope){
 return ids(scope).map(id=>({id,overview:data.overview[id].records[0],margin:data.margin.summary.projects[id],evm:data.evm.summary.projects[id]}))
}
function visualBars(rows,field,labelText,format=value=>String(value??"—")){
 const values=rows.map(row=>Number(field(row)||0)),max=Math.max(1,...values)
 return '<div class="viz-bars" role="img" aria-label="'+esc(labelText)+'">'+rows.map((row,i)=>{
  const value=values[i],width=Math.max(0,Math.min(100,value/max*100))
  return '<div class="viz-bar-row"><span>'+esc(title(row.id))+'</span><div class="viz-bar-track"><i style="width:'+width+'%"></i></div><b>'+esc(format(value))+'</b></div>'
 }).join("")+'</div>'
}
function visualStatus(rows){
 const counts={Green:0,Amber:0,Red:0}
 for(const row of rows){const status=row.overview.reported_status;if(status in counts)counts[status]++}
 const total=Math.max(1,rows.length)
 return '<div class="rag-summary">'+Object.entries(counts).map(([name,value])=>'<div><i class="rag-'+name.toLowerCase()+'"></i><strong>'+value+'</strong><span>'+name+'</span><small>'+Math.round(value/total*100)+'%</small></div>').join("")+'</div>'
}
async function loadVisualFacts(){
 await Promise.all(ids().flatMap(id=>["milestones","tickets","risks","worklogs"].map(async category=>{
  views[id] ||= {}
  if(!views[id][category])views[id][category]=await api("/api/projects/"+id+"/"+category+"?period="+encodeURIComponent(ui.period))
 })))
}
function categoryRecords(rows,category){
 return rows.flatMap(row=>views[row.id]?.[category]?.records||[])
}
function visualStatusCounts(records,statuses,key){
 const counts=Object.fromEntries(statuses.map(s=>[s,0]))
 for(const record of records){const value=record[key];if(value in counts)counts[value]++}
 const total=Math.max(1,records.length)
 return '<div class="rag-summary">'+Object.entries(counts).map(([name,value])=>'<div><i class="rag-'+(name.toLowerCase()==="completed"||name.toLowerCase()==="closed"?"green":name.toLowerCase()==="blocked"||name.toLowerCase()==="red"?"red":"amber")+'"></i><strong>'+value+'</strong><span>'+esc(name)+'</span><small>'+Math.round(value/total*100)+'%</small></div>').join("")+'</div>'
}
function workloadChart(rows){
 const records=categoryRecords(rows,"worklogs")
 const totals=new Map()
 for(const record of records){const item=totals.get(record.team)||{planned:0,actual:0};item.planned+=Number(record.planned||0);item.actual+=Number(record.actual||0);totals.set(record.team,item)}
 if(!totals.size)return empty("Workload unavailable","No worklog records are available for this period.")
 const max=Math.max(1,...[...totals.values()].flatMap(x=>[x.planned,x.actual]))
 return '<div class="viz-bars">'+[...totals].map(([team,value])=>'<div class="workload-row"><span>'+esc(team)+'</span><div><i style="width:'+value.planned/max*100+'%"></i><b style="width:'+value.actual/max*100+'%"></b></div><small>'+num(value.actual)+" / "+num(value.planned)+" h</small></div>").join("")+'</div><div class="viz-legend"><i></i> Actual hours <b></b> Planned hours</div>'
}
function riskChart(rows){
 const records=categoryRecords(rows,"risks").filter(r=>!["closed","resolved"].includes(String(r.status).toLowerCase()))
 if(!records.length)return empty("No active risk records","No open risks were reported for this period.")
 return visualStatusCounts(records,["High","Medium","Low"],"reported_severity")
}
function visualMetricRows(rows,audience){
 const progressValue=rows.length?rows.reduce((sum,row)=>sum+Number(row.overview.progress_pct||0),0)/rows.length:0
 const marginSummary=ui.scope===portfolio?data.margin.summary.totals:rows[0]?.margin?.metrics
 const evmSummary=ui.scope===portfolio?data.evm.summary.totals:rows[0]?.evm?.metrics
 const green=rows.filter(r=>r.overview.reported_status==="Green").length
 const revenue=ui.scope===portfolio?data.margin.summary.totals?.revenue:rows[0]?.margin?.values?.revenue
 const cost=ui.scope===portfolio?data.margin.summary.totals?.actual_cost:rows[0]?.margin?.values?.actual_cost
 const budget=rows.reduce((sum,row)=>sum+Number(row.evm.values?.budget_at_completion||0),0)
 const actualToDate=rows.reduce((sum,row)=>sum+Number(row.evm.values?.actual_cost_to_date||0),0)
 const marginPct=marginSummary?.percent??marginSummary?.margin_pct
 const base=[["Total projects",String(rows.length)],["Average complete",num(progressValue,0)+"%"],["Green status",green+" / "+rows.length]]
 const financial=[["Revenue",money(revenue)],["Actual cost",money(cost)],["Margin",pct(marginPct)]]
 const schedule=[["Schedule index · SPI",evmSummary?.spi==null?"—":num(evmSummary.spi,2)],
  ["Cost index · CPI",evmSummary?.cpi==null?"—":num(evmSummary.cpi,2)]]
 const utilisation=budget?num(actualToDate/budget*100,0)+"%":"—"
 if(audience==="client")return [base[0],base[1],["Milestones complete",num(progressValue,0)+"%"]]
 if(audience==="bod")return [base[0],base[2],financial[2],...schedule,["Required context",rows.reduce((sum,row)=>sum+data.extra[row.id].readiness.accepted,0)+" accepted"]]
 if(audience==="director")return [["Delivery complete",num(progressValue,0)+"%"],...schedule,["Budget utilisation",utilisation],["Estimate at completion",money(evmSummary?.eac)],["Variance at completion",money(evmSummary?.vac)]]
 return [base[0],["Total budget",money(budget)],["Total cost to date",money(actualToDate)],["Budget utilisation",utilisation],base[1]]
}
function visualDashboard(){
 const rows=visualizationRows(),audience=ui.statementAudience||"bom"
 const portfolioScope=ui.scope===portfolio
 const headline={bom:portfolioScope?"Portfolio performance statement":"Project performance statement",
  bod:portfolioScope?"Board performance and governance":"Project governance statement",
  client:"Delivery progress statement",director:"Project control statement"}[audience]||"Performance Statement"
 const metrics=visualMetricRows(rows,audience)
 const progressChart=visualBars(rows,row=>row.overview.progress_pct,"Project delivery progress",value=>num(value,0)+"%")
 const statusChart=visualStatus(rows)
 const marginChart=audience==="client"?"":visualBars(rows,row=>row.margin.metrics?.percent??row.margin.metrics?.margin_pct,"Margin by project",value=>num(value,1)+"%")
 const performanceChart=audience==="client"?"":visualBars(rows,row=>row.evm.metrics?.spi,"Schedule performance · SPI",value=>num(value,2))
 const tickets=categoryRecords(rows,"tickets"),risks=categoryRecords(rows,"risks")
 const taskChart=visualStatusCounts(tickets,["Completed","Blocked","Open"],"status")
 const riskSummary=riskChart(rows),workload=workloadChart(rows)
 const summaryCards='<div class="viz-kpis">'+metrics.map(([name,value])=>'<div class="viz-kpi"><span>'+esc(name)+'</span><strong>'+esc(value)+'</strong></div>').join("")+'</div>'
 const statement='<div class="statement-head"><div><h2>'+esc(headline)+'</h2><p>'+esc(ui.scope===portfolio?"Portfolio":title(ui.scope))+" · "+esc(data.margin.month)+" · "+esc(visualAudiences[audience]||audience)+'</p></div><div class="statement-mark">'+icon("chart")+'<span>Period close<br><b>'+esc(data.margin.context.cutoff)+'</b></span></div></div>'
 const dashboard='<section class="card visual-dashboard">'+statement+summaryCards+
  '<div class="viz-grid">'+card("Project health distribution",statusChart)+card("Delivery progress by project",progressChart)+
  (audience!=="client"?card("Task status",taskChart)+card("Resource workload",workload)+card("Active risks by severity",riskSummary):"")+
  (marginChart?card("Margin by project",marginChart):"")+(performanceChart?card("Schedule performance · SPI",performanceChart):"")+'</div>'+
  (audience==="client"?'<div class="viz-note">Client view · commercial and internal cost metrics are not included.</div>':"")+
  '</section>'
 return dashboard
}
function visualisationError(){
 const incomplete=ids().map(id=>({id,gaps:evidenceGaps(id)})).filter(item=>item.gaps.length)
 const rows=incomplete.map(item=>'<div class="evidence-gap"><div><strong>'+esc(title(item.id))+'</strong><small>'+esc(item.id)+'</small></div><ul>'+item.gaps.map(gap=>'<li>'+esc(gap.kind==="comprehensive"?gap.field:(types[gap.kind]+" · "+(fields[gap.field]||label(gap.field))))+' · '+esc(label(gap.reason))+'</li>').join("")+'</ul>'+btn("view","Collect required evidence",{tab:"requests",scope:item.id,kind:item.gaps[0]?.kind||"margin"},"primary","inbox")+'</div>').join("")
 return card("Cannot generate visualisation",'<div class="viz-error"><strong>Required evidence is incomplete or needs PM review.</strong><p>Collect and validate the missing information, then generate this statement again.</p></div>'+rows,"","Coverage check · "+data.margin.month)
}

function statementPanel(){
 const form='<div class="statement-controls"><label>Audience'+pick("Audience",Object.entries(visualAudiences),ui.statementAudience||"bom")+'</label>'+
  btn("generateVisualisation","Generate visualisation",{},"","chart")+'</div>'
 return card("Performance Statement",form,"","Uses the selected project and reporting period")+
  (ui.generated?(ids().some(id=>evidenceGaps(id).length)?visualisationError():visualDashboard()):"")
}
