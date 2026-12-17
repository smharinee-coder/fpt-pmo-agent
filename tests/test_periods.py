"""Milestone 9 acceptance tests against isolated workspaces."""
from contextlib import closing

import pytest

from app import financial_history, periods, portfolio, project_data
from app.storage import read_json


@pytest.mark.parametrize("key,count,closed", [
    ("2026-01", 1, True), ("2026-11", 1, True), ("2026-Q1", 3, True),
    ("2026-Q2", 3, True), ("2026-Q3", 3, True), ("2026-Q4", 2, False), ("2026-FY", 11, False)])
def test_calendar(key, count, closed):
    context = periods.select(key)
    assert len(context.months) == count and context.closed == closed
    assert context.start <= context.cutoff <= context.end
    if not closed:
        assert "to-date" in context.label and "2026-11-30" in context.label
        with pytest.raises(ValueError):
            periods.ReportingPeriod(**dict(context.model_dump(), closed=True))


@pytest.mark.parametrize("text", ["Q1", "Q1 and Q2 2026", "2026-12", "2025-Q1", "2026", "Q5 2026"])
def test_ambiguous(text):
    with pytest.raises(ValueError):
        periods.from_text(text)


def test_retrieval_permissions():
    data = read_json("fixtures/portfolio.json")
    data.update(viewer="alpha-pmo", period="2026-Q1")
    with closing(portfolio.seed(":memory:", data)) as db:
        assert [r["id"] for r in project_data.projects(db, "alpha-pmo")] == ["P001"]
        with pytest.raises(PermissionError):
            project_data.retrieve(db, data, "P002", "tickets")
        with pytest.raises(ValueError):
            project_data.retrieve(db, dict(data, period="2026-Q2"), "P001", "tickets")
        assert project_data.retrieve(db, data, "P001", "tickets")["summary"]["completed"] == 3


def test_insufficient_coverage(monkeypatch):
    data = dict(read_json("fixtures/portfolio.json"), period="2026-Q1")
    source = financial_history.rows("financial_history.csv")
    with pytest.raises(ValueError):
        financial_history.index(source + [source[0]], "P001", ["2026-01"])
    with pytest.raises(ValueError):
        financial_history.index([dict(source[0], currency="EUR")], "P001", ["2026-01"])
    monkeypatch.setattr(financial_history, "rows", lambda _: source[3:])
    with closing(portfolio.seed(":memory:", data)) as db:
        for kind in ("margin", "evm"):
            portfolio.begin(db, data, f"2026-Q1 portfolio {kind} report")
            assert portfolio.summary(db, data, kind)["totals"] is None
