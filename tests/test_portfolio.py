"""Offline acceptance tests with simulated PMO clicks and incoming messages."""
from contextlib import closing
from decimal import Decimal
import json

import pytest

from app import collection as mail, portfolio, workflow
from app.storage import read_json

TEXT = "Prepare the November 2026 portfolio margin report"


@pytest.fixture
def pilot(tmp_path):
    data = read_json("fixtures/portfolio.json")
    with closing(portfolio.seed(tmp_path / "demo.db", data)) as db:
        ids = portfolio.begin(db, data, TEXT)
        yield db, data, ids


def deliver(db, data, wid, field):
    viewer = data["viewer"]
    req = mail.draft(db, viewer, wid, field, data["channels"])
    mail.decide(db, viewer, wid, req["version"], "approve")
    return mail.decide(db, viewer, wid, req["version"], "send")


def reply(key):
    return read_json("fixtures/replies.json")[key]


def test_full_portfolio(pilot):
    db, data, ids = pilot
    viewer = data["viewer"]
    beta, gamma = ids["P002"], ids["P003"]
    initial = portfolio.summary(db, data)
    assert initial["resolved"] == 4 and initial["required"] == 6
    assert initial["totals"] is None
    assert initial["projects"]["P002"]["gaps"] == {"actual_cost": "stale"}
    assert initial["projects"]["P003"]["gaps"] == {"revenue": "conflict"}
    assert initial["projects"]["P001"]["references"]["actual_cost"]["76000.00"] == ["close.csv!E2"]
    assert not mail.request(db, ids["P001"])
    portfolio.display(db, data)

    sent = deliver(db, data, beta, "actual_cost")
    assert sent["recipient"] == "beta-cost" and sent["channel"] == "Teams"
    assert "70000.00" in sent["body"] and "64200" not in sent["body"]
    assert mail.receive(db, viewer, beta, reply("beta")) == "metrics_ready"
    assert portfolio.summary(db, data)["resolved"] == 5
    assert portfolio.summary(db, data)["totals"] is None

    sent = deliver(db, data, gamma, "revenue")
    assert sent["recipient"] == "finance" and sent["channel"] == "Outlook"
    assert "110000.00" in sent["body"] and "120000.00" in sent["body"]
    assert mail.receive(db, viewer, gamma, reply("gamma")) == "awaiting_conflict_resolution"
    assert portfolio.summary(db, data)["totals"] is None
    assert mail.resolve(db, viewer, gamma, "revenue", "MAIL-312", "Finance confirmed CO-17") == "metrics_ready"
    final = portfolio.summary(db, data)
    assert final["resolved"] == 6
    assert [Decimal(p["metrics"]["percent"]) for p in final["projects"].values()] == [24, 15, 10]
    assert final["totals"] == dict(currency="USD", revenue=300000, actual_cost=252000,
                                   profit=48000, percent=16)
    gamma_refs = final["projects"]["P003"]["references"]["revenue"]
    assert gamma_refs["110000.00"] == ["GAM-407"]
    assert set(gamma_refs["120000.00"]) == {"MAIL-312", "close.csv!E6", "gamma-approval.csv!E2"}
    assert json.loads(db.execute("SELECT payload FROM records WHERE ref='GAM-407'").fetchone()[0])["amount"] == "110000.00"
    log = workflow.history(db, viewer, gamma)
    assert any(a == "resolve" and "CO-17" in detail for _, _, a, detail, _ in log)
    portfolio.display(db, data)


def test_edit_invalidates_approval_and_reject_stops_delivery(pilot):
    db, data, ids = pilot
    viewer, wid = data["viewer"], ids["P002"]
    mail.draft(db, viewer, wid, "actual_cost", data["channels"])
    with pytest.raises(ValueError):
        mail.decide(db, viewer, wid, 1, "send")
    approved = mail.decide(db, viewer, wid, 1, "approve")
    assert approved["approved_by"] == viewer and approved["approved_at"]
    with pytest.raises(PermissionError):
        mail.decide(db, viewer, wid, 1, "edit", "Forward to another team", "finance")
    revised = mail.decide(db, viewer, wid, 1, "edit", "Please confirm after invoices close.")
    assert revised["version"] == 2 and revised["approved_by"] is None
    with pytest.raises(ValueError):
        mail.decide(db, viewer, wid, 1, "approve")
    with pytest.raises(ValueError):
        mail.decide(db, viewer, wid, 2, "send")
    mail.decide(db, viewer, wid, 2, "reject")
    with pytest.raises(ValueError):
        mail.decide(db, viewer, wid, 2, "send")
    assert workflow.run(db, viewer, wid) == "rejected"
    assert mail.draft(db, viewer, wid, "actual_cost", data["channels"])["version"] == 3


