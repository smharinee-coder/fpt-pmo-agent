"""Restricted reads of simulated Jira views and a local document register."""
from collections import defaultdict
from datetime import date

from . import reports
from .financial_history import rows
from .periods import database_period, select
from .storage import read_json, require_access

CATEGORIES = ("overview", "tickets", "milestones", "daily", "weekly", "worklogs",
              "quality", "financial", "risks", "documents")


def projects(db, viewer):
    return [dict(id=p, name=n, currency=c) for p, n, c in db.execute(
        "SELECT id,name,currency FROM projects JOIN access ON project=id WHERE viewer=? ORDER BY id",
        (viewer,))]


def views(project, name, period):
    """Expand the compact monthly fixture using documented synthetic event dates."""
    meta = read_json("fixtures/projects.json")[project]
    health = read_json("fixtures/evm.json")["reported"][project]
    result = defaultdict(list)
    for row in rows("monitoring.csv"):
        month = row["month"]
        if row["project"] != project or month not in period.months:
            continue
        end = select(month).cutoff.isoformat()
        blocked = row["blocked"] == "1"
        prefix = f"JIRA-{project}-{month}"
        release = f"{meta['release']} {month}"
        dependency = [prefix + "-REVIEW"] if blocked else []
        done = None if blocked else month + "-23"
        status = "Blocked" if blocked else "Completed"

        def add(category, suffix, **fields):
            result[category].append(dict(project=project, month=month, ref=prefix + "-" + suffix, **fields))

        add("overview", "STATUS", name=name, **meta, reported_status=health,
            progress_pct=int(row["progress_pct"]), updated=end + "T16:00:00Z")
        add("tickets", "BUILD", ticket_id=prefix + "-BUILD", issue_type="Task", summary=release,
            priority="High" if blocked else "Normal", assignee=meta["team"], status=status,
            created=month + "-02", due=month + "-24", completed=done, dependencies=dependency)
        if blocked:
            add("tickets", "REVIEW", ticket_id=dependency[0], issue_type="Review",
                summary="Confirm cutover checklist", priority="High", assignee=meta["manager"],
                status="Open", created=month + "-15", due=end, completed=None, dependencies=[])
        delay = (date.fromisoformat(done or period.cutoff.isoformat()) - date.fromisoformat(month + "-24")).days
        add("milestones", "M1", milestone_id=prefix + "-M1", description=release,
            planned=month + "-24", actual=done, status=status, dependencies=dependency,
            delay_days=max(0, delay))
        for cadence in ("daily", "weekly"):
            add(cadence, cadence.upper(), date=end, reported_health=health,
                commentary=f"{release} · {status}", blockers=dependency,
                next_steps="Review cutover checklist" if blocked else "Prepare next release",
                author=meta["manager"])
        planned, actual = int(row["planned_hours"]), int(row["actual_hours"])
        add("worklogs", "TIME", team=meta["team"], unit="hours", planned=planned,
            actual=actual, variance=actual - planned)
        add("quality", "QA", defect_id=prefix + "-D1", severity="Medium" if blocked else "Low",
            status="Open" if blocked else "Resolved", opened=month + "-08", resolved=done,
            passed=int(row["passed"]) if row["passed"] else None,
            failed=int(row["failed"]) if row["failed"] else None)
        add("risks", "R1", description="Cutover dependency" if blocked else "Release handover",
            owner=meta["manager"], reported_severity="Medium" if blocked else "Low",
            mitigation="Review dependencies with delivery lead", due=month + "-24",
            status="Open" if blocked else "Closed")
        for doc in ("customer_acceptance", "delivery_signoff", "financial_reconciliation", "recovery_plan"):
            absent = (doc == "customer_acceptance" and project == "P002") or (
                doc == "recovery_plan" and project != "P003") or (
                blocked and doc in ("delivery_signoff", "customer_acceptance"))
            state = "absent_from_inspected_sources" if absent else (
                "not_yet_reviewed" if doc in ("recovery_plan", "financial_reconciliation") else "available")
            add("documents", "INDEX-" + doc, document=doc, status=state, optional=doc == "recovery_plan",
                document_ref=None if absent else f"DOC-{project}-{month}-{doc}", content_parsed=False)
    return result


