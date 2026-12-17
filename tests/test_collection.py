"""Milestone 8 synthetic routing and atomic reply acceptance."""
from contextlib import closing
import json
import sqlite3

import pytest
import requests

from app import collection, orgchart, portfolio, reports, workflow
from app.storage import read_json, require_access
from test_dashboard import url

EV = "earned_value"
AC = "actual_cost_to_date"
PMO = "portfolio-pmo"
GAMMA = "P003"
BETA = "P002"


def route(people, project=GAMMA):
    return orgchart.route(project, EV, people, read_json("fixtures/routing.json"))


def test_precedence_and_date():
    people = orgchart.chart()
    beta = route(people, BETA)
    assert beta["accountable_owner"] == beta["acting_contact"] == "beta-cost"
    gamma = route(people)
    assert gamma["assessment_date"] == "2026-12-17"
    assert gamma["accountable_owner"] == "gamma-cost"
    assert gamma["acting_contact"] == "gamma-deputy"
    assert gamma["status"] == "delegated" and "leave" in gamma["reason"]
    rules = read_json("fixtures/routing.json")
    rules["assessment_date"] = "2026-12-29"
    assert orgchart.route(GAMMA, EV, people, rules)["acting_contact"] == "gamma-cost"


def test_escalation_and_scope():
    people = orgchart.chart()
    owner = next(p for p in people if p["id"] == "gamma-cost")
    owner["delegate"] = "beta-cost"
    assert route(people)["acting_contact"] == "dm-south"
    owner["reports_to"] = "dm-north"
    assert route(people)["acting_contact"] is None
    people.append(dict(owner, id="ambiguous", status="active"))
    result = route(people)
    assert result["accountable_owner"] is None and "Ambiguous" in result["reason"]
    assert result["acting_contact"] == "dm-south"
    assert route([], BETA)["status"] == "clarification"
    assert route([p for p in people if p["id"] != "beta-cost"], BETA)["acting_contact"] == "beta-lead"


def test_pause_when_no_scoped_owner_or_manager(monkeypatch):
    data = read_json("fixtures/portfolio.json")
    people = [p for p in orgchart.chart() if p["id"] not in ("beta-cost", "beta-lead", "dm-north")]
    monkeypatch.setattr(orgchart, "chart", lambda: people)
    with closing(portfolio.seed(":memory:", data)) as db:
        wid = portfolio.begin(db, data, "November 2026 portfolio margin report")[BETA]
        assert workflow.load(db, PMO, wid)[4] == "awaiting_pmo_clarification"
        with pytest.raises(ValueError):
            collection.draft(db, PMO, wid, "actual_cost", data["channels"])


@pytest.mark.parametrize("change", [dict(period="2026-12"), dict(kind="estimate"),
                                    dict(currency="EUR"), dict(owner="alpha-cost")])
def test_only_eligible_prior_confirmation_is_stale(change):
    data = read_json("fixtures/portfolio.json")
    with closing(portfolio.seed(":memory:", data)) as db:
        with db:
            row = db.execute("SELECT payload FROM records WHERE ref='close.csv!E4'").fetchone()
            payload = dict(json.loads(row[0]), **change)
            db.execute("UPDATE records SET payload=? WHERE ref='close.csv!E4'", (json.dumps(payload),))
        portfolio.begin(db, data, "November 2026 portfolio margin report")
        beta = portfolio.summary(db, data)["projects"][BETA]
        assert beta["gaps"] == {"actual_cost": "missing"}
        assert "actual_cost" not in beta["values"]


@pytest.fixture
def case():
    data = read_json("fixtures/portfolio.json")
    with closing(portfolio.seed(":memory:", data)) as db:
        reports.setup(db)
        ids = portfolio.begin(db, data, "November 2026 portfolio EVM report")
        yield db, data, ids[GAMMA]


def sent(case):
    db, data, wid = case
    collection.draft(db, PMO, wid, AC, data["channels"])
    collection.decide(db, PMO, wid, 1, "approve")
    collection.decide(db, PMO, wid, 1, "send")


def complete():
    return read_json("fixtures/evm_bundle.json")["replies"]["gamma-complete"]


