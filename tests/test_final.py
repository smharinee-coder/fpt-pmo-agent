"""Release checks against the served app and the isolated file."""
import requests
import json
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
    ui.check(p,"Rin Clay","On leave","Authorised delegate")
    ui.nav(p,"Project Overview")
    assert not p.get_by_role("button",name="Issue register",exact=True).count()
    ui.click(p,"Information register")
    ui.check(p,"Information register","Project Gamma")
    ui.nav(p,"Data Visualisation")
    p.select_option("#Audience","client")
    ui.idle(p)
    ui.click(p,"Generate visualisation")
    ui.check(p,"Cannot generate visualisation","Required evidence is incomplete","Collect required evidence")
    ui.click(p,"Collect required evidence")
    ui.check(p,"Information register","Project Gamma")
    ui.click(p,"Information register")
    ui.check(p,"Information register","Earned Value Management","Margin")
    ui.select(p,"portfolio")
    ui.nav(p,"Project Overview")
    assert p.locator(".portfolio-finance tbody tr").count()==3
    assert all("—" not in row for row in p.locator(".portfolio-finance tbody tr").all_inner_texts())
    ui.nav(p,"Data Visualisation")
    ui.click(p,"Generate visualisation")
    ui.check(p,"Cannot generate visualisation","Revenue","Actual cost")
    ui.select(p,"2026-Q1","period")
    ui.click(p,"Generate visualisation")
    ui.check(p,"Delivery progress statement","Client view")
    assert not p.locator(".visual-dashboard").get_by_text("Margin by project").count()


@pytest.mark.parametrize("fixture",["page","file_page"])
def test_complete_project_visualisation(request,fixture):
    p=request.getfixturevalue(fixture)
    ui.select(p,"P001")
    ui.nav(p,"Data Visualisation")
    ui.select(p,"bom","Audience")
    ui.click(p,"Generate visualisation")
    ui.check(p,"Project performance statement","Board of Management (BOM)","Project health distribution","Delivery progress by project")


@pytest.mark.parametrize("fixture",["page","file_page"])
def test_approve_sends_and_notifies_simulated_response(request,fixture):
    p=request.getfixturevalue(fixture)
    ui.select(p,"P002")
    ui.nav(p,"Project Overview")
    ui.click(p,"Information register")
    ui.click(p,"Draft request")
    ui.click(p,"Approve & send")
    ui.check(p,"Awaiting response","Simulated responses")
    p.get_by_role("button",name="Notifications").click()
    ui.check(p,"simulated responses","Simulated response","Project Beta",root="#modal")


@pytest.mark.parametrize("fixture",["page","file_page"])
def test_csv_reply_preview_and_rejection_drafts_followup(request,fixture):
    p=request.getfixturevalue(fixture)
    ui.select(p,"P003")
    ui.nav(p,"Project Overview")
    ui.click(p,"Information register")
    ui.click(p,"Draft request")
    ui.click(p,"Approve & send")
    ui.click(p,"Finance clarification · Project Gamma + CSV")
    ui.check(p,"MAIL-312","The Jira figure predates change order","gamma-approval.csv","Parsed attachment evidence","USD 120,000.00")
    ui.click(p,"Reject recommendation")
    ui.check(p,"Draft","Approve & send","Reconcile conflicting records","finance")
    assert not p.get_by_role("button",name="Select this value",exact=True).count()

@pytest.mark.parametrize("fixture",["page","file_page"])
def test_ticket_filter_and_approved_period_history(request,fixture):
    p=request.getfixturevalue(fixture)
    ui.select(p,"P003")
    ui.nav(p,"Issues")
    ui.select(p,"Blocked","Ticket")
    assert p.locator(".issue-list tbody tr").count()
    assert all("Blocked" in row for row in p.locator(".issue-list tbody tr").all_inner_texts())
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