def summarize(category, records, cutoff):
    if not records:
        return {}
    if category == "tickets":
        pending = [r for r in records if not r["completed"]]
        return dict(open=len(pending), completed=len(records) - len(pending),
                    overdue=sum(r["due"] < cutoff for r in pending),
                    blocked=sum(r["status"] == "Blocked" for r in pending))
    if category == "worklogs":
        if {r["unit"] for r in records} != {"hours"}:
            raise ValueError("Incompatible effort units")
        return dict(unit="hours", **{k: sum(r[k] for r in records) for k in ("planned", "actual", "variance")})
    if category == "quality":
        return dict(open_defects=sum(r["status"] == "Open" for r in records),
                    **{k: None if any(r[k] is None for r in records) else sum(r[k] for r in records)
                       for k in ("passed", "failed")})
    if category == "documents":
        return dict(absent=sorted({r["document"] for r in records
                                   if not r["optional"] and r["status"] == "absent_from_inspected_sources"}))
    return {}


def retrieve(db, data, project, category, field=None, report_type="margin"):
    viewer = data["viewer"]
    name, _ = require_access(db, viewer, project)
    period = select(data["period"])
    if database_period(db) != period.id or category not in CATEGORIES or report_type not in ("margin", "evm"):
        raise ValueError("Choose an available category, period and report type")
    source = "Jira simulation"
    notes = []
    if category in ("financial", "overview"):
        scope = ("evm:" if report_type == "evm" else "") + project
        facts = reports.snapshot(db, viewer, scope)
        item = facts.projects[0]
    if category == "financial":
        source = "Validated financial ledger"
        records = [dict(item.model_dump(mode="json"), report_type=report_type,
                        readiness=f"{facts.resolved}/{facts.required}",
                        history=[e.model_dump() for e in reports.history(db, viewer, scope)])]
        notes.extend(item.checks)
        refs = [e.ref for e in item.evidence]
    else:
        data_views = views(project, name, period)
        records = data_views[category]
        if category == "overview" and records:
            records = [dict(records[-1], reporting_period=period.id,
                            available=[k for k, v in data_views.items() if v] + ["financial"],
                            outstanding=item.gaps, report_type=report_type,
                            absent_documents=summarize("documents", data_views["documents"], "")["absent"])]
        if category == "documents":
            source = "Synthetic document register"
            notes.append("Metadata only. Absent entries describe the inspected register.")
        if category in ("daily", "weekly", "risks"):
            notes.append("Reported information. No independent verification or prediction.")
        if category == "worklogs":
            notes.append("Variance is actual minus planned hours. Cause unknown. No cost conversion.")
        refs = [r["ref"] for r in records]
    summary = summarize(category, records, period.cutoff.isoformat())
    if field:
        if category == "financial" and field in type(item.figures).model_fields:
            records = [dict(project=project, field=field, value=records[0]["figures"][field])]
            if field in item.candidates:
                refs = [ref for group in item.candidates[field].values() for ref in group]
        elif records and field in records[0]:
            records = [{field: r[field]} for r in records]
        elif category == "documents" and field in {r["document"] for r in records}:
            records = [r for r in records if r["document"] == field]
            refs = [r["ref"] for r in records]
        else:
            raise ValueError("Unknown information field")
        summary = {}
    available = "available" if records else "unavailable"
    if category == "documents" and records and len({r.get("status") for r in records}) == 1:
        available = records[0].get("status", available)
    if any(v is None for v in summary.values()) or (category == "financial" and item.gaps):
        available = "partial"
    if field and records and all(r.get("value" if category == "financial" and "value" in r else field, True)
                                 is None for r in records):
        available = "unavailable"
    return dict(project=project, category=category, source=source, context=period.model_dump(mode="json"),
                records=records, availability=available, references=refs, notes=notes, summary=summary)
