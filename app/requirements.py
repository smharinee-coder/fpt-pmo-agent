"""Typed local requirements, bounded source searches and recommendations."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import orgchart, project_data
from .periods import database_period
from .storage import read_json, require_access

Topic = Literal["effort", "acceptance", "recovery", "actual_hours", "custom"]
Kind = Literal["text", "reference", "number"]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]
Priority = Literal["required", "optional"]


def now():
    return datetime.now(timezone.utc).isoformat()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Answer(Strict):
    kind: Kind
    value: Line
    unit: str = Field(default="", max_length=32)


class Response(Strict):
    request_id: int
    version: int
    project: str
    period: str
    sender: Line
    ref: Line
    answers: dict[str, Answer]


class Command(Strict):
    revision: str
    period: str
    project: str
    action: Literal["create", "dismiss", "question", "classify", "assign", "draft", "edit",
                    "approve", "reject", "send", "reply", "accept", "decline", "clarify"]
    topic: Topic = "custom"
    title: Line | None = None
    description: Line | None = None
    reason: Line | None = None
    purpose: Line = "Comprehensive management report"
    kind: Kind | None = None
    unit: str = Field(default="", max_length=32)
    categories: list[str] = Field(default_factory=list, max_length=10)
    classification: Priority = "optional"
    ids: list[str] = Field(default_factory=list, max_length=8)
    request_id: int | None = None
    version: int | None = None
    fixture: str | None = None
    response: Response | None = None
    text: str = Field(default="", max_length=1500)


class Finding(BaseModel):
    topic: Topic
    title: str
    observed: str
    reason: str
    unknown: str
    categories: list[str]
    refs: list[str]
    inspections: dict[str, dict] = Field(default_factory=dict)
    availability: str = "unavailable_in_inspected_sources"
    status: str = "recommended"
    existing: Answer | None = None


class Requirement(BaseModel):
    id: str = Field(default_factory=lambda: "REQ-" + uuid4().hex)
    project: str
    period: str
    title: str
    description: str
    reason: str
    purpose: str
    kind: Kind
    unit: str
    classification: Priority
    finding: Finding
    route: dict
    candidates: list[str]
    status: Literal["missing", "needs_clarification", "draft", "approved", "awaiting_response",
                    "awaiting_pmo_acceptance", "accepted", "rejected", "clarification_requested"]
    created_by: str
    revision: int = 0
    created_at: str = Field(default_factory=now)
    requests: list[int] = Field(default_factory=list)
    responses: list[str] = Field(default_factory=list)
    evidence: Answer | None = None
    source: str | None = None
    sender: str | None = None
    decision: dict | None = None


class Workspace(BaseModel):
    revision: str
    project: str
    period: str
    requirements: list[Requirement]
    recommendations: list[Finding]
    readiness: dict[str, int]
    requests: list[dict]
    responses: list[dict]
    audit: list[dict]


def authority(project, topic):
    rules = read_json("fixtures/routing.json")
    if topic == "custom" or topic not in rules["roles"]:
        return dict(accountable_owner=None, acting_contact=None, status="clarification",
                    reason="Clarify whether this is delivery context before assigning authority.")
    return orgchart.route(project, topic, orgchart.chart(), rules)


def inspect(db, data, project, topic, categories=()):
    """Search the selected period only. No free-text inference about document contents."""
    sources = {"effort": ["worklogs", "daily", "weekly"],
               "acceptance": ["documents", "milestones"],
               "recovery": ["milestones", "risks", "documents"],
               "actual_hours": ["worklogs"]}
    names = list(dict.fromkeys(sources.get(topic, []) + list(categories))) or ["overview", "documents"]
    views = {k: project_data.retrieve(db, data, project, k) for k in names}
    refs = [ref for v in views.values() for ref in v["references"]]
    result = Finding(topic=topic, title="Additional project context", categories=names, refs=refs,
                     observed="No structured match established for this question.",
                     reason="Clarify the requested context for management review.",
                     unknown="Meaning and source authority need PMO clarification.")
    for category, view in views.items():
        detail = dict(availability=view["availability"], refs=view["references"], notes=view["notes"])
        if category == "financial":
            record = view["records"][0]
            detail.update(gaps=record["gaps"], checks=record["checks"])
        result.inspections[category] = detail
    if topic == "custom":
        result.availability = "needs_clarification"
    if topic in ("effort", "actual_hours"):
        totals = views["worklogs"]["summary"]
        if not totals:
            result.observed = "No eligible worklogs in the selected period."
            result.status = "no_trigger"
            return result
        planned, actual, delta = (totals[k] for k in ("planned", "actual", "variance"))
        pct = f"{Decimal(delta) * 100 / planned:.2f}%" if planned else "undefined"
        result.observed = f"Planned {planned} hours, actual {actual} hours, variance {delta:+} hours ({pct})."
        result.title = "Explain the effort variance"
        result.reason = "Management can assess the reported reasons for extra effort."
        result.unknown = "The cause is unknown from the inspected records."
        if topic == "actual_hours":
            result.title = "Confirm recorded actual effort"
            result.existing = Answer(kind="number", value=str(actual), unit="hours")
            result.unknown = "PMO review of the recorded total is pending."
        elif delta <= 0:
            result.status = "no_trigger"
    elif topic == "acceptance":
        docs = [r for r in views["documents"]["records"] if r["document"] == "customer_acceptance"]
        result.title = "Customer acceptance confirmation"
        result.reason = "Include a sign-off reference if relevant to this reporting objective."
        result.unknown = "Absence here establishes neither rejection nor absence elsewhere."
        if docs and all(r["status"] == "available" for r in docs):
            references = [r["document_ref"] for r in docs]
            summary = ", ".join(references)
            result.observed = "Acceptance references available in the register. Metadata only."
            if len(summary) > 400:
                result.observed += f" Showing the latest of {len(references)} references. All references are listed under sources."
                summary = references[-1]
                result.refs = list(dict.fromkeys(result.refs + references))
            result.existing = Answer(kind="reference", value=summary)
            result.unknown = "Document contents have not been interpreted."
        else:
            result.observed = "Customer acceptance absent from inspected sources for at least one month."
    elif topic == "recovery":
        delayed = [r for r in views["milestones"]["records"] if r["delay_days"] and not r["actual"]]
        risks = [r for r in views["risks"]["records"] if r["status"] == "Open"]
        result.title = "Updated delivery recovery context"
        result.reason = "Ask the delivery lead whether current mitigation covers the outstanding milestone."
        result.unknown = "The register cannot establish whether a plan is current. Contents were not read."
        result.observed = f"{len(delayed)} overdue milestones and {len(risks)} open reported risks."
        if delayed and risks:
            result.observed += f" {delayed[0]['ref']} is {delayed[0]['delay_days']} days overdue. See {risks[0]['ref']}."
            result.availability = "needs_clarification"
        else:
            result.status = "no_trigger"
    if result.existing:
        result.availability = "existing_evidence"
    return result


def load(db, data, project):
    viewer, period = data["viewer"], data["period"]
    require_access(db, viewer, project)
    if database_period(db) != period:
        raise ValueError("Incorrect period")
    rows = db.execute("SELECT payload FROM requirements WHERE viewer=? AND project=? AND period=? ORDER BY rowid",
                      (viewer, project, period))
    return [Requirement.model_validate_json(raw) for raw, in rows]


def recommendations(db, data, project, items):
    decisions = dict(db.execute("SELECT topic,decision FROM recommendation_decisions "
                                "WHERE viewer=? AND project=? AND period=?", (data["viewer"], project, data["period"])))
    results = []
    for topic in ("effort", "acceptance", "recovery"):
        finding = inspect(db, data, project, topic)
        if finding.existing or finding.status == "no_trigger":
            continue
        finding.status = "added" if any(r.finding.topic == topic for r in items) else decisions.get(topic, "recommended")
        results.append(finding)
    return results


def counts(items, suggestions):
    required = [r for r in items if r.classification == "required"]
    return dict(required=len(required), accepted=sum(r.status == "accepted" for r in required),
                optional_outstanding=sum(r.status != "accepted" and r.classification == "optional" for r in items),
                recommendations=sum(s.status in ("recommended", "clarification_requested") for s in suggestions))
