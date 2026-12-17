"""Release checks against the served app and the isolated file."""
import json
import requests
import pytest
from test_dashboard import url
from test_browser import page
import test_browser as ui
from test_standalone import file_page


def test_annual_document_references(url):
    w=requests.get(url+"/api/workspace?period=2026-FY").json()
    assert w["margin"]["context"]["cutoff"]=="2026-11-30"
    result=requests.post(url+"/api/requirements",headers={"X-PMO":"local"},json=dict(
        action="create",topic="acceptance",classification="required",project="P001",
        period="2026-FY",revision=w["margin"]["revision"]))
    q=result.json()["requirements"][0]
    assert q["status"]=="awaiting_pmo_acceptance"
    assert len(q["evidence"]["value"])<=400
    assert all(any(f"2026-{m:02d}-customer_acceptance" in ref for ref in q["finding"]["refs"])
               for m in range(1,12))


@pytest.mark.parametrize("fixture",["page","file_page"])
def test_filter_and_scope(request,fixture):
    p=request.getfixturevalue(fixture)
    p.fill("#search","Beta")
    assert p.locator(".overview tbody tr").count()==1
    p.fill("#search","")
    ui.select(p,"conflict","Information")
    assert p.locator(".overview tbody tr").count()==1
    ui.check(p,"Project Gamma")
    ui.click(p,"Project Gamma")
    ui.nav(p,"Organisation Chart")
    ui.check(p,"gamma-deputy","on leave")
    ui.nav(p,"Issues and Tickets")
    ui.select(p,"Blocked","Status")
    assert all("Blocked" in row for row in p.locator("main table").last.locator("tbody tr").all_inner_texts()) or "No matching records" in p.inner_text("main")
    ui.select(p,"portfolio")
    ui.nav(p,ui.FIN)
    ui.select(p,"2026-Q1","period")
    ui.check(p,"24.82%")
    ui.click(p,"Draft report")
    ui.approve(p)
    ui.select(p,"2026-FY","period")
    ui.check(p,"year-to-date","2026-11-30","No report yet")
    ui.select(p,"2026-Q1","period")
    ui.check(p,"Approved","24.82%")


@pytest.mark.parametrize("fixture",["page","file_page"])
def test_management_downloads(request,fixture,monkeypatch):
    monkeypatch.delenv("PMO_SCREENSHOTS",raising=False)
    p=request.getfixturevalue(fixture)
    ui.test_management(p)
    for fmt in ("JSON","HTML"):
        with p.expect_download() as event:
            p.get_by_role("link",name=fmt).click()
        raw=event.value.path().read_text(encoding="utf8")
        if fmt=="JSON":
            assert json.loads(raw)["status"]=="approved"
        assert "SYN-TEAMS-801" in raw and "192" in raw