def test_group_and_edit(case):
    db, data, wid = case
    with pytest.raises(PermissionError):
        require_access(db, "gamma-deputy", GAMMA)
    with pytest.raises(ValueError):
        collection.resolve(db, PMO, wid, AC, "GAM-AC-455", "Skip the request")
    req = collection.draft(db, PMO, wid, AC, data["channels"])
    assert req["fields"] == [EV, AC] and req["recipient"] == "gamma-deputy"
    assert "2026-10" in req["body"] and "430000" not in req["body"]
    assert "455000" in req["body"] and "520000" in req["body"]
    other = workflow.start(db, PMO, GAMMA, "2026-11 Project Gamma EVM report")
    workflow.run(db, PMO, other)
    with pytest.raises(ValueError, match="pending"):
        collection.draft(db, PMO, other, AC, data["channels"])
    with pytest.raises(ValueError):
        collection.decide(db, PMO, wid, 1, "send")
    collection.decide(db, PMO, wid, 1, "approve")
    revised = collection.decide(db, PMO, wid, 1, "edit", req["body"] + " Thank you.")
    assert revised["version"] == 2 and not revised["approval_digest"]
    with pytest.raises(ValueError):
        collection.decide(db, PMO, wid, 2, "send")
    collection.decide(db, PMO, wid, 2, "approve")
    collection.decide(db, PMO, wid, 2, "send")
    with pytest.raises(ValueError):
        collection.decide(db, PMO, wid, 2, "send")
    assert collection.receive(db, PMO, wid, dict(complete(), version=1)) == "awaiting_response"


@pytest.mark.parametrize("change", ["body='changed'", "recipient='gamma-cost'", """fields='["earned_value"]'"""])
def test_approval_binding(case, change):
    db, data, wid = case
    collection.draft(db, PMO, wid, EV, data["channels"])
    collection.decide(db, PMO, wid, 1, "approve")
    with db:
        db.execute("UPDATE requests SET " + change)
    with pytest.raises(PermissionError):
        collection.decide(db, PMO, wid, 1, "send")


@pytest.mark.parametrize("change", [dict(sender="gamma-cost"), dict(project=BETA), dict(currency="EUR"),
                                    dict(period="2026-10"), dict(channel="Outlook"), dict(fields=[EV]),
                                    dict(attachment="../unsafe"), dict(duplicate=True)])
def test_ineligible_reply(case, change):
    db, _, wid = case
    sent(case)
    message = dict(complete(), **change)
    if message.pop("duplicate", False):
        message["text"] += " The confirmed earned value for November 2026 is USD 490,000."
    assert collection.receive(db, PMO, wid, message) == "awaiting_response"
    assert not db.execute("SELECT 1 FROM records WHERE ref LIKE 'TEAMS-612%'").fetchone()
    assert db.execute("SELECT outcome FROM replies").fetchone()[0] != "Accepted for revalidation"


