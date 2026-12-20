"""Milestone 18 interface journeys on HTTP and offline file sessions."""
import os
import pytest
import test_browser as ui
from test_browser import page
from test_dashboard import url
from test_standalone import file_page


@pytest.fixture(params=["page","file_page"])
def workspace(request):
    return request.getfixturevalue(request.param)


def capture(p,name):
    if os.getenv("PMO_REFINEMENT_CAPTURES") and p.url.startswith("http"):
        p.screenshot(path=f"docs/screenshots/v18-{name}.png",style="#toast,#launcher{visibility:hidden}")


def test_project_chart(workspace):
    p=workspace
    names=p.locator("nav button[data-act=tab]").all_inner_texts()
    assert names.count("Organisation Chart")==1
    assert {"Issues","Information register","Data Visualisation"}<=set(names)
    assert not set(names)&{"Financial Information","Quality Control","Supporting Documents","Risks and Issues"}
    capture(p,"after")
    ui.nav(p,"Organisation Chart")
    ui.check(p,"Select a project")
    assert not p.locator(".org-person").count()
    for pid,name,owner,absent in [
        ("P001","Alpha","Bo Lake","Jo Field"),
        ("P002","Beta","Jo Field","Bo Lake"),
        ("P003","Gamma","Sol Fern","Jo Field"),
        ("P001","Alpha","Bo Lake","Rin Clay")]:
        ui.select(p,pid)
        ui.check(p,"Project "+name,"Project Manager",owner,"Lena Dawn","Acting contact")
        assert absent not in p.inner_text("main")
        assert ("Authorised delegate" in p.inner_text("main"))==(pid=="P003")
        if pid=="P003":
            ui.check(p,"Rin Clay","On leave")
        if name!="Alpha":
            capture(p,name.lower())
    ui.select(p,"portfolio")
    assert not p.locator(".org-person").count()
    ui.select(p,"P003")
    for width in [1280,390]:
        p.set_viewport_size({"width":width,"height":850})
        assert p.locator("#Project").is_visible()
        assert p.locator("main").evaluate("m=>m.scrollWidth<=m.clientWidth+2")


def test_labels(workspace):
    p=workspace
    ui.check(p,"Last Updated","Status","Calculated health","PMO Review Status")
    assert p.locator("th").filter(has_text="Last Updated").count()==1
    assert "PM status" not in p.inner_text("main")
    value=p.evaluate("data.overview.P001.records[0].updated")
    ui.check(p,value[:10])
    p.evaluate("data.overview.P001.records[0].updated=null;render()")
    ui.check(p,"Unavailable")
    ui.nav(p,"Issues")
    ui.check(p,"Due date","Risk register","Outstanding issues")
    ui.nav(p,"Data Visualisation")
    ui.check(p,"Performance Statement")
    assert "PMO PERFORMANCE STATEMENT" not in p.inner_text("main").upper()


def test_retained_assistant(workspace):
    p=workspace
    p.click("#launcher")
    for question,expected in [("Show Alpha's quality-control information.","Quality"),
                              ("Show Alpha documents","Documents"),
                              ("Who is responsible for Gamma's actual cost?","Rin Clay"),
                              ("Show Project Beta's outstanding issues.","outstanding issues"),
                              ("What is Beta's November margin?","Margin"),
                              ("Show the supporting evidence for this figure.","BET-182"),
                              ("Compare the SPI and CPI of all projects.","Schedule and cost efficiency"),
                              ("Generate a comparison of project margins.","Margin")]:
        ui.ask(p,question)
        assert expected in p.locator(".reply").last.inner_text()
        assert p.evaluate("""[...document.querySelectorAll('button[data-act=view]')].every(b=>Object.hasOwn(tabs,JSON.parse(b.dataset.props).tab))""")
