"use strict";
const $ = id => document.getElementById(id);
const esc = value => String(value ?? "").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const paths={
 spark:"M10 3l2.5 7L20 13l-7.5 2.5L10 23l-2.5-7.5L1 13l6.5-3zM19 1v6m-3-3h6",
 reset:"M3 11a9 9 0 1 1 3 8M3 4v7h7",arrow:"M4 12h16m-6-6 6 6-6 6",
 right:"M9 5l7 7-7 7",send:"M12 20V4m-7 7 7-7 7 7",
 report:"M5 2h10l4 4v16H5zM14 2v6h5M9 17v-2m3 2v-6m3 6v-4",
 chart:"M3 20h18M6 16V9m6 7V4m6 12v-5",cash:"M2 5h20v14H2zM9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0M5 12h.1M19 12h.1",
 cost:"M3 6h17v15H3zM3 6l14-4v4M21 11h-6v5h6z",
 profit:"M3 17l6-6 4 4 8-9M14 6h7v7",percent:"M5 19L19 5M4 7a3 3 0 1 0 6 0 3 3 0 1 0-6 0M14 17a3 3 0 1 0 6 0 3 3 0 1 0-6 0",
 evidence:"M2 6V4h8l2 3h10v13H2V6zM2 10h20",request:"M3 4l19 8-19 8 3-8-3-8zm3 8h16",
 inbox:"M2 14l4-10h12l4 10v6H2zM2 14h6l2 3h4l2-3h6",
 time:"M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M12 7v5l4 2",activity:"M2 12h5l3-9 4 18 3-9h5",
 download:"M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5", date:"M3 5h18v16H3zM7 3v4m10-4v4M3 10h18",
 check:"M4 12l5 5L20 6",edit:"M4 16L17 3l4 4L8 20l-5 1zM14 6l4 4", plus:"M12 5v14M5 12h14"
};
const icon = name => name ? '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round"><path d="'+paths[name]+'"/></svg>' : '';
const btn=(act,label,props={},cls="",symbol="")=>'<button type="button" class="'+cls+'" data-act="'+act+'" data-props="'+esc(JSON.stringify(props))+'">'+icon(symbol)+esc(label)+'</button>';
const label=x=>String(x).replaceAll("_"," ").replace(/^./,a=>a.toUpperCase());
const pick=(id,options,value)=>'<select id="'+id+'" aria-label="'+id+'">'+options.map(([k,v])=>'<option value="'+esc(k)+'" '+(String(k)===String(value)?"selected":"")+'>'+esc(v)+'</option>').join("")+'</select>';
const empty=(title,description,extra="")=>'<div class="empty"><h3>'+esc(title)+'</h3>'+esc(description)+'<br>'+extra+'</div>';
const card=(title,inside,tools="",subtitle="")=>'<section class="card"><div class="title"><div><h2>'+esc(title)+'</h2>'+(subtitle?'<p>'+esc(subtitle)+'</p>':'')+'</div><div class="actions">'+tools+'</div></div>'+inside+'</section>';
const content=x=>'<div class="content">'+x+'</div>';
const actions=x=>'<div class="actions">'+x+'</div>';
Object.assign(paths,{
 grid:"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
 menu:"M3 6h18M3 12h18M3 18h18",list:"M9 5h12M9 12h12M9 19h12M3 5h1M3 12h1M3 19h1",
 flag:"M5 22V3h14l-3 5 3 5H5",users:"M4 21v-2a6 6 0 0 1 12 0v2M10 11a4 4 0 1 1 0-8 4 4 0 0 1 0 8M17 4q6 4 0 7M18 14q4 2 3 7",
 shield:"M12 2l8 3v7q0 6-8 10-8-4-8-10V5zM8 11l3 3 5-5",warn:"M12 3L2 21h20zM12 10v4m0 3v.2",
 tree:"M9 2h6v6H9zM2 16h6v6H2zM16 16h6v6h-6zM12 8v4M5 16v-4h14v4",
 plug:"M7 3v5m10-5v5M5 8h14v3a7 7 0 0 1-14 0zM12 18v4",search:"M17 17l5 5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0",
 bell:"M4 17l2-4V9a6 6 0 1 1 12 0v4l2 4zM10 21h4M12 3V2",chat:"M3 4h18v13H9l-6 4zM7 9h10M7 13h6",
 close:"M6 6l12 12M18 6L6 18",expand:"M14 3h7v7M21 3l-7 7M10 21H3v-7M3 21l7-7",minus:"M4 12h16",back:"M20 12H4m7 7-7-7 7-7"
})
const tabs={
 overview:["Project Overview","grid"],tickets:["Issues and Tickets","list"],milestones:["Delivery and Milestones","flag"],
 daily:["Daily and Weekly Reports","date"],worklogs:["Worklogs and Resources","time"],quality:["Quality Control","shield"],
 financial:["Financial Information","chart"],risks:["Risks and Issues","warn"],documents:["Supporting Documents","evidence"],
 org:["Organisation Chart","tree"],requests:["Information Requests","inbox"],reports:["Management Reports","report"],
 audit:["Audit History","activity"],diagnostics:["Agent Connections and Diagnostics","plug"]
}
const types={margin:"Margin",evm:"Earned Value Management",comprehensive:"Comprehensive"}
const fields={revenue:"Revenue",actual_cost:"Actual cost",earned_value:"Earned value",planned_value:"Planned value",budget_at_completion:"Budget at completion",actual_cost_to_date:"Actual cost to date"}
const portfolio="portfolio"
const ui={scope:portfolio,tab:"overview",kind:"margin",period:null,version:null,audience:"pmo",cadence:"daily",open:false}
let data,calendar,views={},busy=false,conversation=[],errors=[],timer,search="",filters={}
const statusColor=x=>/^(green|resolved|ready|accepted|approved|released|completed|available|closed|active)$/i.test(x)?"good":/^(red|high|conflict|blocked|rejected|overdue|excluded|absent_from_inspected_sources)/i.test(x)?"bad":/amber|missing|stale|awaiting|incomplete|not_yet|pending|clarification|partial|incorrect|unauthorised/i.test(x)?"warn":""
const tag=(x,cls=statusColor(x))=>'<span class="tag '+cls+'">'+esc(label(x))+'</span>'
const num=(x,d=0)=>x==null?"—":Number(x).toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d})
const money=x=>num(x,2), pct=x=>x==null?"—":num(x,2)+"%"
const signed=x=>x==null?"—":(x>0?"+":"")+num(x)
const allIds=()=>Object.keys(data.overview)
const ids=(scope=ui.scope)=>scope===portfolio?allIds():[scope]
const title=id=>id===portfolio?"Portfolio":data.margin.summary.projects[id]?.name||id
const person=id=>data.margin.people[id]||id||"Unassigned"
const projectButton=id=>btn("project",title(id),{id},"link")
const scopeKey=(kind,id)=>kind==="margin"?id:kind+":"+id
const openView=(tab,text,scope=ui.scope,kind=ui.kind,cls="link",version=null)=>btn("view",text,{tab,scope,kind,version},cls,"right")
const join=items=>items.filter(Boolean).join("")
const hint=x=>'<small>'+esc(x)+'</small>'
const note=x=>'<p class="note">'+esc(x)+'</p>'
const refList=refs=>refs?.length?'<details><summary>Sources ('+refs.length+')</summary>'+refs.map(hint).join("")+'</details>':""
const details=(text,body,open=false)=>'<details '+(open?"open":"")+'><summary>'+esc(text)+'</summary>'+body+'</details>'
const table=(columns,rows,cls="")=>rows.length?'<div class="scroll" tabindex="0"><table class="'+cls+'"><thead><tr>'+columns.map(c=>'<th scope="col">'+esc(c)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(cell=>'<td>'+cell+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>':empty("No matching records","Check the selected period or filters.")
const segment=(entries,active,act)=>'<div class="segment">'+Object.entries(entries).map(([id,name])=>btn(act,name,{id},id===active?"chosen":"")).join("")+'</div>'
const strip=items=>'<div class="strip">'+items.map(([k,v])=>'<div>'+hint(k)+'<strong>'+esc(v)+'</strong></div>').join("")+'</div>'
const fieldCount=(kind,scope=ui.scope)=>{
 const state=data[kind], p=state.summary.projects[scope]
 return (p?Object.keys(p.values).length+"/"+state.required_fields.length:state.summary.resolved+"/"+state.summary.required)+" fields"
}
const reportURL=(kind,id,v,fmt,download=false)=>"/api/report/"+encodeURIComponent(scopeKey(kind,id))+"/"+v+"?"+new URLSearchParams({run:data.margin.token,period:ui.period,audience:ui.audience,format:fmt,download})
function notice(message,error=false){
 clearTimeout(timer);$("toast").textContent=message;$("toast").className=error?"error":"";$("toast").hidden=false
 timer=setTimeout(()=>$("toast").hidden=true,error?7000:3100)
}
async function api(url,body){
 const r=await fetch(url,body?{method:"POST",headers:{"Content-Type":"application/json","X-PMO":"local"},body:JSON.stringify(body)}:{})
 const result=await r.json()
 if(!r.ok)throw Error(Array.isArray(result.detail)?result.detail.map(x=>x.msg).join(", "):result.detail||"Unable to load data")
 return result
}
