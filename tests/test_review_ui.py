"""Stakeholder review checks against the served and direct-file workspaces."""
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
    if os.getenv("PMO_REVIEW_CAPTURES") and p.url.startswith("http"):
        p.screenshot(path=f"docs/screenshots/m14-{name}.png",style="#toast{visibility:hidden}")


def row(p,name):
    return p.locator("table.overview tbody tr").filter(has_text=name).inner_text()


def test_review_overview(workspace):
    p=workspace
    ui.check(p,"PMO Review Status","Missing / outdated","Conflict")
    for old in ("Reporting readiness","Additional context","Information status","Readiness"):
        assert old.lower() not in p.inner_text("main").lower()
    assert "No PMO review required" in row(p,"Alpha")
    beta=row(p,"Beta")
    assert "Needs PMO review" in beta and "Green" in beta
    assert "Conflict" in row(p,"Gamma")
    capture(p,"after")
    assert p.evaluate("data.margin.summary.projects.P002.gaps.actual_cost")=="stale"
    assert p.evaluate("data.evm.summary.projects.P002.gaps.earned_value")=="missing"
    ui.select(p,"gap","Information")
    assert p.locator(".overview tbody tr").count()==2
    p.locator(".follow summary").first.click()
    ui.check(p,"Stale evidence","Oct 2026")
    p.locator(".follow summary").nth(1).click()
    ui.check(p,"Missing evidence for this period")
    ui.select(p,"P002")
    assert "Additional context" not in p.inner_text("main")
    ui.select(p,"2026-Q3","period")
    assert "Red" in row(p,"Beta") and "No PMO review required" in row(p,"Beta")
    p.evaluate("data.overview.P002.availability='inaccessible';render()")
    assert "Needs PMO review" in row(p,"Beta")
    p.evaluate("data.overview.P002.availability='available';data.margin.summary.projects.P002.field_status.actual_cost='unverified';render()")
    assert "Needs PMO review" in row(p,"Beta")


def test_metric_help(workspace):
    p=workspace
    def icon(name):
        return p.get_by_role("button",name="About "+name,exact=True).first
    tip=p.locator("#metricTip")
    icon("PMO Review Status").hover()
    assert tip.is_visible() and "decision" in tip.inner_text()
    icon("SPI").focus()
    assert "EV / PV" in tip.inner_text()
    assert icon("SPI").get_attribute("aria-describedby")=="metricTip"
    p.keyboard.press("Escape")
    assert not tip.is_visible()
    icon("Calculated health").click()
    assert "0.95" in tip.inner_text() and "0.85" in tip.inner_text()
    p.keyboard.press("Escape")
    ui.nav(p,ui.FIN)
    for name in ("Revenue","Actual cost","Margin","Evidence status","Conflict"):
        icon(name).focus()
        assert tip.is_visible(),name
    ui.click(p,"Earned Value Management")
    for name in ("CPI","EAC","VAC","Inputs","SPI"):
        icon(name).focus()
        assert tip.is_visible(),name
    capture(p,"help")
    p.set_viewport_size({"width":390,"height":850})
    icon("CPI").click()
    box=tip.bounding_box()
    assert box and 0<=box["x"] and box["x"]+box["width"]<=390


def test_request_labels(workspace):
    p=workspace
    ui.select(p,"P003")
    ui.nav(p,ui.REQ)
    ui.click(p,"Draft request")
    ui.check(p,"Margin · Nov 2026 · Outlook","Recipient ·","finance")
    ui.click(p,"Approve")
    ui.check(p,"Margin · Nov 2026 · Outlook","Recipient ·",root="dialog")
    ui.click(p,"Cancel","dialog")
    ui.click(p,"Earned Value Management")
    ui.click(p,"Draft request")
    ui.check(p,"EVM · Nov 2026 · Teams","Recipient ·","gamma-deputy")
    capture(p,"request")
    ui.send(p,"main")
    ui.nav(p,"Project Overview")
    ui.check(p,"Awaiting response","Review draft","Needs PMO review")


def test_review_transitions(workspace):
    p=workspace
    ui.select(p,"2026-Q3","period")
    ui.select(p,"P002")
    p.click("#launcher")
    ui.ask(p,"Explain the effort variance")
    ui.click(p,"Add as required",ui.CHAT)
    ui.click(p,"Draft request",ui.CHAT)
    ui.check(p,"Worklogs · Q3 2026 · Teams","Recipient ·",root=ui.CHAT)
    ui.send(p)
    ui.check(p,"Awaiting response · no action now")
    ui.click(p,"Effort",ui.CHAT)
    ui.check(p,"Review evidence","Needs PMO review")
    ui.decide(p,"Accept information",root=ui.CHAT)
    ui.check(p,"No PMO review required")
    ui.click(p,"Close assistant",ui.CHAT)
    ui.nav(p,ui.FIN)
    ui.click(p,"Draft report")
    ui.nav(p,"Project Overview")
    ui.check(p,"Review report","Needs PMO review")
