"""Acceptance checks for user-defined context against the isolated local API."""
import pytest
import requests

from test_dashboard import url


class Context:
    def __init__(self, url, project="P002", period="2026-Q3"):
        self.url = url + "/api/requirements"
        self.params = dict(project=project, period=period)
        self.refresh()

    def refresh(self):
        response = requests.get(self.url, params=self.params)
        assert response.ok, response.text
        self.data = response.json()

    def act(self, action, code=200, **kwargs):
        body = dict(self.params, revision=self.data["revision"], action=action, **kwargs)
        result = requests.post(self.url, json=body, headers={"X-PMO": "local"})
        assert result.status_code == code, result.text
        if code == 200:
            self.data = result.json()
        return self.data

    def create(self, topic, **kwargs):
        return self.act("create", topic=topic, **kwargs)["requirements"][-1]["id"]

    def deliver(self, *ids):
        req = self.act("draft", ids=list(ids))["requests"][-1]
        key = dict(request_id=req["id"], version=req["version"])
        self.act("approve", **key)
        self.act("send", **key)
        return key


def test_recommendations(url):
    client = Context(url)
    rec = next(r for r in client.data["recommendations"] if r["topic"] == "effort")
    assert all(x in rec["observed"] for x in ("1920", "2112", "+192", "10.00%"))
    assert "unknown" in rec["unknown"] and rec["refs"]
    client.act("question", topic="effort")
    client.act("dismiss", topic="effort")
    client.refresh()
    assert client.data["recommendations"][0]["status"] == "dismissed"
    assert client.data["readiness"]["required"] == 0
    gamma = Context(url, "P003", "2026-11")
    recovery = next(r for r in gamma.data["recommendations"] if r["topic"] == "recovery")
    assert "6 days" in recovery["observed"]
    gamma.create("recovery")
    route = gamma.data["requirements"][0]["route"]
    assert route["acting_contact"] == "gamma-deputy" and route["accountable_owner"] == "gamma-cost"


@pytest.mark.parametrize("topic", ["actual_hours", "acceptance"])
def test_local_evidence(url, topic):
    client = Context(url, "P001")
    key = client.create(topic, classification="required")
    item = client.data["requirements"][0]
    assert item["status"] == "awaiting_pmo_acceptance" and item["source"]
    assert item["finding"]["availability"] == "existing_evidence"
    client.act("draft", ids=[key], code=409)
    client.act("accept", ids=[key])
    assert client.data["readiness"]["accepted"] == 1 and not client.data["requests"]


def test_custom_and_bundle(url):
    client = Context(url)
    ids = [client.create("custom", title="Explain integration staffing", categories=["weekly"]),
           client.create("custom", title="Supply additional review hours", kind="number", unit="hours")]
    assert client.data["requirements"][0]["status"] == "needs_clarification"
    client.act("draft", ids=ids, code=403)
    client.act("assign", ids=ids, text="gamma-deputy", code=403)
    client.act("assign", ids=ids, text="beta-lead")
    key = client.deliver(*ids)
    client.act("draft", ids=[ids[1]], code=409)
    assert client.data["requests"][0]["fields"] == ids
    answers = {ids[0]: dict(kind="text", value="Fictional lead reports extra staffing for the handover review."),
               ids[1]: dict(kind="number", value="8", unit="days")}
    reply = dict(key, ref="LOCAL-01", sender="beta-lead", answers=answers, **client.params)
    client.act("reply", **key, response=reply)
    assert all(r["status"] == "awaiting_response" for r in client.data["requirements"])
    answers[ids[1]]["unit"] = "hours"
    client.act("reply", **key, response=dict(reply, ref="LOCAL-02", version=99))
    assert "Incorrect" in client.data["responses"][-1]["outcome"]
    client.act("reply", **key, response=dict(reply, ref="LOCAL-03"))
    assert all(r["status"] == "awaiting_pmo_acceptance" for r in client.data["requirements"])


def test_request_controls(url):
    client = Context(url)
    rid = client.create("effort")
    req = client.act("draft", ids=[rid])["requests"][0]
    key = dict(request_id=req["id"], version=1)
    client.act("send", code=409, **key)
    client.act("approve", **key)
    client.act("edit", **key, text=req["body"] + " Thank you.")
    client.act("send", code=409, **key)
    key["version"] = 2
    client.act("send", code=409, **key)
    client.act("approve", **key)
    client.act("send", **key)
    client.act("send", code=409, **key)
    for bad in ("wrong-period", "wrong-project", "wrong-sender", "ambiguous", "adversarial"):
        client.act("reply", fixture=bad, **key)
        assert client.data["requirements"][0]["status"] == "awaiting_response"
        assert client.data["requirements"][0]["evidence"] is None
    assert len(client.data["responses"]) == 5
    client.act("reply", fixture="effort", **key)
    client.act("decline", ids=[rid], text="Please distinguish test work from handover.")
    assert client.data["requirements"][0]["status"] == "rejected"
    key = client.deliver(rid)
    client.act("reply", fixture="effort", **key)
    client.act("clarify", ids=[rid], text="Supply a breakdown.")
    client.act("draft", ids=[rid])
    assert client.data["requests"][-1]["status"] == "draft"
    assert "Supply a breakdown" in client.data["requests"][-1]["body"]
    assert len(client.data["responses"]) == 7


def test_acceptance_q4(url):
    client = Context(url, period="2026-Q4")
    rid = client.create("custom", title="Obtain a customer sign-off reference for the Q4 handover",
                        reason="Document the reporting cutoff", classification="required")
    assert "absent" in client.data["requirements"][0]["finding"]["observed"]
    key = client.deliver(rid)
    client.act("reply", fixture="acceptance", **key)
    assert client.data["readiness"]["accepted"] == 0
    client.act("accept", ids=[rid])
    assert client.data["readiness"]["accepted"] == 1
    assert client.data["requirements"][0]["evidence"]["value"] == "SYN-ACCEPT-BETA-2026-Q4-1130"


def test_source_checks_and_access(url):
    client = Context(url, period="2026-11")
    client.create("custom", title="Explain outstanding vendor reconciliation",
                  categories=["financial", "weekly"])
    sources = client.data["requirements"][0]["finding"]["inspections"]
    assert sources["financial"]["gaps"]["actual_cost"] == "stale"
    assert "close.csv!E4" in str(sources["financial"]["checks"])
    assert requests.get(client.url, params={"project": "P999"}).status_code == 403
    client.act("create", topic="effort", code=422, viewer="alpha-pmo")


def test_wrong_requirement_isolated(url):
    client = Context(url)
    rid = client.create("effort")
    key = client.deliver(rid)
    envelope = dict(key, sender="beta-lead", ref="UNRELATED",
                    answers={"other": dict(kind="text", value="This is an unrelated synthetic explanation.")},
                    **client.params)
    client.act("reply", response=envelope, **key)
    assert client.data["requirements"][0]["status"] == "awaiting_response"
    assert "Incorrect" in client.data["responses"][0]["outcome"]
    other = Context(url, project="P001")
    other.act("reply", fixture="effort", code=409, **key)
    assert not other.data["responses"]
