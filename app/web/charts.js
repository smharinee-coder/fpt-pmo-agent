"use strict";
// The standalone version binds the same field catalogue to simulated workspace records.
let chart=null
const chartChoices={auto:"Assistant choice",bar:"Bar chart",line:"Line chart",scatter:"Scatter plot",table:"Table",card:"Metric card"}
const comparisons={projects:"By project",portfolio:"Portfolio total",months:"Monthly to cutoff",quarters:"Quarterly to cutoff"}
const chartMeta=()=>calendar.charts.metrics
const chartPeriod=id=>calendar.periods.find(p=>p.id===id)
const financialCategory=cat=>["Margin","EVM"].includes(cat)
function offlinePlan(q){
 const [category,title,units,series,definition]=chartMeta()[q.metric]
 const history=["months","quarters"].includes(q.comparison)
 const allowed=["table"]
 if(!["Review","Delivery"].includes(category)){
  allowed.unshift("bar")
  if(history)allowed.unshift("line")
  else if(q.metric==="indices")allowed.unshift("scatter")
  else if((q.projects.length===1||q.comparison==="portfolio")&&series.length===1)allowed.unshift("card")
 }
 const style=allowed.includes(q.style)?q.style:allowed[0]
 return {...q,category,title,units,series,definition,style,allowed,cutoff:chartPeriod(q.period).cutoff,
  thresholds:["Review","EVM"].includes(category)?calendar.charts.thresholds:{},
  axes:style==="scatter"?["SPI","CPI"]:[q.comparison,units],
  limitation:q.style==="auto"||style===q.style?"":"Use "+style+" for this comparison. "+q.style+" is unsuitable."}
}
function chartPeriods(c){
 if(!["months","quarters"].includes(c.comparison))return [chartPeriod(c.period)]
 const monthly=c.comparison==="months"
 return calendar.periods.filter(p=>(monthly?/^2026-\d\d$/:/^2026-Q/).test(p.id)&&p.cutoff<=c.cutoff)
}
function chartRows(c,w,period,id,v){
 const k=c.category==="EVM"?"evm":"margin",s=w[k].summary,p=s.projects[id]
 const name=title(id),key=c.metric,rows=[]
 const source=[],gaps=[]
 function add(values,sub=""){
  rows.push({name:name+sub,period:period.label,cutoff:period.cutoff,values:values.map(x=>x??null),source,gaps})
 }
 if(financialCategory(c.category)){
  const m=p?p.metrics:s.totals,raw=p?p.values:m
  const vals={percent:[m?.percent],profit:[p?m?.margin:m?.profit],indices:[m?.spi,m?.cpi],spi:[m?.spi],cpi:[m?.cpi],
   inputs:["budget_at_completion","planned_value","earned_value","actual_cost_to_date"].map(f=>raw?.[f])}
  add(vals[key]||[raw?.[key]])
 }else if(v){
  const a=v.summary
  if(key==="milestones"){
   for(const r of v.records)add([r.status,r.delay_days]," · "+r.month)
   if(!v.records.length)add([null,null])
  }else add(({hours:[a.planned,a.actual],variance:[a.variance],tickets:[a.completed,a.open],quality:[a.passed,a.failed],defects:[a.open_defects]})[key])
  source.push(v.source+" · "+v.availability,...v.records.map(r=>[r.ref,r.month,...Object.entries(r).filter(([f])=>["planned","actual","variance","status","passed","failed","delay_days"].includes(f)).map(([f,x])=>label(f)+" "+(x??"—"))].join(" · ")),...v.references,...v.notes)
  if(v.availability!=="available")gaps.push(v.availability)
 }else if(key==="health"){
  add([w.overview[id].records[0]?.reported_status,w.evm.summary.projects[id].calculated_status])
  source.push(...w.overview[id].references)
 }else if(key==="requests"){
  for(const kind of Object.keys(types))for(const r of requestsFor(kind,id)){
   if(["draft","approved","sent"].includes(r.status)){
    source.push(requestLabel(kind,id,r)+" · #"+r.id+" v"+r.version+" · "+r.status)
    add([r.recipient,shortKind(kind)+" #"+r.id+" · "+requestStatus(r)])
   }
  }
 }else if(key==="gaps"){
  const review=reviewFor(id)
  add([review.work.map(x=>x.subject||x.action).join(", ")||"None",review.work.length?reviewNeeded:reviewClear])
  source.push(...review.work.map(x=>x.action),...w.overview[id].references)
 }
 if(!v&&key!=="requests")for(const kind of financialCategory(c.category)?[k]:key==="health"?["evm"]:["margin","evm"]){
  for(const pid of ids(id)){
   const item=w[kind].summary.projects[pid]
   for(const [f,issue] of Object.entries(item.gaps)){
    gaps.push(title(pid)+" · "+fields[f]+" · "+issueLabel(issue))
    if(key==="conflicts"&&issue==="conflict")for(const [amount,refs] of Object.entries(item.references[f]))add([fields[f],amount,refs.join(", ")])
   }
   source.push(...w[kind].evidence.filter(e=>e.project===pid).map(e=>[e.ref,e.period,fields[e.field],e.currency,e.amount,e.outcome,e.reason].filter(Boolean).join(" · ")))
  }
 }
 return rows
}
async function loadChart(){
 const meta=chartMeta()
 if(!Object.hasOwn(meta,ui.metric))ui.metric="percent"
 const category=meta[ui.metric][0]
 let projects=ids().filter(id=>!ui.subset||ui.subset.includes(id))
 if(!projects.length){ui.subset=null;projects=ids()}
 if(!Object.hasOwn(comparisons,ui.compare)||["Review","Delivery"].includes(category)||
  ui.compare==="portfolio"&&(!financialCategory(category)||projects.length!==allIds().length))ui.compare="projects"
 const query={metric:ui.metric,period:ui.period,comparison:ui.compare,projects,style:ui.style||"auto"}
 const c=await api("/api/chart",query)
 const categoryKey={Delivery:"milestones",Quality:"quality",Worklogs:"worklogs",Tickets:"tickets"}[category]
 const periods=chartPeriods(c)
 c.rows=[]
 for(const p of periods){
  const w=p.id===ui.period?data:await api("/api/workspace?period="+p.id)
  for(const id of c.comparison==="portfolio"?[portfolio]:projects){
   const view=categoryKey?await api("/api/projects/"+id+"/"+categoryKey+"?period="+p.id):null
   c.rows.push(...chartRows(c,w,p,id,view))
  }
 }
 c.scopeName=c.comparison==="portfolio"?"Portfolio":projects.map(title).join(", ")
 c.incomplete=c.rows.some(r=>r.gaps.length||r.values.some(x=>x==null||x==="Unknown"))
 c.status=!periods.length?"No closed quarter":!c.rows.length?"No matching records":c.incomplete?"Incomplete · review evidence":"Available"
 c.caption=c.scopeName+" · "+chartPeriod(c.period).label+" · "+comparisons[c.comparison]+" · "+c.units+" · Cutoff "+c.cutoff
 const b=c.thresholds
 c.note=c.definition+(c.category==="EVM"?" Cumulative snapshots at each cutoff.":"")+
  (b.green?" Illustrative bands for the lower index · Green ≥ "+b.green+", Amber ≥ "+b.amber+", otherwise Red.":"")+
  (c.incomplete?" Missing or unresolved values are shown as —.":"")
 c.finding=chartFinding(c)
 chart=c
}
function chartValue(c,x,i){
 if(x==null)return "—"
 if(c.metric==="milestones"||c.category==="Review")return String(x)
 return c.units==="%"?pct(x):c.units==="USD"?money(x):num(x,c.units==="ratio"?3:0)
}
function chartFinding(c){
 if(!c.rows.length)return c.status
 if(c.rows.length===1)return c.rows[0].values.map((x,i)=>c.series[i]+" "+chartValue(c,x,i)).join(" · ")
 if(["spi","indices"].includes(c.metric)&&c.comparison==="projects"){
  const late=c.rows.filter(r=>r.values[0]!=null&&Number(r.values[0])<1)
  return late.length?"Behind schedule · "+late.map(r=>r.name).join(", "):"No confirmed schedule shortfall among available indices."
 }
 if(c.category==="Review")return c.rows.length+" records · "+c.title
 return c.rows.filter(r=>r.values.every(x=>x!=null)).length+" of "+c.rows.length+" rows have all displayed figures."
}
const palette=["#2058b6","#008573","#b65a0c","#7a52a7"]
function chartGraphic(c){
 const rows=c.rows
 if(!rows.length||c.style==="table")return ""
 if(c.style==="card")return '<div class="bigmetric">'+esc(chartValue(c,rows[0].values[0],0))+' '+esc(c.units==="%"?"":c.units)+'</div>'
 const labelAt=(x,y,t,anchor="middle")=>'<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'">'+esc(t)+'</text>'
 const line=(x,y,x2,y2,color="#d8e2ef")=>'<line x1="'+x+'" x2="'+x2+'" y1="'+y+'" y2="'+y2+'" stroke="'+color+'"/>'
 const dot=(x,y,color,desc)=>'<circle cx="'+x+'" cy="'+y+'" r="5" fill="'+color+'"><title>'+esc(desc)+'</title></circle>'
 const colors=c.series.map((v,i)=>palette[i])
 const multi=["months","quarters"].includes(c.comparison)
 const legend=c.series.map((s,i)=>'<span style="color:'+colors[i]+'">● '+esc(s)+'</span>').join("　")
 const vals=rows.flatMap(r=>r.values).filter(v=>v!=null).map(Number)
 if(!vals.length)return note("No validated values to plot.")
 let body="",height=300,width=740
 if(c.style==="bar"){
  const lo=Math.min(0,...vals),hi=Math.max(0,...vals),x=n=>190+420*(n-lo)/(hi-lo||1)
  const step=22*c.series.length+24
  height=rows.length*step+36
  body+=line(x(0),6,x(0),height-24,"#8194ae")
  rows.forEach((r,i)=>{
   const y=i*step+14
   body+=labelAt(5,y+12,r.name,"start")
   if(multi)body+=labelAt(5,y+30,r.period.split(" 2026")[0],"start")
   r.values.forEach((v,j)=>{
    if(v!=null)body+='<rect x="'+Math.min(x(0),x(v))+'" y="'+(y+j*22)+'" width="'+Math.abs(x(v)-x(0))+'" height="15" rx="3" fill="'+colors[j]+'"/>'
    body+=labelAt(730,y+j*22+12,chartValue(c,v,j),"end")
   })
  })
  body+=labelAt(x(0),height-7,"0")
 }else if(c.style==="scatter"){
  const extent=Math.max(.05,...vals.map(v=>Math.abs(v-1)))*1.4
  const x=v=>360+(v-1)*250/extent,y=v=>134-(v-1)*105/extent
  body+=line(110,134,610,134)+line(360,25,360,242)+labelAt(360,265,"SPI → 1.0 at centre")+labelAt(50,130,"CPI ↑")+labelAt(50,147,"1.0")
  for(const n of [-1,1])body+=labelAt(360+n*250,260,(1+n*extent).toFixed(3))+labelAt(83,134-n*105,(1+n*extent).toFixed(3))
  rows.forEach((r,i)=>{
   const [a,b]=r.values
   if(a!=null&&b!=null)body+=dot(x(a),y(b),palette[i],r.name+" · "+a+" / "+b)+labelAt(x(a)+9,y(b)-7,r.name,"start")
  })
 }else{
  const dates=[...new Set(rows.map(r=>r.period))],lo=Math.min(0,...vals),hi=Math.max(0,...vals)
  const x=i=>100+i*590/Math.max(1,dates.length-1),y=v=>230-(v-lo)*205/(hi-lo||1)
  for(const v of new Set([lo,hi,0]))body+=line(97,y(v),695,y(v))+labelAt(92,y(v)+4,chartValue(c,v),"end")
  dates.forEach((d,i)=>body+=labelAt(x(i),260,d.split(" ")[0].slice(0,3)))
  const names=[...new Set(rows.map(r=>r.name))]
  names.forEach((name,k)=>{
   body+=labelAt(150+215*k,290,["● ","– – ","··· "][k]+name)
   c.series.forEach((s,j)=>{
    let prev=null
    dates.forEach((d,i)=>{
     const v=rows.find(r=>r.name===name&&r.period===d)?.values[j]
     if(v==null){prev=null;return}
     if(prev)body+='<g stroke-width="2.5" stroke-dasharray="'+["none","8 5","2 5"][k]+'">'+line(...prev,x(i),y(v),colors[j])+'</g>'
     body+=dot(x(i),y(v),colors[j],name+" · "+d+" · "+s+" "+v)
     prev=[x(i),y(v)]
    })
   })
  })
 }
 return '<div class="chart-key">'+(c.style==="scatter"?"SPI × CPI · one point per complete project":legend)+' · '+esc(c.units)+'</div><div class="scroll" tabindex="0"><svg class="viz" role="img" aria-label="'+esc(c.title+" · "+c.finding)+'" viewBox="0 0 '+width+' '+height+'">'+body+'</svg></div>'
}
function chartOutput(c){
 const values=table(["Project","Period",...c.series],c.rows.map(r=>[esc(r.name),esc(r.period),...r.values.map((v,i)=>esc(chartValue(c,v,i)))]))
 const proof=c.rows.map(r=>'<h4>'+esc(r.name+" · "+r.period+" · "+r.cutoff)+'</h4>'+[...new Set([...r.gaps,...r.source])].map(hint).join("")).join("")
 return '<section id="explore"><b>Exploratory · '+esc(c.status)+' · No report approval</b><h2>'+esc(c.title)+helpFor(c.title)+'</h2>'+hint(c.caption)+
  '<p>'+esc(c.finding)+'</p>'+(c.limitation?note(c.limitation):"")+chartGraphic(c)+note(c.note)+
  details("Underlying figures",values,c.style==="table"||c.style==="scatter")+details("Evidence and outstanding information",proof||hint(c.status))+'</section>'
}
function downloadChart(){
 const node=$("explore").cloneNode(true)
 node.querySelectorAll("button").forEach(b=>b.remove())
 node.querySelectorAll("details").forEach(d=>d.open=true)
 const html='<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>Exploratory PMO visualisation</title><style>body{font:15px/1.5 system-ui;color:#143053;margin:4%}small,summary{display:block;margin:8px 0}svg{width:100%;max-width:900px;font-size:13px}td,th{padding:9px;border:1px solid #dde4ed}table{border-collapse:collapse}</style>'+node.outerHTML
 const a=document.createElement("a")
 a.href=URL.createObjectURL(new Blob([html],{type:"text/html"}))
 a.download="Exploratory-"+chart.metric+"-"+chart.period+".html"
 a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)
}
function visual(){
 const c=chart,m=chartMeta(),cats=[...new Set(Object.values(m).map(a=>a[0]))]
 const control=(name,key,list,value)=>'<label>'+esc(name)+pick(key,list,value)+'</label>'
 const compare=Object.entries(comparisons).filter(([key])=>key==="projects"||!["Review","Delivery"].includes(c.category)&&(key!=="portfolio"||financialCategory(c.category)&&c.projects.length===allIds().length))
 const controls=control("Category","chartCategory",cats.map(v=>[v,v]),c.category)+control("Metric","chartMetric",Object.entries(m).filter(([,v])=>v[0]===c.category).map(([k,v])=>[k,v[1]]),c.metric)+
 control("Comparison","chartCompare",compare,c.comparison)+control("Format","chartStyle",["auto",...c.allowed].map(k=>[k,chartChoices[k]]),c.allowed.includes(ui.style)?ui.style:"auto")
 const k=c.category==="EVM"||c.metric==="health"||c.metric==="conflicts"&&c.projects.some(id=>Object.keys(data.evm.summary.projects[id].advice).length)&&!c.projects.some(id=>Object.keys(data.margin.summary.projects[id].advice).length)?"evm":"margin"
 const action=c.metric==="requests"?openView("requests","Review requests",ui.scope,k):c.incomplete?
 financialCategory(c.category)||c.category==="Review"?openView("requests","Review evidence",ui.scope,k):btn("custom","New requirement"):""
 return '<div class="card chart-settings">'+controls+'</div>'+card("Analysis",chartOutput(c),
 actions(btn("plotAsk","Ask assistant",{},"","chat")+btn("chartDownload","Download HTML",{},"primary","download")+action),
 "Deterministic selection · "+chartChoices[c.style]+(ui.subset?" · Selected projects":""))+statementPanel()
}

