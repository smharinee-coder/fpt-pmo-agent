"""All Microsoft responses in these tests are simulated. Never contact a tenant."""
import json
import sys
import sqlite3
from contextlib import closing
from unittest.mock import Mock
from uuid import uuid4

import pytest
import requests

from app import copilot, workflow, workiq
from app.copilot import Copilot, evaluate, scenario
from app.planner import MockModel, ProviderError
from app.storage import connect


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def stop(*args, **kwargs):
        pytest.fail("Unexpected network access")
    monkeypatch.setattr(requests.Session, "request", stop)


@pytest.fixture
def ids(monkeypatch):
    tenant, app, user = [str(uuid4()) for _ in range(3)]
    monkeypatch.setenv("PMO_TENANT_ID", tenant)
    monkeypatch.setenv("PMO_CLIENT_ID", app)
    monkeypatch.setenv("PMO_TEST_USER_OID", user)
    monkeypatch.setenv("PMO_SYNTHETIC_ISOLATION", "confirmed")
    return tenant, app, user


def test_no_isolation_no_sign_in(ids, monkeypatch):
    monkeypatch.delenv("PMO_SYNTHETIC_ISOLATION")
    with pytest.raises(ProviderError, match="ISOLATION"):
        workiq.sign_in()


@pytest.mark.parametrize("wrong", [None, "tid", "oid"])
def test_delegated_sign_in(monkeypatch, ids, wrong):
    tenant, app, user = ids
    claims = {"tid": tenant, "oid": user}
    if wrong:
        claims[wrong] = str(uuid4())
    public = Mock()
    public.return_value.acquire_token_interactive.return_value = {
        "id_token_claims": claims, "access_token": "test-only"}
    monkeypatch.setattr(workiq.msal, "PublicClientApplication", public)
    if wrong:
        with pytest.raises(ProviderError, match="isolated"):
            workiq.sign_in()
    else:
        assert isinstance(workiq.sign_in(), workiq.WorkIQ)
    assert public.call_args.kwargs["authority"].endswith(tenant)
    call = public.return_value.acquire_token_interactive.call_args
    assert call.kwargs["scopes"] == [workiq.SCOPE]


def response(status, data):
    return Mock(status_code=status, text=json.dumps(data), json=Mock(return_value=data))


def test_workiq_transport(monkeypatch):
    post = Mock(side_effect=[response(201, {"id": "abc-1"}),
                             response(200, {"messages": [{"text": "prompt"}, {"text": "reply"}]})])
    monkeypatch.setattr(requests, "post", post)
    assert workiq.WorkIQ("token").ask("prompt") == "reply"
    create, chat = post.call_args_list
    assert create.args == (workiq.BASE,) and create.kwargs["json"] == {}
    assert chat.args == (workiq.BASE + "/abc-1/chat",)
    assert not chat.kwargs["allow_redirects"]
    assert chat.kwargs["headers"]["Authorization"] == "Bearer token"
    body = chat.kwargs["json"]
    assert body["locationHint"]["timeZone"] == "Asia/Bangkok"
    assert body["contextualResources"]["webContext"]["isWebEnabled"] is False


@pytest.mark.parametrize("failure", [
    response(302, {}), response(401, {}), response(403, {}),
    response(429, {"error": "QuotaExhausted"}), response(201, {"id": "../bad"}),
    requests.Timeout("private content")
])
def test_provider_errors_do_not_leak_data(failure, monkeypatch):
    monkeypatch.setattr(requests, "post", Mock(side_effect=[failure]))
    with pytest.raises(ProviderError) as error:
        workiq.WorkIQ("private content").ask("private content")
    assert "private content" not in str(error.value)


@pytest.mark.parametrize("source", ["work", "model"])
def test_external_attribution_stops(monkeypatch, source):
    message = {"text": "{}", "attributions": [{"attributionSource": source}]}
    monkeypatch.setattr(requests, "post", Mock(side_effect=[
        response(201, {"id": "abc"}), response(200, {"messages": [message]})]))
    with pytest.raises(ProviderError, match="grounding"):
        workiq.WorkIQ("token").ask("prompt")


INTENT = {"project": "Project Alpha", "period": "2026-11", "goal": "margin"}
REQUIRE = {"tool": "requirements"}
JIRA = {"tool": "retrieve", "source": "jira"}
COST = {"estimate": "80000.00", "actual": "78000.00"}
PREVIEW = {"text": "For {project} in {period}, illustrative margin was {margin} or {percent}."}


class Script:
    def __init__(self, db, replies):
        self.db = db
        self.replies = iter(replies)
        self.views = []

    def ask(self, prompt):
        assert not self.db.in_transaction
        self.views.append(json.loads(prompt.split("\nInput: ")[1]))
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)


