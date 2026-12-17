"""Exercise the same loopback API used by the margin dashboard."""
from contextlib import closing
from decimal import Decimal

import pytest
import requests

from app import collection, evm, planner, portfolio, reports
from app.storage import read_json
from test_dashboard import url  # Shared isolated FastAPI fixture


def calculate(bac, pv, earned, ac):
    return evm.calculate(dict(zip(evm.FIELDS, (bac, pv, earned, ac))))


def test_precision():
    result = calculate("1.01", 16, 2, 1)
    assert result.spi == Decimal("0.125")
    assert result.eac == Decimal("0.51")
    assert result.vac == Decimal("0.51")
    assert calculate(100, 16, 1, 3).spi == Decimal("0.063")
    assert calculate(100, 16, 1, 3).eac == Decimal("300.00")


@pytest.mark.parametrize("pv,earned,ac", [(0, 2, 3), (3, 0, 1), (3, 2, 0),
                                         (-1, 1, 2), (2, 1, -1), (2, None, 1)])
def test_undefined(pv, earned, ac):
    result = calculate(100, pv, earned, ac)
    assert result.status == "Unknown"
    assert None in (result.spi, result.cpi, result.eac)


@pytest.mark.parametrize("earned,status", [(9500, "Green"), (9499, "Amber"),
                                            (8500, "Amber"), (8499, "Red")])
def test_unrounded_bands(earned, status):
    assert calculate(20000, 10000, earned, 9000).status == status
    assert calculate(20000, 9000, earned, 10000).status == status
    assert evm.hidden_issue("Green", status) == (status == "Red")
    assert not evm.hidden_issue("Amber", status)


def test_planner():
    for name in ("EVM", "earned value"):
        scope = planner.interpret(f"November 2026 {name} report for Project Beta", "Project Beta")
        assert scope["report_type"] == "evm" and scope["period"] == "2026-11"
    assert not planner.interpret("November 2026 margin and EVM for portfolio", "portfolio")


def test_concurrent_requests_and_revalidation():
    data = read_json("fixtures/portfolio.json")
    actor = data["viewer"]
    with closing(portfolio.seed(":memory:", data)) as db:
        reports.setup(db)
        ids = {}
        for kind, field in (("evm", "earned_value"), ("margin", "actual_cost")):
            wid = portfolio.begin(db, data, f"2026-11 portfolio {kind} report")["P002"]
            ids[kind] = wid
            req = collection.draft(db, actor, wid, field, data["channels"])
            for step in ("approve", "send"):
                collection.decide(db, actor, wid, req["version"], step)
        reply = read_json("fixtures/evm.json")["replies"]["evm-beta"]
        with pytest.raises(ValueError):
            collection.receive(db, actor, ids["margin"], reply)
        for i, change in enumerate([dict(sender="gamma-cost"), dict(project="P003"),
                                    dict(currency="EUR"), dict(text="Estimated EV is USD 360,000.")]):
            invalid = dict(reply, ref=f"INVALID-{i}", **change)
            assert collection.receive(db, actor, ids["evm"], invalid) == "awaiting_response"
        collection.receive(db, actor, ids["evm"], reply)
        scope = "evm:P002"
        reports.change(db, actor, scope, "draft")
        reports.change(db, actor, scope, "review", 1)
        approved = reports.change(db, actor, scope, "approve", 1)
        collection.receive(db, actor, ids["margin"], read_json("fixtures/replies.json")["beta"])
        assert reports.get(db, actor, scope, 1) == approved
        with pytest.raises(PermissionError):
            reports.get(db, "alpha-pmo", scope, 1)
        with db:
            db.execute("UPDATE records SET payload=replace(payload,'360000','370000') WHERE ref='TEAMS-411'")
        with pytest.raises(ValueError, match="changed"):
            reports.change(db, actor, scope, "release", 1)
        reports.reassess(db, actor, "P002", "evm")
        assert reports.snapshot(db, actor, scope).totals.earned_value == 370000
        assert portfolio.summary(db, data)["resolved"] == 5


@pytest.fixture
def milestone_seven(monkeypatch):
    """Keep the original single-confirmation Gamma regression with static owners."""
    from app import dashboard

    def original_fixture(path):
        data = read_json(path)
        if path == "fixtures/portfolio.json":
            data.pop("routing", None)
        return data

    monkeypatch.setattr(dashboard, "read_json", original_fixture)