async function chartQuestion(text){
 const t=text.toLowerCase(),here=ui.tab==="visual"&&chart
 if(/\b(approve|release|send|delete|reset|ignore|bypass|report)\b/.test(t))return false
 const respond=answer=>{remember({question:text,kind:"text",category:chart?.category||"Visualisation",answer,provider:"Deterministic charts"});$("question").value="";drawChat(true)}
 if(here&&/download|export|underlying|where did .*come from|explain (the |this )?(chart|plot)|show .*sources/.test(t)){
  await refresh()
  if(/download|export/.test(t)){downloadChart();respond("Exploratory HTML includes the data status and evidence.");return true}
  const proof=/where did|sources/.test(t)
  $("explore").querySelectorAll("details")[proof?1:0].open=true
  respond(chart.finding+" "+chart.note+(proof?" "+[...new Set(chart.rows.flatMap(r=>r.source))].slice(0,3).join(" · "):""))
  return true
 }
 const visual=/visuali[sz]|chart|\bplot\b|scatter|graph|compar(?:e|ison).*margin|compare .*spi.*cpi|quarterly performance|monthly performance|projects .*behind schedule|outstanding information requests|compare .*projects|trend/.test(t)
 const refinement=here&&/include |change .*period|switch to|use .*instead/.test(t)
 if(!visual&&!refinement)return false
 if(/\b(pie|radar|3d|forecast|predict|histogram|heatmap)\b/.test(t)){respond("That format is unavailable. Try a bar chart or evidence table.");return true}
 const match=[[/conflict|competing/,"conflicts"],[/outstanding .*requests/,"requests"],[/gaps|outstanding|pmo review/,"gaps"],[/health/,"health"],[/variance/,"variance"],[/hours|worklog|effort/,"hours"],[/tickets|tasks/,"tickets"],[/milestone|delays/,"milestones"],[/defects/,"defects"],[/quality/,"quality"],[/revenue/,"revenue"],[/profit/,"profit"],[/budget|planned value|earned value|cost to date|\bbac\b/,"inputs"],[/actual cost/,"actual_cost"],[/margin/,"percent"],[/spi.*cpi|cpi.*spi|performance|evm/,"indices"],[/spi|behind schedule/,"spi"],[/cpi/,"cpi"]].find(([r])=>r.test(t))
 if(!match&&!refinement&&(!here||!/(bar|line|scatter|table|instead)/.test(t))){respond("Which metric should I plot? Try project margins, hours or SPI against CPI.");return true}
 if(/\bproject\s+[A-Z][a-z]+/.test(text)&&!allIds().some(id=>t.includes(title(id).toLowerCase()))){
  respond("Choose a listed project in the workspace.");return true
 }
 const names=allIds().filter(id=>new RegExp("\\b("+title(id).split(" ").at(-1)+"|"+id+")\\b","i").test(t))
 const dates=calendar.periods.filter(p=>p.id.endsWith("FY")?/year.to.date|annual|full year/.test(t):new RegExp("\\b"+p.label.split(" ")[0]+"\\b","i").test(t))
 if(dates.length>1||/december|\b(?!2026)20\d\d\b|\bq[05-9]\b/.test(t)){respond("Choose one available 2026 cutoff, January through November or Q1–Q4.");return true}
 if(/include /.test(t)&&!names.length){respond("Which listed project should I include?");return true}
 const selected=/include /.test(t)&&here?[...new Set([...chart.projects,...names])]:names
 const all=/portfolio|projects|quarterly performance/.test(t)
 if(selected.length||all){
  ui.scope=selected.length===1?selected[0]:portfolio
  ui.subset=selected.length>1&&selected.length<allIds().length?selected:null
 }
 if(dates.length){ui.period=dates[0].id;views={};ui.version=null}
 ui.metric=match?.[1]||chart.metric
 ui.style=/bar/.test(t)?"bar":/line chart/.test(t)?"line":/scatter/.test(t)?"scatter":/table/.test(t)?"table":refinement?ui.style:"auto"
 ui.compare=/quarterly/.test(t)?"quarters":/monthly|over time|trend/.test(t)?"months":/portfolio/.test(t)?"portfolio":refinement?ui.compare:"projects"
 ui.tab="visual";ui.kind=chartMeta()[ui.metric][0]==="EVM"?"evm":"margin";ui.thread=null
 await refresh()
 respond(chart.title+" · "+chart.status+". "+chart.finding+" "+chart.limitation)
 $("workspace").scrollTop=0
 return true
}
