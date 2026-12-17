"""Local HTTP contract tests. Uses a temporary directory and an ephemeral loopback port."""
from threading import Thread
import socket
from time import sleep

import pytest
import requests
import uvicorn

from app.dashboard import create_app


@pytest.fixture
def url(tmp_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(create_app(tmp_path), log_level="error"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                sleep(.02)
            assert server.started
            yield "http://127.0.0.1:" + str(sock.getsockname()[1])
        finally:
            server.should_exit = True
            thread.join(timeout=5)


def test_api(url):
    endpoint = url + "/api/action"
    headers = {"X-PMO": "local"}
    state = requests.get(url + "/api/state").json()
    assert state["summary"]["resolved"] == 4 and state["summary"]["totals"] is None
    original = state["revision"]
    def do(action, status=200, **fields):
        nonlocal state
        body = dict(action=action, revision=state["revision"])
        body.update(fields)
        response = requests.post(endpoint, json=body, headers=headers)
        assert response.status_code == status, response.text[:300]
        if status == 200:
            state = response.json()["data"]
            return response.json()["navigation"]

    assert requests.post(endpoint, json={}).status_code == 403
    assert requests.post(endpoint, headers=dict(headers, Origin="https://example.org"), json={}).status_code == 403
    do("reset", 409)
    do("reset", 422, viewer="admin")
    do("chat", text="What information is missing?")
    assert "Project Beta" in state["chat"][-1]["answer"]
    assert do("chat", text="What needs to be resolved for Project Gamma?")["scope"] == "P003"
    do("chat", text="Generate November's portfolio margin report.")
    assert state["reports"][0]["resolved"] == 4
    do("report", decision="review", version=1)
    do("report", 409, decision="approve", version=1)
    do("report", 409, decision="release", version=1)
    do("draft", scope="P002", field="actual_cost")
    do("send", 409, scope="P002", version=1)
    do("approve", scope="P002", version=1)
    do("edit", scope="P002", version=1, text="Confirm cost")
    do("send", 409, scope="P002", version=1)
    do("reject", scope="P002", version=2)
    do("send", 409, scope="P002", version=2)
    assert requests.get(url + "/api/state").json()["requests"][0]["status"] == "rejected"
    do("reset", confirm=True)
    assert not state["requests"] and not state["reports"]
    do("chat", 409, revision=original, text="What is missing?")


def test_recalculation_from_changed_synthetic_evidence(url, monkeypatch):
    """A different reply amount, source ID and PMO selection must reach the UI and export."""
    from app import dashboard
    original = dashboard.read_json

    def alternate(path):
        data = original(path)
        if path == "fixtures/replies.json":
            data["beta"]["text"] = data["beta"]["text"].replace("68,000", "65,000")
            data["beta"]["ref"] = "TEAMS-ALT"
        return data

    monkeypatch.setattr(dashboard, "read_json", alternate)
    state = requests.get(url + "/api/state").json()

    def act(action, scope, **kwargs):
        nonlocal state
        result = requests.post(url + "/api/action", headers={"X-PMO": "local"},
                               json=dict(revision=state["revision"], action=action, scope=scope, **kwargs))
        result.raise_for_status()
        state = result.json()["data"]

    act("draft", "P002", field="actual_cost")
    act("approve", "P002", version=1)
    act("send", "P002", version=1)
    act("reply", "P002", ref="beta")
    assert state["summary"]["resolved"] == 5 and state["summary"]["totals"] is None
    assert state["summary"]["projects"]["P002"]["state"] == "metrics_ready"
    act("resolve", "P003", field="revenue", ref="GAM-407", text="Use original milestone for test")
    assert state["summary"]["resolved"] == 6
    assert float(state["summary"]["totals"]["percent"]) == 14.14
    act("report", "portfolio", decision="draft")
    payload = requests.get(url + "/api/report/portfolio/1", params=dict(run=state["token"],format="json")).json()
    assert payload["facts"]["projects"][1]["sources"]["actual_cost"] == ["TEAMS-ALT"]
    assert payload["facts"]["totals"]["profit"] == "41000.00"
    assert payload["facts"]["totals"]["margin_pct"] == "14.14"
