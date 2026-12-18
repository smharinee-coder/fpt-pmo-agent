"""Exercise the review cards through HTTP and offline file sessions."""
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
    if os.getenv("PMO_EVIDENCE_CAPTURES") and p.url.startswith("http"):
        card=p.locator("main .message-card").filter(has_text="Supporting evidence and authority").last
        card.scroll_into_view_if_needed()
        card.screenshot(path=f"docs/screenshots/m16-{name}.png",style="#launcher,#toast{visibility:hidden}")


def test_revenue(workspace):
    p=workspace
    ui.select(p,"P003")
    ui.nav(p,ui.FIN)
    ui.check(p,"Further clarification required","110,000.00","120,000.00","GAM-407")
    capture(p,"abstention")
    p.click("#launcher")
    ui.ask(p,"Can you ask Finance to clarify?")
    ui.click(p,"Draft request",ui.CHAT)
    ui.send(p)
    ui.click(p,"Finance clarification · Project Gamma + CSV",ui.CHAT)
    ui.check(p,"Recommended by assistant","MAIL-312","gamma-approval.csv",root=ui.CHAT)
    for question,expected in [("Which figure should I use?","120,000"),("Which source supports your recommendation?","MAIL-312"),
                              ("Show me the original Jira value","GAM-407"),("Why are these figures different?","CO-17"),
                              ("What if I use the other figure?","1.82%")]:
        ui.ask(p,question)
        assert expected in p.locator(".reply").last.inner_text()
    assert p.evaluate("data.margin.summary.projects.P003.gaps.revenue")=="conflict"
    ui.click(p,"Close assistant",ui.CHAT)
    capture(p,"recommended")
    ui.click(p,"Accept recommendation")
    assert "MAIL-312" in p.input_value("#editText")
    ui.click(p,"Record decision","dialog")
    assert p.evaluate("data.margin.summary.projects.P003.decisions.revenue.ref")=="MAIL-312"
    assert p.evaluate("data.margin.audit.some(a=>a.detail.disposition==='accepted')")


def test_delegation(workspace):
    p=workspace
    ui.nav(p,ui.FIN)
    ui.click(p,"Earned Value Management")
    ui.select(p,"P003")
    p.click("#launcher")
    ui.click(p,"Identify missing information",ui.CHAT)
    ui.click(p,"Draft request",ui.CHAT)
    ui.send(p)
    ui.click(p,"Complete bundled response · Project Gamma",ui.CHAT)
    ui.check(p,"Recommended by assistant","gamma-deputy","TEAMS-612#2","455,000","520,000",root=ui.CHAT)
    assert p.evaluate("data.evm.summary.projects.P003.gaps.actual_cost_to_date")=="conflict"
    ui.resolve(p,"455,000")
    assert p.evaluate("data.evm.audit.some(a=>a.detail.disposition==='overridden')")


def test_estimate(workspace):
    p=workspace
    ui.select(p,"P002")
    p.click("#launcher")
    ui.click(p,"Identify missing information",ui.CHAT)
    ui.click(p,"Draft request",ui.CHAT)
    ui.send(p)
    ui.click(p,"Confirmed cost · Project Beta",ui.CHAT)
    ui.ask(p,"Is this confirmed or estimated?")
    body=p.locator(".reply").last.inner_text()
    assert "70,000" in body and "estimate" in body and "68,000" in body and "TEAMS-211" in body
