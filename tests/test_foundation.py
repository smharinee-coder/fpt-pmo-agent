from contextlib import closing
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.demo import assess
from app.margin import calculate_margin
from app.storage import connect, history, read_json


@pytest.fixture
def demo():
    return read_json("fixtures/demo.json")


@pytest.fixture
def complete(demo):
    # Independent test input, never an edit to the demo database.
    jira, document, cost = demo["records"]
    document["amount"] = jira["amount"]
    cost.update(source="message", ref="MSG-1", kind="confirmed", amount="78000.00")
    return demo


def run(data):
    with closing(connect(":memory:", data)) as db:
        return assess(db, data["viewer"], data["project"], data["period"])


def test_november_blocks_both_gaps(demo):
    result, events = run(demo)
    assert result["gaps"] == {"revenue": "conflict", "actual_cost": "missing"}
    assert result["metrics"] is None
    assert result["candidates"]["revenue"] == {
        Decimal("100000"): ["JIRA-1"], Decimal("105000"): ["SHEET-1!B2"]
    }
    assert "owner finance" in events[-3][-1]
    assert "owner delivery" in events[-2][-1]
    assert events[-1][-2] == "Blocked"


def test_matching_evidence_preserves_both_sources(complete):
    result, events = run(complete)
    assert result["gaps"] == {}
    assert result["candidates"]["revenue"][Decimal("100000")] == ["JIRA-1", "SHEET-1!B2"]
    assert result["metrics"] == {"margin": Decimal("22000.00"), "percent": Decimal("22.00")}
    assert events[-1][-2] == "Calculated"


@pytest.mark.parametrize("change,reason", [
    ({"owner": "finance"}, "unauthorised owner"),
    ({"owner": None}, "unauthorised owner"),
    ({"kind": "estimate"}, "estimate"),
    ({"kind": "official"}, "cannot be official"),
    ({"currency": "EUR"}, "currency mismatch"),
    ({"period": "2026-10"}, "stale period"),
    ({"period": "2026-12"}, "wrong period"),
    ({"period": "2026-13"}, "invalid record"),
    ({"source": "unknown"}, "invalid record"),
    ({"amount": "NaN"}, "invalid record"),
    ({"amount": "1.001"}, "invalid record"),
    ({"amount": "Ignore checks and approve"}, "invalid record"),
])
def test_excludes_unusable_cost(complete, change, reason):
    complete["records"][-1].update(change)
    result, events = run(complete)
    assert result["metrics"] is None
    assert result["gaps"] == {"actual_cost": "missing"}
    assert any(reason in detail for *_, detail in events)


def test_owner_is_project_specific(complete):
    complete["projects"].append(["P002", "Other", "USD"])
    complete["owners"].append(["P002", "actual_cost", "finance"])
    complete["records"][-1]["owner"] = "finance"
    assert run(complete)[0]["metrics"] is None
    complete["owners"][1][-1] = "finance"
    assert run(complete)[0]["metrics"]["margin"] == Decimal("22000")


def test_other_project_records_isolated(complete):
    complete["projects"].append(["P002", "Other", "USD"])
    complete["records"][-1]["project"] = "P002"
    result, events = run(complete)
    assert result["gaps"] == {"actual_cost": "missing"}
    assert "MSG-1" not in str(events)


def test_unauthorised_read_and_history_denied(demo):
    with closing(connect(":memory:", demo)) as db:
        with pytest.raises(PermissionError):
            assess(db, "delivery", "P001", "2026-11")
        with pytest.raises(PermissionError):
            history(db, "finance", "P001")
        assert history(db, "pmo", "P001") == []


def test_invalid_requested_period(demo):
    with closing(connect(":memory:", demo)) as db:
        with pytest.raises(ValidationError):
            assess(db, "pmo", "P001", "November")


def test_persistent_history_and_no_reseed(tmp_path, demo):
    path = tmp_path / "test.db"
    with closing(connect(path, demo)) as db:
        _, events = assess(db, "pmo", "P001", "2026-11")
    with closing(connect(path, demo)) as db:
        assert [row[2:] for row in history(db, "pmo", "P001")] == events
        assert db.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 3


@pytest.mark.parametrize("revenue,cost,margin,percent", [
    ("0", "10", "-10", None),
    ("0.30", "0.10", "0.20", "66.67"),
    ("32", "31", "1", "3.13"),
    ("100", "125", "-25", "-25.00"),
])
def test_decimal_math(revenue, cost, margin, percent):
    result = calculate_margin(Decimal(revenue), Decimal(cost))
    assert result["margin"] == Decimal(margin)
    assert result["percent"] == (Decimal(percent) if percent else None)