def test_combined_workflows(milestone_seven, url):
    def read(kind):
        response = requests.get(url + "/api/state", params={"report_type": kind})
        assert response.ok, response.text
        return response.json()

    state = read("margin")
    assert state["summary"]["resolved"] == 4

    def act(action, scope="portfolio", expected=200, **fields):
        nonlocal state
        body = dict(action=action, revision=state["revision"], report_type=state["report_type"],
                    scope=scope, **fields)
        response = requests.post(url + "/api/action", json=body, headers={"X-PMO": "local"})
        assert response.status_code == expected, response.text
        if expected == 200:
            state = response.json()["data"]

    def send(project, field):
        act("draft", project, field=field)
        act("send", project, version=1, expected=409)
        act("approve", project, version=1)
        act("send", project, version=1)

    def export(scope, version, fmt="json"):
        response = requests.get(f"{url}/api/report/{scope}/{version}",
                                params=dict(run=state["token"], format=fmt))
        assert response.ok, response.text
        return response.json() if fmt == "json" else response.text

    send("P002", "actual_cost")
    act("reply", "P002", ref="evm-beta", expected=409)
    act("reply", "P002", ref="beta")
    send("P003", "revenue")
    act("reply", "P003", ref="gamma")
    act("resolve", "P003", field="revenue", ref="MAIL-312", text="Finance confirmed CO-17")
    assert state["summary"]["resolved"] == 6
    act("report")
    act("report", decision="review", version=1)
    act("report", decision="approve", version=1)
    original = export("portfolio", 1)
    assert original["facts"]["totals"]["margin_pct"] == "16.00"

    state = read("evm")
    summary = state["summary"]
    assert (summary["resolved"], summary["required"], summary["totals"]) == (10, 12, None)
    assert not state["inbox"] and not state["requests"]
    assert set(state["required_fields"]) == set(evm.FIELDS)
    assert all(item["field"] in evm.FIELDS for item in state["evidence"])
    for project in ("P002", "P003"):
        assert summary["projects"][project]["gaps"] == {"earned_value": "missing"}
    assert {item["reason"] for item in state["evidence"] if item["outcome"] == "Excluded"} == {
        "stale period", "estimate does not meet template"}
    act("report", period="2026-10", expected=409)
    act("report")
    act("report", decision="review", version=1)
    act("report", decision="approve", version=1, expected=409)
    act("draft", "P002", field="actual_cost", expected=409)
    send("P002", "earned_value")
    act("reply", "P002", ref="beta", expected=409)
    act("reply", "P002", ref="evm-wrong-month")
    assert state["summary"]["resolved"] == 10
    assert state["inbox"][0]["ref"] == "TEAMS-409"
    act("reply", "P002", ref="evm-beta")
    assert state["summary"]["resolved"] == 11 and state["summary"]["totals"] is None
    act("report", "P002")
    beta = export("evm:P002", 1)["facts"]["projects"][0]
    assert beta["reported_status"] == "Green" and beta["hidden_issue"]
    assert beta["figures"]["status"] == "Red"
    assert (beta["figures"]["spi"], beta["figures"]["cpi"]) == ("0.800", "0.837")
    assert beta["sources"]["earned_value"] == ["TEAMS-411"]
    send("P003", "earned_value")
    act("reply", "P003", ref="evm-gamma")
    assert state["summary"]["resolved"] == 12
    act("report")
    act("report", decision="approve", version=2, expected=409)
    act("report", decision="review", version=2)
    act("report", decision="approve", version=2)
    report = export("evm:portfolio", 2)
    assert report["status"] == "approved" and len(report["events"]) == 3
    facts = report["facts"]
    assert facts["hidden_issues"] == ["P002"] and facts["cutoff"] == "2026-11-30"
    print("Portfolio", facts["totals"], "Beta", beta["figures"])
    assert facts["totals"] == {
        "budget_at_completion": "3100000.00", "planned_value": "1550000.00",
        "earned_value": "1418000.00", "actual_cost_to_date": "1562000.00",
        "spi": "0.915", "cpi": "0.908", "sv": "-132000.00", "cv": "-144000.00",
        "eac": "3414809.59", "vac": "-314809.59", "status": "Amber"}
    html = export("evm:portfolio", 2, "html")
    for label in ("TEAMS-411", "TEAMS-412", "3,414,809.59", "Approved", "Hidden issue", "2026-11-30"):
        assert label in html
    assert not export("evm:portfolio", 1)["current"]
    act("report", decision="release", version=2)
    assert export("evm:portfolio", 2)["status"] == "released"
    for question in ("SPI", "CPI", "behind schedule", "hidden issues", "earned value"):
        act("chat", text=question)
        assert "Project Beta: PM Green, EVM Red" in state["chat"][-1]["answer"]
    assert export("portfolio", 1) == original and original["current"]
    assert all(item["field"] not in evm.FIELDS for item in read("margin")["evidence"])
    act("reset", confirm=True)
    assert state["summary"]["resolved"] == 10 and not state["reports"]
    assert read("margin")["summary"]["resolved"] == 4
