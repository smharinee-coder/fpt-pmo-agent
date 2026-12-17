import requests

from test_dashboard import url
from test_period_reports import Client
from test_supplementary import Context


class Management(Client):
    def __init__(self, url, period="2026-Q3", scope="P002"):
        super().__init__(url, period, "comprehensive")
        self.scope = scope

    def decide(self, decision, version=1, code=200):
        self.act("report", scope=self.scope, decision=decision, version=version, code=code)

    def read(self, version=1, fmt="json", audience="pmo"):
        response = requests.get(self.url + f"/api/report/comprehensive:{self.scope}/{version}",
                                params=dict(run=self.state["token"], format=fmt,
                                            period=self.period, audience=audience))
        assert response.ok, response.text
        return response.json() if fmt == "json" else response.text


def test_beta_demo(url):
    context = Context(url)
    rid = context.create("effort", classification="required",
                         title="Explain why Project Beta exceeded planned effort by 192 hours in Q3.")
    report = Management(url)
    summary = report.state["summary"]
    assert summary["margin"]["resolved"] == 6 and summary["evm"]["resolved"] == 12
    assert summary["supplementary"]["P002"]["accepted"] == 0
    report.decide("draft")
    report.decide("review")
    report.decide("approve", code=409)
    assert not report.read()["complete"]
    context.refresh()
    key = context.deliver(rid)
    context.act("reply", fixture="effort", **key)
    assert context.data["responses"][0]["outcome"] == "awaiting_pmo_acceptance"
    report = Management(url)
    report.decide("draft")
    assert "repeat integration testing" not in report.read(2, "html")
    assert not report.read(2)["facts"]["projects"][0]["accepted"]
    context.refresh()
    context.act("accept", ids=[rid], text="Use as attributed delivery context.")
    report = Management(url)
    report.decide("review", 2, code=409)
    report.decide("draft")
    report.decide("review", 3)
    report.decide("approve", 3)
    approved = report.read(3)
    assert approved["complete"] and approved["status"] == "approved"
    beta = approved["facts"]["projects"][0]
    assert beta["sections"]["worklogs"]["summary"]["variance"] == 192
    assert beta["recommendations"][0]["topic"] == "acceptance"
    entry = beta["accepted"][0]
    assert entry["sender"] == "beta-lead" and entry["source"].startswith("SYN-TEAMS-801")
    assert entry["decision"]["actor"] == "portfolio-pmo"
    assert "repeat integration testing" in report.read(3, "html")
    assert "evidence" not in report.read(3, audience="senior")["facts"]["margin"]["projects"][0]
    print("Beta Q3", approved["status"], beta["coverage"], entry["source"])
    context.refresh()
    context.act("classify", ids=[rid], classification="optional")
    report = Management(url)
    assert not report.read(3)["current"]
    assert report.read(3)["facts"] == approved["facts"]
    report.decide("release", 3, code=409)
    assert not report.read()["complete"]


def test_portfolio_and_optional(url):
    context = Context(url, period="2026-Q1")
    context.create("custom", title="Review local notes <script>alert(1)</script>")
    report = Management(url, "2026-Q1", "portfolio")
    report.approve()
    result = report.read()
    assert result["complete"] and result["status"] == "approved"
    assert result["facts"]["totals"]["margin"]["margin_pct"] == "24.82"
    assert result["facts"]["totals"]["evm"]["earned_value"] == "384000.00"
    assert len(result["facts"]["projects"]) == 3
    html = report.read(fmt="html")
    assert "&lt;script&gt;" in html and "<script>" not in html
    report.decide("release")
    assert report.read()["status"] == "released"


def test_partial_period_and_scope(url):
    report = Management(url, "2026-Q4", "portfolio")
    report.decide("draft")
    assert "quarter-to-date" in report.read()["period_label"]
    assert "2026-11-30" in report.read(fmt="html")
    assert not report.read()["complete"]
    report.decide("review")
    report.decide("approve", code=409)
    other = Management(url, "2026-Q4", "P001")
    other.decide("draft")
    other.decide("review")
    other.decide("approve")
    assert not other.read()["period_closed"]
    Context(url, period="2026-Q4").create("acceptance", classification="required")
    assert other.read()["current"]


def test_conversation(url):
    client = Client(url, "2026-11")

    def ask(text, expected):
        response = requests.post(url + "/api/action", headers={"X-PMO": "local"},
                                 json=dict(action="chat", text=text, revision=client.state["revision"]))
        assert response.ok, response.text
        client.state = response.json()["data"]
        assert expected in client.state["chat"][-1]["answer"]

    ask("Explain the Q3 effort variance for Project Beta.", "10.00%")
    ask("Find Project Beta's Q4 customer acceptance confirmation.", "absent")
    ask("Add customer acceptance confirmation as a report requirement.", "required")
    ask("Show my outstanding information requirements.", "Customer acceptance")
    ask("Generate a comprehensive Project Alpha Q3 report.", "Comprehensive draft")
    ask("Prepare the Q4 portfolio management report.", "quarter-to-date")
    assert Management(url, "2026-Q4", "portfolio").read()["status"] == "draft"
