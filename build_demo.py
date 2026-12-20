"""Build a self-contained demonstration from a newly seeded, isolated workspace."""
import base64
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from fastapi.encoders import jsonable_encoder
from app import dashboard as d
from app.storage import ROOT, read_json

WEB = ROOT / "app/web"
DEST = ROOT / "demo/FPT_PMO_Final_Prototype.html"


def export():
    with TemporaryDirectory() as folder:
        endpoints = {r.path:r.endpoint for r in d.create_app(Path(folder)).routes if hasattr(r,"endpoint")}
        calendar = endpoints["/api/periods"]()
        periods = {}
        for key in d.periods.IDS:
            w = jsonable_encoder(endpoints["/api/workspace"](key))
            w.pop("diagnostics")
            for k in ("margin","evm","comprehensive"):
                w[k].update(token="file",revision=key+"-0",audit=[])
                if k=="comprehensive":
                    w[k]["summary"]={}
            for x in w["extra"].values():
                x.update(revision=key+"-0",audit=[])
            w["views"] = {p:{c:endpoints["/api/projects/{project}/{category}"](p,c,key)
                             for c in d.project_data.CATEGORIES} for p in w["overview"]}
            w["specs"] = {}
            for k in ("margin","evm"):
                w["specs"][k] = {}
                messages = d.replies(k,dict(read_json("fixtures/portfolio.json"),period=key))
                for pid,p in w[k]["summary"]["projects"].items():
                    for review in p["advice"].values():
                        review["method"] = "Browser simulation · deterministic fixture rules"
                    for recipient,fields in p["proposed_requests"].items():
                        def step(action, **kwargs):
                            rev = endpoints["/api/state"](k,key)["revision"]
                            return endpoints["/api/action"](d.Command(action=action,scope=pid,
                                period=key,revision=rev,report_type=k,**kwargs))["data"]
                        draft = step("draft", field=fields[0])
                        req = next(r for r in draft["requests"] if r["project"]==pid and r["recipient"]==recipient)
                        step("approve",version=req["version"])
                        sent = step("send",version=req["version"])
                        options=[]
                        for option in sent["available"]:
                            if option["project"]!=pid:
                                continue
                            msg=messages[option["key"]]
                            try:
                                items = d.collection.extract_reply(msg,req)
                                issue = None
                            except ValueError as exc:
                                items,issue=[],str(exc)
                            # Compile advice only for validated fixture replies, in the isolated build DB.
                            advice = {}
                            if items and not issue and "conflict" in p["gaps"].values():
                                received = step("reply", ref=option["key"], version=req["version"])
                                advice = received["summary"]["projects"][pid]["advice"]
                                for review in advice.values():
                                    review["received"] = None
                            options.append(dict(option=option,message=msg,items=items,issue=issue,advice=advice))
                        w["specs"][k][pid] = dict(body=req["body"],recipient=recipient,fields=fields,
                                                 channel=req["channel"],options=options)
            periods[key]=w
        return jsonable_encoder(dict(followups=d.planner.FOLLOWUPS,calendar=calendar,periods=periods,
            templates={k:read_json("templates/"+k+".json") for k in ("margin","evm","comprehensive")},
            examples=read_json("fixtures/supplementary.json")))


def build():
    payload = json.dumps(export(),ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    html=(WEB/"index.html").read_text(encoding="utf8")
    logo=base64.b64encode((WEB/"mark.svg").read_bytes()).decode()
    html=html.replace("/mark.svg","data:image/svg+xml;base64,"+logo)
    css=(WEB/"app.css").read_text(encoding="utf8")
    css += """
#standalone{background:#fff1cd;color:#513800;font-size:12px;text-align:center;padding:4px;height:28px}
#shell{height:calc(100dvh - var(--top) - 28px)}
@media(min-width:721px){#assistant{top:calc(var(--top) + 38px)}}
@media(max-width:900px){.mobile-nav nav{top:calc(var(--top) + 28px)}}
@media(max-width:550px){#standalone{font-size:10px;line-height:12px;padding:2px}}
"""
    html=html.replace('<link rel="stylesheet" href="/app.css">',"<style>"+css+"</style>")
    html=html.replace("<body>",'<body><div id="standalone">Standalone browser demonstration — synthetic data and simulated backend.</div>')
    files=re.findall(r'<script src="/(.*?)" defer></script>',html)
    html=re.sub(r'<script src="/.*?" defer></script>',"",html)
    scripts=["const demoSeed="+payload]
    for name in files:
        js=(WEB/name).read_text(encoding="utf8")
        if name=="base.js":
            js=js.split("async function api(")[0]
            js=re.sub(r"const reportURL=.*","const reportURL=simURL",js)
            scripts.append((ROOT/"standalone.js").read_text(encoding="utf8"))
        if name=="assistant.js":
            js=js.split("function assistantTools()")[0]
            js=js.replace("Tools & image","Demo limits").replace("Local · deterministic","Browser simulation")
        if name=="app.js":
            js=js.replace("workspace11","demo13ui").replace("Earlier databases stay archived locally.","This clears all simulated periods in this tab.")
            js=js.replace("Deterministic demo","Browser simulation").replace('sessionStorage.getItem','demoStore.getItem').replace('sessionStorage.setItem','demoStore.setItem')
            js=js.replace('case "screen":return screenUpload()','case "screen":return assistantTools()')
        scripts.append(js)
    html=html.replace("</body>","".join("<script>\n"+s+"\n</script>" for s in scripts)+"</body>")
    DEST.parent.mkdir(exist_ok=True)
    DEST.write_text(html,encoding="utf8")
    print(DEST,DEST.stat().st_size)


if __name__=="__main__":
    build()
