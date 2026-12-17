"""Upward workflow on isolated copies of the three-project portfolio."""
import json
import sys
from contextlib import closing
from decimal import Decimal

import pytest

from app import collection, portfolio, report, report_output, reports
from app.storage import read_json

PMO = "portfolio-pmo"
ALL = "portfolio"


@pytest.fixture
def run(tmp_path):
    data = read_json("fixtures/portfolio.json")
    path = tmp_path / "data" / "portfolio" / "run-test.db"
    path.parent.mkdir(parents=True)
    with closing(portfolio.seed(path, data)) as db:
        reports.setup(db)
        portfolio.begin(db, data, "November 2026 portfolio margin report")
        yield db


def collect(db, project, field, key, amount=None):
    data = read_json("fixtures/portfolio.json")
    wid = portfolio.workflows(db, data)[project]
    req = collection.draft(db, PMO, wid, field, data["channels"])
    for action in ["approve", "send"]:
        collection.decide(db, PMO, wid, req["version"], action)
    reply = read_json("fixtures/replies.json")[key]
    if amount:
        reply["text"] = reply["text"].replace("68,000", amount)
    collection.receive(db, PMO, wid, reply)
    return wid


def approve(db, scope, version):
    reports.change(db, PMO, scope, "review", version)
    return reports.change(db, PMO, scope, "approve", version)


def test_upward_workflow(run, tmp_path):
    db = run
    first = reports.change(db, PMO, ALL, "draft")
    assert first.facts.resolved == 4 and first.facts.required == 6
    assert first.facts.totals is None and first.facts.calculation == "margin_v1"
    assert first.facts.projects[1].figures.actual_cost is None
    assert first.facts.projects[2].figures.revenue is None
    assert first.facts.projects[2].gaps == {"revenue": "conflict"}
    print("v1 |", first.facts.commentary)
    with pytest.raises(ValueError, match="Incomplete"):
        approve(db, ALL, 1)

    collect(db, "P002", "actual_cost", "beta")
    second = reports.change(db, PMO, ALL, "draft")
    assert second.facts.resolved == 5 and second.facts.totals is None
    print("v2 |", second.facts.commentary)
    wid = collect(db, "P003", "revenue", "gamma")
    assert reports.snapshot(db, PMO, ALL).totals is None
    with pytest.raises(ValueError, match="changed"):
        reports.change(db, PMO, ALL, "review", 2)
    collection.resolve(db, PMO, wid, "revenue", "MAIL-312", "Finance verified CO-17")

    final = reports.change(db, PMO, ALL, "draft")
    assert final.version == 3 and final.facts.resolved == 6
    assert final.facts.totals.model_dump() == dict(revenue=300000, actual_cost=252000,
                                                    profit=48000, margin_pct=16)
    assert [p.figures.margin_pct for p in final.facts.projects] == [24, 15, 10]
    gamma = final.facts.projects[-1]
    assert gamma.decisions[0].reason == "Finance verified CO-17"
    assert "GAM-407" not in gamma.sources["revenue"]
    assert "MAIL-312" in gamma.sources["revenue"]
    assert gamma.candidates["revenue"]["110000.00"] == ["GAM-407"]
    assert approve(db, ALL, 3).status == "approved"
    result = reports.change(db, PMO, ALL, "release", 3)
    print("v3 |", result.facts.commentary, "|", result.status, "(simulation)")
    assert [e.status for e in result.events] == ["draft", "reviewed", "approved", "released"]
    assert all(e.actor == PMO and e.utc and e.version == 3 for e in result.events)
    assert reports.get(db, PMO, ALL, 1).facts == first.facts
    assert not reports.get(db, PMO, ALL, 1).current
    with pytest.raises(ValueError):
        reports.change(db, PMO, ALL, "release", 3)
    senior = reports.get(db, PMO, ALL, 3, "senior")
    assert senior.facts == result.facts
    assert "checks" not in report_output.contract(senior)["facts"]["projects"][0]
    assert "checks" in report_output.contract(result)["facts"]["projects"][0]
    data, html = report_output.export(senior, tmp_path)
    assert json.loads(data.read_text())["facts"]["totals"]["margin_pct"] == "16.00"
    page = html.read_text(encoding="utf-8")
    assert "300,000.00" in page and "MAIL-312" in page and "Released (simulation)" in page