@pytest.mark.parametrize("case,replies,expected", [
    ("ambiguous", [{"goal": "clarify"}, {"tool": "clarify"}], "awaiting_clarification"),
    ("mixed", [INTENT, COST, REQUIRE, JIRA, {"tool": "retrieve", "source": "message"},
               {"tool": "calculate"}, PREVIEW], "metrics_ready"),
    ("missing", [INTENT, REQUIRE, JIRA, {"tool": "owner", "field": "actual_cost"},
                 {"tool": "request_approval"},
                 {"text": "Please confirm {field} for {project} in {period}."}],
     "awaiting_request_approval"),
    ("conflict", [INTENT, REQUIRE, JIRA, {"tool": "retrieve", "source": "document"},
                  {"tool": "review_conflict"}], "awaiting_conflict_resolution"),
])
def test_simulated_flow(case, replies, expected):
    data = scenario(case)
    with closing(connect(":memory:", data)) as db:
        script = Script(db, replies)
        wid, state = evaluate(db, data, case, Copilot(script, db))
        assert state == expected
        rows = db.execute("SELECT latency_ms,outcome FROM inference").fetchall()
        assert len(rows) == len(replies)
        assert all(ms >= 0 and outcome == "accepted" for ms, outcome in rows)
        ctx = workflow.load(db, "pmo", wid)[-1]
        last = json.loads(workflow.history(db, "pmo", wid)[-1][3])
        if case == "mixed":
            assert script.views[4]["gaps"] == {"actual_cost": "missing"}
            assert script.views[5]["gaps"] == {}
            assert ctx["metrics"]["percent"] == "22.00"
            assert "22000.00 USD" in last["summary"]
        if case == "missing":
            assert ctx["owners"] == {"actual_cost": "delivery"}
            assert last["status"] == "unapproved"
        print("SIMULATED", case, state, len(rows), "responses")


@pytest.mark.parametrize("bad", [
    {"tool": "send"}, {"tool": "requirements", "viewer": "admin"},
    {"tool": "calculate"}, '{"tool":"calculate","tool":"requirements"}',
    "prose", ProviderError("Work IQ HTTP 403")
])
def test_invalid_action_or_outage_never_falls_back(bad):
    data = scenario("missing")
    with closing(connect(":memory:", data)) as db:
        model = Copilot(Script(db, [INTENT, bad]), db)
        wid, state = evaluate(db, data, "missing", model)
        assert state == "blocked"
        assert len(workflow.history(db, "pmo", wid)) == 1
        outcome, result = db.execute("SELECT outcome,result FROM inference WHERE task='action'").fetchone()
        assert outcome == ("unavailable" if isinstance(bad, Exception) else "invalid")
        if isinstance(bad, dict):
            assert json.loads(result) == {"rejected_tool": bad["tool"] if bad["tool"] != "send" else "unknown"}
        else:
            assert result is None


def test_estimate_cannot_become_actual():
    data = scenario("mixed")
    with closing(connect(":memory:", data)) as db:
        model = Copilot(Script(db, [INTENT, dict(COST, actual="80000.00")]), db)
        with pytest.raises(ProviderError, match="costs"):
            evaluate(db, data, "mixed", model)
        assert db.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 1


def test_cannot_invent_reporting_period():
    data = scenario("ambiguous")
    with closing(connect(":memory:", data)) as db:
        with pytest.raises(ProviderError, match="intent"):
            evaluate(db, data, "ambiguous", Copilot(Script(db, [INTENT]), db))


def test_draft_must_use_backend_values():
    with closing(connect(":memory:", scenario("mixed"))) as db:
        model = Copilot(Script(db, [{"text": "Margin increased to 99%."}]), db)
        with pytest.raises(ProviderError):
            model.preview("metrics_ready", "Project Alpha",
                          {"period": "2026-11", "metrics": {"margin": "1", "percent": "1"}})


def test_permission_revoked_during_inference():
    with closing(connect(":memory:", scenario("mixed"))) as db:
        wid = workflow.start(db, "pmo", "P001", "Project Alpha margin November 2026")

        class Revoke:
            def propose(self, observation):
                with db:
                    db.execute("DELETE FROM access")
                return MockModel().propose(observation)

        with pytest.raises(PermissionError):
            workflow.step(db, "pmo", wid, Revoke())
        assert not db.execute("SELECT * FROM steps").fetchall()


def test_cli_through_simulated_entra_and_workiq(ids, monkeypatch, tmp_path, capsys):
    tenant, _, user = ids
    public = Mock()
    public.return_value.acquire_token_interactive.return_value = {
        "id_token_claims": {"tid": tenant, "oid": user}, "access_token": "fake-bearer"}
    monkeypatch.setattr(workiq.msal, "PublicClientApplication", public)
    monkeypatch.setattr(copilot, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["app.copilot", "--case", "mixed"])
    replies = [INTENT, COST, REQUIRE, JIRA, {"tool": "retrieve", "source": "message"},
               {"tool": "calculate"}, PREVIEW]
    http = []
    for i, item in enumerate(replies):
        http.extend([response(201, {"id": f"conversation-{i}"}),
                     response(200, {"messages": [{"text": json.dumps(item)}]})])
    post = Mock(side_effect=http)
    monkeypatch.setattr(requests, "post", post)
    copilot.main()
    assert post.call_count == 14
    output = capsys.readouterr().out
    assert "UNAPPROVED PREVIEW" in output and "22.00%" in output
    assert "fake-bearer" not in output
    path, = (tmp_path / "data").glob("*.db")
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT state FROM workflows").fetchone() == ("metrics_ready",)
        assert db.execute("SELECT COUNT(*) FROM inference").fetchone() == (7,)
        assert "fake-bearer" not in "".join(db.iterdump())


def test_source_changed_while_waiting_for_inference():
    with closing(connect(":memory:", scenario("missing"))) as db:
        wid = workflow.start(db, "pmo", "P001", "Project Alpha margin November 2026")
        workflow.step(db, "pmo", wid, MockModel())

        class Change:
            def propose(self, observation):
                with db:
                    db.execute("DELETE FROM records")
                return MockModel().propose(observation)

        assert workflow.step(db, "pmo", wid, Change()) == "blocked"
        assert "Source data changed" in workflow.history(db, "pmo", wid)[-1][3]
