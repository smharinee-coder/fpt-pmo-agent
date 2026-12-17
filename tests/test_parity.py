"""Use real route functions on temporary SQLite runs and the same commands on file://."""
from decimal import Decimal

import pytest
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder

from app import dashboard as d, evm, reports
from test_standalone import file_page


@pytest.fixture
def routes(tmp_path):
    return {r.path:r.endpoint for r in d.create_app(tmp_path).routes if hasattr(r,"endpoint")}


def compare_totals(backend, simulated, kind):
    if not backend:
        assert not simulated
        return
    keys = ("spi","cpi","eac","vac","status") if kind=="evm" else ("revenue","actual_cost","profit","percent")
    for key in keys:
        if key=="status" or backend[key] is None:
            assert backend[key]==simulated[key]
        else:
            assert Decimal(str(backend[key]))==Decimal(simulated[key]), (key,backend,simulated)


def test_all_contexts(routes,file_page):
    for period in d.periods.IDS:
        w = jsonable_encoder(routes["/api/workspace"](period))
        browser = file_page.evaluate("p=>{const w=loadPeriod(p);return [w.margin.context,w.margin.summary,w.evm.summary]}",period)
        assert w["margin"]["context"]==browser[0]
        for k,b in zip(("margin","evm"),browser[1:]):
            assert w[k]["summary"]["resolved"]==b["resolved"]
            compare_totals(w[k]["summary"]["totals"],b["totals"],k)
    assert file_page.evaluate("loadPeriod('2026-Q1').margin.summary.totals.percent")=="24.82"
    assert "through" in w["margin"]["month"]


def test_changed_inputs(file_page):
    inputs = dict(budget_at_completion="984000.31",planned_value="2000",earned_value="1849",actual_cost_to_date="2190.74")
    out = file_page.evaluate("v=>figures('evm',v)",inputs)
    compare_totals(evm.calculate(inputs).model_dump(mode="json"),out,"evm")
    margin = dict(revenue="20000.00",actual_cost="15799.00")
    out = file_page.evaluate("v=>figures('margin',v)",margin)
    assert out["percent"]==str(reports.figures({k:Decimal(v) for k,v in margin.items()}).margin_pct)


@pytest.mark.parametrize("kind,alternate",[("margin",False),("margin",True),("evm",False),("evm",True)])
def test_collection_and_snapshots(routes,file_page,kind,alternate):
    period="2026-11"
    w = jsonable_encoder(routes["/api/workspace"](period))[kind]
    p=file_page

    def step(action,scope="portfolio",fail=False,**values):
        nonlocal w
        args=dict(action=action,report_type=kind,period=period,scope=scope,**values)
        if scope!="portfolio" and action not in ("draft","resolve"):
            r=next(x for x in w["requests"] if x["project"]==scope)
            args.update(request_id=r["id"],version=r["version"])
        script="""async b=>{
          const w=loadPeriod(b.period)
          try{const r=await api('/api/action',{...b,revision:w.margin.revision});return r.data}
          catch(e){return {error:e.message}}
        }"""
        sim=p.evaluate(script,args)
        command=d.Command(revision=w["revision"],**args)
        if fail:
            assert "error" in sim
            with pytest.raises(HTTPException):
                routes["/api/action"](command)
            return
        w=jsonable_encoder(routes["/api/action"](command)["data"])
        assert "error" not in sim,sim.get("error")
        assert w["summary"]["resolved"]==sim["summary"]["resolved"]
        compare_totals(w["summary"]["totals"],sim["summary"]["totals"],kind)
        if action=="draft":
            r=next(x for x in w["requests"] if x["project"]==scope)
            assert (r["recipient"],r["fields"])==(sim["requests"][0]["recipient"],sim["requests"][0]["fields"])
        if action=="reply":
            assert w["inbox"][0]["outcome"].split(".")[0]==sim["inbox"][0]["outcome"].split(".")[0]
        if action=="report":
            assert [(r["version"],r["status"],r["complete"]) for r in w["reports"]]==[
                (r["version"],r["status"],r["complete"]) for r in sim["reports"]]

    step("report",decision="draft")
    step("report",decision="review",version=1)
    step("report",decision="approve",version=1,fail=True)
    for pid,field,invalid,reply in ([("P002","actual_cost","partial","beta"),("P003","revenue",None,"gamma")]
            if kind=="margin" else [("P003","earned_value","gamma-partial","gamma-complete"),("P002","earned_value",None,"evm-beta")]):
        step("draft",pid,field=field)
        step("send",pid,fail=True)
        step("approve",pid)
        step("edit",pid,text="Please confirm the requested items.")
        step("send",pid,fail=True)
        step("approve",pid)
        step("send",pid)
        if invalid:
            step("reply",pid,ref=invalid)
        step("reply",pid,ref=reply)
        if pid=="P003":
            field="revenue" if kind=="margin" else "actual_cost_to_date"
            refs=w["summary"]["projects"][pid]["references"][field]
            ref=refs[sorted(refs,key=Decimal)[0]][0] if alternate else ("MAIL-312" if kind=="margin" else "TEAMS-612#2")
            step("resolve",pid,field=field,ref=ref,text="Compared source alternatives with the PMO.")
    step("report",decision="draft")
    step("report",decision="review",version=2)
    step("report",decision="approve",version=2)
    step("report",decision="release",version=1,fail=True)
    if not alternate:
        expected=["0.915","0.908","3414809.59","-314809.59","Amber"] if kind=="evm" else ["300000.00","252000.00","48000.00","16.00"]
        keys=("spi","cpi","eac","vac","status") if kind=="evm" else ("revenue","actual_cost","profit","percent")
        totals=w["summary"]["totals"]
        for field,value in zip(keys,expected,strict=True):
            if field=="status":
                assert totals[field]==value
            else:
                assert Decimal(str(totals[field]))==Decimal(value)


def test_supplementary_parity(routes,file_page):
    period="2026-Q3"
    python=jsonable_encoder(routes["/api/workspace"](period))["extra"]["P002"]
    sim=file_page.evaluate("loadPeriod('2026-Q3').extra.P002")
    for action in ("create","draft","approve","send","reply","accept"):
        def args(current):
            cmd=dict(action=action,period=period,project="P002",revision=current["revision"])
            if action=="create":
                cmd.update(title="Explain the effort variance",classification="required")
            elif action in ("draft","accept"):
                cmd["ids"]=[current["requirements"][0]["id"]]
            else:
                cmd.update(request_id=current["requests"][0]["id"],version=1)
                if action=="reply":
                    cmd["fixture"]="effort"
            return cmd
        python=jsonable_encoder(routes["/api/requirements"](d.requirements.Command(**args(python))))
        sim=file_page.evaluate("b=>api('/api/requirements',{...b,revision:loadPeriod(b.period).margin.revision})",args(sim))
        assert python["requirements"][0]["status"]==sim["requirements"][0]["status"]
        assert python["readiness"]==sim["readiness"]
        if action=="draft":
            assert python["requests"][0]["recipient"]==sim["requests"][0]["recipient"]