@pytest.mark.parametrize("action", ["approve", "release"])
def test_premature_decision(run, action):
    reports.change(run, PMO, "P001", "draft")
    with pytest.raises(ValueError, match="transition"):
        reports.change(run, PMO, "P001", action, 1)


def test_project_approval_and_edit(run):
    r = reports.change(run, PMO, "P001", "draft")
    assert r.facts.resolved == r.facts.required == 2
    assert r.facts.totals.margin_pct == 24
    approve(run, "P001", 1)
    edit = reports.change(run, PMO, "P001", "edit", 1, "Review <script> & costs")
    assert edit.status == "draft" and edit.version == 2
    assert edit.facts == r.facts and edit.editor_note != r.editor_note
    page = report_output.html(edit)
    assert "&lt;script&gt;" in page and "<script>" not in page
    with pytest.raises(ValueError):
        reports.change(run, PMO, "P001", "release", 1)
    with pytest.raises(ValueError):
        reports.change(run, PMO, "P001", "approve", 2)
    approve(run, "P001", 2)
    assert reports.change(run, PMO, "P001", "release", 2).status == "released"


def test_rejection_requires_new_version(run):
    reports.change(run, PMO, "P001", "draft")
    r = reports.change(run, PMO, "P001", "reject", 1, "Clarify scope")
    assert r.status == "rejected" and r.events[-1].note == "Clarify scope"
    for action in ["review", "approve", "release"]:
        with pytest.raises(ValueError):
            reports.change(run, PMO, "P001", action, 1)
    assert reports.change(run, PMO, "P001", "edit", 1, "Alpha only").version == 2


@pytest.mark.parametrize("approved", [False, True])
def test_source_changed_requires_reassessment(run, approved):
    reports.change(run, PMO, "P001", "draft")
    reports.change(run, PMO, "P001", "review", 1)
    if approved:
        reports.change(run, PMO, "P001", "approve", 1)
    with run:
        run.execute("UPDATE records SET payload=replace(payload,'100000.00','95000.00') WHERE ref='ALP-314'")
    assert not reports.get(run, PMO, "P001", 1).current
    with pytest.raises(ValueError, match="changed"):
        reports.change(run, PMO, "P001", "release" if approved else "approve", 1)
    reports.reassess(run, PMO, "P001")
    fresh = reports.change(run, PMO, "P001", "draft")
    assert fresh.facts.totals.revenue == 95000 and fresh.facts.totals.margin_pct == 20
    assert reports.get(run, PMO, "P001", 1).facts.totals.revenue == 100000
    assert approve(run, "P001", 2).status == "approved"


def test_permission_and_content_checks(run):
    reports.change(run, PMO, ALL, "draft")
    for viewer in ("alpha-pmo", "finance"):
        with pytest.raises(PermissionError):
            reports.get(run, viewer, ALL, 1)
        with pytest.raises(PermissionError):
            reports.history(run, viewer, ALL)
        with pytest.raises(PermissionError):
            reports.change(run, viewer, ALL, "review", 1)
    with run:
        run.execute("UPDATE reports SET body=body || ' '")
    with pytest.raises(ValueError, match="integrity"):
        reports.get(run, PMO, ALL, 1)
    with run:
        run.execute("DELETE FROM access WHERE project='P002'")
    with pytest.raises(PermissionError):
        reports.get(run, PMO, ALL, 1)


def test_alternative_totals(run):
    collect(run, "P002", "actual_cost", "beta", "65,000")
    wid = portfolio.workflows(run, read_json("fixtures/portfolio.json"))["P003"]
    collection.resolve(run, PMO, wid, "revenue", "GAM-407", "Use original milestone")
    r = reports.change(run, PMO, ALL, "draft")
    assert r.facts.totals.margin_pct == Decimal("14.14")
    assert r.facts.totals.revenue == 290000 and r.facts.totals.profit == 41000


def test_cmd_across_connections(run, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(report, "ROOT", tmp_path)
    def command(line):
        monkeypatch.setattr(sys, "argv", ["app.report", *line.split()])
        report.main()
        return capsys.readouterr().out
    assert "4/6" in command("draft portfolio")
    assert "withheld" in command("show portfolio 1 --audience senior")
    command("draft P001")
    command("edit P001 1 Close verified")
    command("review P001 2")
    command("approve P001 2")
    command("release P001 2")
    assert "released" in command("history P001")
    assert ".html" in command("export P001 2 --audience senior")