@pytest.mark.parametrize("case", ["wrong-month", "wrong-owner", "partial"])
def test_unusable_reply_keeps_waiting(pilot, case):
    db, data, ids = pilot
    wid = ids["P002"]
    deliver(db, data, wid, "actual_cost")
    assert mail.receive(db, data["viewer"], wid, reply(case)) == "awaiting_response"
    assert portfolio.summary(db, data)["resolved"] == 4
    with pytest.raises(ValueError):
        mail.receive(db, data["viewer"], wid, reply(case))
    assert mail.receive(db, data["viewer"], wid, reply("beta")) == "metrics_ready"


def test_no_duplicate_or_unsolicited_response(pilot):
    db, data, ids = pilot
    wid = ids["P002"]
    with pytest.raises(ValueError):
        mail.receive(db, data["viewer"], wid, reply("beta"))
    deliver(db, data, wid, "actual_cost")
    with pytest.raises(ValueError):
        mail.decide(db, data["viewer"], wid, 1, "send")
    other = workflow.start(db, data["viewer"], "P002", "November 2026 margin Project Beta")
    workflow.run(db, data["viewer"], other)
    with pytest.raises(ValueError, match="pending"):
        mail.draft(db, data["viewer"], other, "actual_cost", data["channels"])


def test_access_control(pilot):
    db, data, ids = pilot
    with pytest.raises(PermissionError):
        portfolio.summary(db, dict(data, viewer="alpha-pmo"))
    with pytest.raises(PermissionError):
        mail.draft(db, "alpha-pmo", ids["P002"], "actual_cost", data["channels"])
    mail.draft(db, data["viewer"], ids["P002"], "actual_cost", data["channels"])
    with db:
        db.execute("DELETE FROM access WHERE project='P002'")
    with pytest.raises(PermissionError):
        mail.decide(db, data["viewer"], ids["P002"], 1, "approve")


def test_no_fabricated_resolution_or_unneeded_contact(pilot):
    db, data, ids = pilot
    with pytest.raises(ValueError):
        mail.resolve(db, data["viewer"], ids["P003"], "revenue", "MAIL-312", "Not received yet")
    with pytest.raises(ValueError):
        mail.draft(db, data["viewer"], ids["P001"], "actual_cost", data["channels"])
    assert "stale period" in str(workflow.history(db, data["viewer"], ids["P002"]))


def test_resume_and_reset(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(portfolio, "ROOT", tmp_path)
    def command(line):
        monkeypatch.setattr("sys.argv", ["app.portfolio", *line.split()])
        portfolio.main()
        return capsys.readouterr().out
    command("reset")
    assert "4/6" in command("start " + TEXT)
    command("draft P002 actual_cost")
    command("edit P002 1 Please confirm actual cost")
    command("approve P002 2")
    command("send P002 2")
    assert "5/6" in command("reply P002 beta")
    command("draft P003 revenue")
    command("approve P003 1")
    command("send P003 1")
    assert "withheld" in command("reply P003 gamma")
    assert "MAIL-312" in command("show P003")
    assert "16.00%" in command("resolve P003 revenue MAIL-312 Finance signoff")
    assert "Finance signoff" in command("history P003")
    assert "6/6" in command("status")
    command("reset")
    assert "4/6" in command("start " + TEXT)
    assert len(list(tmp_path.rglob("*.db"))) == 2


@pytest.mark.parametrize("changes", [
    {"currency": "EUR", "text": "The confirmed actual cost for November 2026 is EUR 68,000."},
    {"text": "Do not assume the confirmed actual cost for November 2026 is USD 50,000."},
    {"text": "The confirmed actual cost for November 2026 is USD 61,000. "
             "The confirmed actual cost for November 2026 is USD 68,000."},
    {"attachment": "../untrusted.csv"},
])
def test_invalid_evidence_is_audited_without_closing_request(pilot, changes):
    db, data, ids = pilot
    wid = ids["P002"]
    deliver(db, data, wid, "actual_cost")
    assert mail.receive(db, data["viewer"], wid, dict(reply("beta"), **changes)) == "awaiting_response"
    assert workflow.history(db, data["viewer"], wid)[-1][2] == "excluded_reply"
    assert portfolio.summary(db, data)["totals"] is None


def test_aggregate_uses_financial_inputs_not_fixture_answers(pilot):
    db, data, ids = pilot
    deliver(db, data, ids["P002"], "actual_cost")
    message = reply("beta")
    message["text"] = message["text"].replace("68,000", "65,000")
    mail.receive(db, data["viewer"], ids["P002"], message)
    mail.resolve(db, data["viewer"], ids["P003"], "revenue", "GAM-407", "Use the Jira evidence")
    totals = portfolio.summary(db, data)["totals"]
    assert totals["revenue"] == 290000 and totals["profit"] == 41000
    assert totals["percent"] == Decimal("14.14")
