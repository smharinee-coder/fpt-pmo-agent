import pytest
import requests

from app import periods
from test_dashboard import url


class Client:
    def __init__(self, url, period, kind="margin"):
        self.url, self.period, self.kind = url, period, kind
        response = requests.get(url + "/api/state", params=dict(period=period, report_type=kind))
        assert response.ok, response.text
        self.state = response.json()

    def act(self, action, code=200, **kwargs):
        body = dict(period=self.period, report_type=self.kind, action=action, revision=self.state["revision"])
        body.update(kwargs)
        response = requests.post(self.url + "/api/action", headers={"X-PMO": "local"}, json=body)
        assert response.status_code == code, response.text
        if code == 200:
            self.state = response.json()["data"]

    def export(self, fmt="json"):
        scope = "portfolio" if self.kind == "margin" else "evm:portfolio"
        response = requests.get(self.url + f"/api/report/{scope}/1",
                                params=dict(run=self.state["token"], format=fmt, period=self.period))
        assert response.ok, response.text
        return response.json() if fmt == "json" else response.text

    def send(self, project, field):
        self.act("draft", scope=project, field=field)
        self.act("approve", scope=project, version=1)
        self.act("send", scope=project, version=1)

    def approve(self):
        self.act("report")
        self.act("report", decision="review", version=1)
        self.act("report", decision="approve", version=1)


def test_flows_and_cumulative_cutoff(url):
    first = Client(url, "2026-Q1")
    first.approve()
    approved = first.export()
    totals = approved["facts"]["totals"]
    print("Q1", totals)
    assert totals["revenue"] == "510000.00" and totals["actual_cost"] == "383400.00"
    assert totals["margin_pct"] == "24.82"
    third = Client(url, "2026-Q3")
    third.approve()
    assert third.export()["version"] == 1
    assert third.export()["facts"]["totals"]["actual_cost"] == "384200.00"
    assert first.export() == approved
    first.act("report", period="2026-Q3", decision="release", version=1, code=409)
    assert requests.get(url + "/api/report/portfolio/1", params=dict(
        period="2026-Q3", run=first.state["token"])).status_code == 409
    evm = Client(url, "2026-Q3", "evm")
    evm.approve()
    facts = evm.export()["facts"]
    print("Q3 EVM", facts["totals"])
    assert facts["cutoff"] == "2026-09-30"
    assert facts["totals"]["earned_value"] == "1152000.00"
    assert facts["totals"]["planned_value"] == "1251000.00"
    assert facts["totals"]["budget_at_completion"] == "3100000.00"
    assert third.export()["current"]


@pytest.mark.parametrize("key,percent", [("2026-Q4", "12.55"), ("2026-FY", "21.90")])
def test_to_date(url, key, percent):
    client = Client(url, key)
    assert client.state["summary"]["resolved"] == 4
    client.act("report", scope="P002")
    client.act("report", scope="P002", decision="review", version=1)
    client.act("report", scope="P002", decision="approve", version=1, code=409)
    client.send("P002", "actual_cost")
    client.act("reply", scope="P002", ref="beta", code=409)
    client.act("reply", scope="P002", ref=key + ":beta")
    client.send("P003", "revenue")
    client.act("reply", scope="P003", ref=key + ":gamma")
    client.act("resolve", scope="P003", field="revenue", ref=key + ":MAIL-312", text="Finance reconciliation")
    client.approve()
    facts = client.export()["facts"]
    print(key, facts["totals"])
    assert facts["totals"]["margin_pct"] == percent
    assert facts["context"]["coverage"] == "period_to_date"
    assert client.export()["complete"] and not client.export()["period_closed"]
    assert periods.select(key).label in client.export("html")
    assert Client(url, "2026-11").state["summary"]["resolved"] == 4


def test_q4_evm(url):
    client = Client(url, "2026-Q4", "evm")
    assert client.state["summary"]["resolved"] == 9
    client.send("P003", "earned_value")
    client.act("reply", scope="P003", ref="2026-Q4:gamma-complete")
    client.act("resolve", scope="P003", field="actual_cost_to_date",
               ref="2026-Q4:TEAMS-612#2", text="Confirmed ledger")
    client.send("P002", "earned_value")
    client.act("reply", scope="P002", ref="2026-Q4:evm-beta")
    client.approve()
    assert client.export()["facts"]["totals"]["spi"] == "0.915"