def test_second_insert_rolls_back_entire_bundle(case):
    db, _, wid = case
    sent(case)
    db.execute("""CREATE TRIGGER fail_second BEFORE INSERT ON records WHEN NEW.ref='TEAMS-612#2'
                  BEGIN SELECT RAISE(ABORT,'test failure'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        collection.receive(db, PMO, wid, complete())
    assert not db.execute("SELECT 1 FROM records WHERE ref='TEAMS-612#1'").fetchone()
    assert not db.execute("SELECT 1 FROM replies").fetchone()
    assert collection.request(db, wid)["status"] == "sent"


def test_deputy_reply_preserves_approved_margin(case):
    db, data, wid = case
    portfolio.begin(db, data, "November 2026 portfolio margin report")
    collection.resolve(db, PMO, portfolio.workflows(db, data)[GAMMA], "revenue",
                       "close.csv!E6", "Use confirmed Finance figure")
    reports.change(db, PMO, GAMMA, "draft")
    reports.change(db, PMO, GAMMA, "review", 1)
    approved = reports.change(db, PMO, GAMMA, "approve", 1)
    sent(case)
    collection.receive(db, PMO, wid, complete())
    assert reports.get(db, PMO, GAMMA, 1) == approved


def test_active_demo(url):
    def read(kind):
        result = requests.get(url + "/api/state", params={"report_type": kind})
        assert result.ok, result.text
        return result.json()

    state = read("margin")
    assert state["summary"]["resolved"] == 4
    beta = state["summary"]["projects"][BETA]
    assert beta["gaps"]["actual_cost"] == "stale"
    assert beta["stale"]["actual_cost"][0]["ref"] == "close.csv!E4"
    state = read("evm")

    def act(action, project=GAMMA, code=200, **fields):
        nonlocal state
        body = dict(action=action, scope=project, revision=state["revision"],
                    report_type=state["report_type"], **fields)
        response = requests.post(url + "/api/action", json=body, headers={"X-PMO": "local"})
        assert response.status_code == code, response.text
        if code == 200:
            state = response.json()["data"]

    def deliver(project, field):
        act("draft", project, field=field)
        act("approve", project, version=1)
        act("send", project, version=1)

    def approve():
        for decision in ("draft", "review", "approve"):
            act("report", "portfolio", decision=decision, version=1)

    def export(scope):
        return requests.get(url + f"/api/report/{scope}/1",
                            params=dict(run=state["token"], format="json")).json()

    initial = state["summary"]
    assert initial["resolved"] == 9 and initial["totals"] is None
    gamma = initial["projects"][GAMMA]
    assert gamma["gaps"] == {EV: "stale", AC: "conflict"}
    assert gamma["state"] == "awaiting_request_approval"
    assert gamma["proposed_requests"] == {"gamma-deputy": [EV, AC]}
    assert gamma["routing"][EV]["role"] == "Deputy Delivery Lead"
    assert initial["projects"][BETA]["field_status"][EV] == "awaiting_confirmation"
    deliver(GAMMA, EV)
    assert len(state["requests"]) == 1 and state["requests"][0]["item_count"] == 2
    act("reply", ref="evm-gamma", code=409)
    act("reply", ref="gamma-partial")
    assert state["summary"]["resolved"] == 9 and state["requests"][0]["status"] == "sent"
    assert "actual cost to date" in state["inbox"][0]["outcome"]
    assert not any(e["ref"].startswith("TEAMS-611") for e in state["evidence"])
    act("reply", ref="gamma-complete")
    gamma = state["summary"]["projects"][GAMMA]
    assert state["summary"]["resolved"] == 10 and gamma["gaps"] == {AC: "conflict"}
    assert gamma["state"] == "awaiting_conflict_resolution" and not gamma["proposed_requests"]
    act("draft", field=AC, code=409)
    assert gamma["references"][EV]["470000.00"] == ["TEAMS-612#1"]
    assert gamma["references"][AC]["455000.00"] == ["GAM-AC-455"]
    assert set(gamma["references"][AC]["520000.00"]) == {"TEAMS-612#2", "evm_close.csv!E13"}
    act("resolve", field=AC, ref="TEAMS-612#2", text="Deputy confirms the reconciled cumulative ledger")
    assert state["summary"]["resolved"] == 11
    deliver(BETA, EV)
    act("reply", BETA, ref="evm-wrong-month")
    assert state["summary"]["resolved"] == 11
    act("reply", BETA, ref="evm-beta")
    assert state["summary"]["resolved"] == 12 and state["summary"]["hidden_issues"] == [BETA]
    approve()
    approved = export("evm:portfolio")
    assert approved["current"] and approved["status"] == "approved"
    totals = approved["facts"]["totals"]
    print("EVM", totals)
    assert [totals[k] for k in ("spi", "cpi", "eac", "vac", "status")] == [
        "0.915", "0.908", "3414809.59", "-314809.59", "Amber"]
    state = read("margin")
    deliver(BETA, "actual_cost")
    act("reply", BETA, ref="beta")
    deliver(GAMMA, "revenue")
    act("reply", ref="gamma")
    act("resolve", field="revenue", ref="MAIL-312", text="Finance confirmed change order")
    assert state["summary"]["resolved"] == 6
    approve()
    margin = export("portfolio")
    print("Margin", margin["facts"]["totals"])
    assert margin["facts"]["totals"]["margin_pct"] == "16.00"
    assert export("evm:portfolio") == approved
    assert read("evm")["summary"]["resolved"] == 12
    assert export("portfolio") == margin
