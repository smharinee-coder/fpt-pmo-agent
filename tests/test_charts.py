"""v17 chart contracts, file parity, exports and release inventory."""
from pathlib import Path
import os
import pytest

from app import charts, planner
import test_browser as ui
from test_dashboard import url
from test_browser import page
from test_standalone import file_page


def test_plan():
    q=charts.Selection(metric="indices",period="2026-Q4",projects=["P002"],comparison="projects")
    spec=charts.plan(q,["P002"])
    assert spec.style=="scatter" and spec.cutoff=="2026-11-30"
    assert spec.axes==["SPI","CPI"]
    with pytest.raises(ValueError):
        charts.plan(q,["P001"])
    with pytest.raises(ValueError):
        charts.plan(q.model_copy(update={"metric":"<script>"}),["P002"])
    for result in ('{"style":"line"}','{"style":"scatter","sql":"drop"}'):
        with pytest.raises(ValueError):
            charts.plan(q,["P002"],planner.StructuredAdapter(lambda *args: result))


@pytest.fixture(params=["page","file_page"])
def workspace(request):
    return request.getfixturevalue(request.param)


def capture(p,name):
    if os.getenv("PMO_VIZ_CAPTURES") and p.url.startswith("http"):
        p.screenshot(path=f"docs/screenshots/v17-{name}.png",style="#toast,#launcher{visibility:hidden}")


def test_chart_chat(workspace):
    p=workspace
    p.click("#launcher")
    ui.ask(p,"Compare Alpha, Beta and Gamma's November margins.")
    assert p.evaluate("chart.style")=="bar"
    assert p.evaluate("chart.rows.map(r=>r.values[0]==null)") == [False,True,True]
    ui.check(p,"Incomplete","24.00%")
    ui.ask(p,"Visualise Beta's planned and actual working hours.")
    ui.ask(p,"Change the period to Q3.")
    assert p.evaluate("chart.rows[0].values")==[1920,2112]
    assert p.locator("svg.viz").bounding_box()["height"]>55
    capture(p,"hours")
    ui.ask(p,"Include Gamma in this comparison.")
    assert p.evaluate("chart.projects")==["P002","P003"]
    ui.ask(p,"Show me the underlying figures.")
    ui.ask(p,"Where did these numbers come from?")
    assert "JIRA-P002" in p.locator("#explore").inner_text()
    with p.expect_download() as download:
        ui.ask(p,"Download this visualisation.")
    body=download.value.path().read_text(encoding="utf8")
    for expected in ("Exploratory","Q3","hours","JIRA-P002","2,112","No report approval"):
        assert expected in body
    assert "<script" not in body
    ui.ask(p,"Plot SPI against CPI.")
    assert p.evaluate("chart.style")=="scatter"
    ui.ask(p,"Use a bar chart instead.")
    assert p.evaluate("chart.style")=="bar"
    ui.ask(p,"Compare quarterly performance.")
    assert p.evaluate("chart.style")=="line"
    assert p.evaluate("chart.rows.length")==9
    ui.ask(p,"Use a pie chart instead.")
    ui.check(p,"unavailable",root=ui.CHAT)


def test_controls(workspace):
    p=workspace
    ui.nav(p,"Data Visualisation")
    assert not p.locator("nav").get_by_text("Management Reports").count()
    ui.select(p,"portfolio","chartCompare")
    assert p.evaluate("chart.rows[0].values[0]===null")
    ui.select(p,"2026-Q1","period")
    ui.check(p,"24.82%")
    ui.select(p,"projects","chartCompare")
    ui.select(p,"EVM","chartCategory")
    ui.check(p,"Illustrative bands")
    capture(p,"indices")
    ui.select(p,"2026-FY","period")
    ui.select(p,"months","chartCompare")
    assert p.evaluate("chart.rows.length")==33
    ui.check(p,"2026-11-30","year-to-date")
    for cat in ("Quality","Delivery","Tickets","Review","Worklogs"):
        ui.select(p,cat,"chartCategory")
        assert p.evaluate("chart.rows.length")>0
    for width in (1280,390):
        p.set_viewport_size({"width":width,"height":850})
        assert p.locator("main").evaluate("m=>m.scrollWidth<=m.clientWidth+2")


def test_completed_values(workspace):
    p=workspace
    for kind in ("margin","evm"):
        p.evaluate("""async k=>{
          for(const id of ["P002","P003"]){
           const field=Object.keys(data[k].summary.projects[id].gaps)[0]
           async function act(action,rest={}){
            const r=data[k].requests.find(r=>r.project===id)
            await post({action,report_type:k,scope:id,...(r&&action!=="resolve"?{request_id:r.id,version:r.version}:{}),...rest})
            await refresh()
           }
           await act("draft",{field})
           await act("approve")
           await act("send")
           const ref=data[k].available.find(m=>m.project===id&&/^(evm-beta|beta|gamma)(-complete)?$/.test(m.key))?.key
           await act("reply",{ref})
           for(const a of Object.values(data[k].summary.projects[id].advice)){
            await act("resolve",{field:a.field,ref:a.recommended_ref,text:"Checked the corroborating close record",review_id:a.review_id})
           }
          }
        }""",kind)
    ui.nav(p,"Data Visualisation")
    assert p.evaluate("chart.rows.map(r=>Number(r.values[0]))")==[24,15,10]
    capture(p,"margins")
    ui.select(p,"portfolio","chartCompare")
    ui.check(p,"16.00")
    ui.select(p,"EVM","chartCategory")
    assert p.evaluate("chart.rows[0].values.map(Number)")==[.915,.908]


def test_release_inventory():
    import verify_final as check
    assert check.ZIP.name=="FPT-PMO-Prototype-v17.zip"
    assert len(set(check.FILES))==len(check.FILES)
    for item in check.FILES:
        assert not set(Path(item).parts)&{".venv","data",".env","__pycache__",".git"}
        check.source(item)
