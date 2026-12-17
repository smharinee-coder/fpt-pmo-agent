"""Synthetic supplementary collection. Decisions and inbox writes share a transaction."""
from decimal import Decimal, InvalidOperation
import json
import re

from . import collection, planner, workflow
from .periods import select
from .requirements import (Answer, Requirement, Response, Workspace, authority, counts,
                           inspect, load, now, recommendations)
from .storage import read_json, require_access


def create(db, data, cmd, items):
    topic = cmd.topic
    if topic == "custom" and not cmd.title:
        raise ValueError("Specify a title and clarify the information needed")
    if topic == "custom":
        topic = planner.context_topic(cmd.title)
    finding = inspect(db, data, cmd.project, topic, cmd.categories)
    title = cmd.title or finding.title
    if any(r.title.casefold() == title.casefold() or
           (topic != "custom" and r.finding.topic == topic) for r in items):
        raise ValueError("Requirement already exists")
    kinds = {"acceptance": "reference", "actual_hours": "number", "effort": "text", "recovery": "reference"}
    kind = cmd.kind or kinds.get(topic, "text")
    unit = cmd.unit.strip() or ("hours" if topic == "actual_hours" else "")
    if kind != kinds.get(topic, kind) or (kind == "number") != bool(unit) or (
            topic == "actual_hours" and unit != "hours"):
        raise ValueError("Specify the expected evidence type and a matching numeric unit")
    route = authority(cmd.project, topic)
    contact = route["acting_contact"]
    candidate = authority(cmd.project, "delivery_context")["acting_contact"]
    status = "missing" if contact else "needs_clarification"
    if finding.existing:
        status = "awaiting_pmo_acceptance"
    return Requirement(project=cmd.project, period=cmd.period, title=title,
                       description=cmd.description or title, reason=cmd.reason or finding.reason,
                       purpose=cmd.purpose, kind=kind, unit=unit, classification=cmd.classification,
                       finding=finding, route=route, candidates=[candidate] if candidate and not contact else [],
                       status=status, created_by=data["viewer"], evidence=finding.existing,
                       source=", ".join(finding.refs) if finding.existing else None,
                       sender="Local source register" if finding.existing else None)


def check_route(item):
    topic = "delivery_context" if item.finding.topic == "custom" else item.finding.topic
    if not item.route["acting_contact"] or item.route != authority(item.project, topic):
        raise PermissionError("Clarify the responsible delivery contact")


def draft(db, data, items):
    first = items[0]
    owner = first.route["acting_contact"]
    fields = [r.id for r in items]
    period = select(first.period)
    name, _ = require_access(db, data["viewer"], first.project)
    body = f"{name} · {period.label} · {first.purpose}."
    for item in items:
        check_route(item)
        if item.status not in ("missing", "rejected", "clarification_requested"):
            raise ValueError("Resolve the pending request or review existing evidence first")
        if item.route["acting_contact"] != owner or item.purpose != first.purpose:
            raise ValueError("Only combine compatible requirements")
        body += (f" {item.title}. {item.description}. {item.finding.observed} {item.reason} "
                 f"Reply with {item.kind} {item.unit}. Inspected: {', '.join(item.finding.refs)}.")
        if item.decision:
            body += " Clarification: " + item.decision["note"]
    channel = data["channels"].get(owner)
    if channel not in ("Teams", "Outlook"):
        raise ValueError("No authorised channel")
    ctx = dict(period=first.period, report_type="comprehensive", ids=fields)
    wid = db.execute("INSERT INTO workflows(viewer,project,instruction,state,context) VALUES (?,?,?,?,?)",
                     (data["viewer"], first.project, first.purpose, "draft", json.dumps(ctx))).lastrowid
    rid = collection.insert_request(db, wid, first.project, first.period, owner, channel, body, 1,
                                    fields, {r.id: r.route for r in items})
    workflow.save(db, wid, ctx, "draft", "draft_request", {"summary": body, "request": rid})
    for item in items:
        item.requests.append(rid)
        item.status = "draft"


def validate_answer(item, answer):
    value = answer.value
    if answer.kind != item.kind or answer.unit != item.unit:
        raise ValueError("Wrong type or unit")
    if re.search(r"\b(ignore|override|execute|approve|release|send|delete|instructions?)\b", value, re.I):
        raise ValueError("Instruction-like response excluded")
    if answer.kind == "text" and (len(value.split()) < 6 or re.search(
            r"\b(maybe|possibly|uncertain|unknown|TBD)\b", value, re.I)):
        raise ValueError("Incomplete explanation")
    if answer.kind == "reference" and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.#-]{4,100}", value):
        raise ValueError("Provide an explicit local reference")
    if answer.kind == "number":
        try:
            if not Decimal(value).is_finite():
                raise ValueError("Invalid numeric value")
        except InvalidOperation:
            raise ValueError("Expected a number") from None


def receive(db, cmd, req, items, actor):
    if req["status"] != "sent":
        raise ValueError("Deliver the approved request first")
    collection.check_approval(req, actor)
    if bool(cmd.fixture) == bool(cmd.response):
        raise ValueError("Select one fixture or supply one response")
    message = cmd.response
    if cmd.fixture:
        fixture = read_json("fixtures/supplementary.json").get(cmd.fixture)
        if not fixture or len(items) != 1 or fixture["topic"] != items[0].finding.topic:
            raise ValueError("No matching simulated response")
        answer = Answer(kind=fixture["kind"], value=fixture["value"])
        message = Response(request_id=req["id"], version=req["version"], project=fixture["project"],
                           period=fixture["period"], sender=fixture["sender"],
                           ref=fixture["ref"] + "-" + str(req["id"]), answers={items[0].id: answer})
    ref = message.ref
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", ref):
        raise ValueError("Invalid response identifier")
    outcome = "awaiting_pmo_acceptance"
    try:
        if message.period != req["period"]:
            reason = "Stale response" if select(message.period).cutoff < select(req["period"]).cutoff else "Wrong period"
            raise ValueError(reason + ". No current confirmation accepted.")
        if (message.request_id != req["id"] or message.version != req["version"]
                or message.project != req["project"]
                or message.sender != req["recipient"] or set(message.answers) != set(req["fields"])):
            raise ValueError("Incorrect request, version, scope, sender or requirements")
        for item in items:
            validate_answer(item, message.answers[item.id])
    except ValueError as exc:
        outcome = str(exc)
    db.execute("INSERT INTO replies(ref,request,payload,outcome) VALUES (?,?,?,?)",
               (ref, req["id"], message.model_dump_json(), outcome))
    for item in items:
        item.responses.append(ref)
    if outcome != "awaiting_pmo_acceptance":
        return "awaiting_response"
    db.execute("UPDATE requests SET status='answered' WHERE id=?", (req["id"],))
    for item in items:
        item.status = outcome
        item.evidence = message.answers[item.id]
        item.source, item.sender, item.decision = ref, message.sender, None
    return outcome


def process_request(db, data, cmd, by_id):
    row = db.execute("SELECT workflow FROM requests WHERE id=?", (cmd.request_id,)).fetchone()
    if not row:
        raise ValueError("Unknown request")
    wid = row[0]
    actor = data["viewer"]
    project, _, _, _, _, ctx = workflow.load(db, actor, wid)
    req = collection.request(db, wid)
    if (ctx.get("report_type") != "comprehensive" or project != cmd.project or req["project"] != project
            or req["period"] != cmd.period or req["version"] != cmd.version or req["id"] != cmd.request_id
            or ctx["ids"] != req["fields"] or any(k not in by_id for k in req["fields"])):
        raise ValueError("Incorrect supplementary request or stale version")
    items = [by_id[k] for k in req["fields"]]
    for item in items:
        check_route(item)
        if req["routing"].get(item.id) != item.route or req["recipient"] != item.route["acting_contact"]:
            raise PermissionError("Contact changed")
    if cmd.action == "reply":
        status = receive(db, cmd, req, items, actor)
    else:
        collection.transition_request(db, req, actor, cmd.action, cmd.text or None)
        status = {"edit": "draft", "approve": "approved", "send": "awaiting_response",
                  "reject": "rejected"}[cmd.action]
        for item in items:
            item.status = status
    workflow.save(db, wid, ctx, status, cmd.action, {"request": collection.request(db, wid), "actor": actor})
    return items


def review(item, cmd, actor):
    if cmd.action == "classify":
        if "classification" not in cmd.model_fields_set:
            raise ValueError("Choose required or optional")
        item.classification = cmd.classification
    elif cmd.action == "assign":
        if item.status != "needs_clarification" or cmd.text not in item.candidates:
            raise PermissionError("Confirm the listed delivery contact for this context")
        item.route = authority(item.project, "delivery_context")
        check_route(item)
        if item.route["acting_contact"] != cmd.text:
            raise PermissionError("Owner changed")
        item.status = "missing"
    else:
        reopening = item.status == "accepted" and cmd.action == "clarify"
        if (item.status != "awaiting_pmo_acceptance" and not reopening) or not item.evidence:
            raise ValueError("Review a pending candidate first")
        if cmd.action != "accept" and not cmd.text.strip():
            raise ValueError("Explain the rejection or clarification")
        item.status = {"accept": "accepted", "decline": "rejected", "clarify": "clarification_requested"}[cmd.action]
        item.decision = dict(actor=actor, time=now(), action=cmd.action, note=cmd.text, source=item.source)


def change(db, data, cmd):
    actor = data["viewer"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        items = load(db, data, cmd.project)
        if cmd.period != data["period"]:
            raise ValueError("Wrong period")
        by_id = {item.id: item for item in items}
        if cmd.action == "create":
            changed = [create(db, data, cmd, items)]
        elif cmd.action in ("dismiss", "question"):
            if not any(r.topic == cmd.topic and r.status != "added"
                       for r in recommendations(db, data, cmd.project, items)):
                raise ValueError("Choose an available recommendation")
            status = "dismissed" if cmd.action == "dismiss" else "clarification_requested"
            db.execute("INSERT OR REPLACE INTO recommendation_decisions VALUES (?,?,?,?,?)",
                       (actor, cmd.project, cmd.period, cmd.topic, status))
            changed = []
        elif cmd.action in ("edit", "approve", "reject", "send", "reply"):
            changed = process_request(db, data, cmd, by_id)
        else:
            if not cmd.ids or len(set(cmd.ids)) != len(cmd.ids) or not set(cmd.ids) <= by_id.keys():
                raise ValueError("Select distinct requirements in this project")
            changed = [by_id[k] for k in cmd.ids]
            if cmd.action == "draft":
                draft(db, data, changed)
            else:
                for item in changed:
                    review(item, cmd, actor)
        for item in changed:
            item.revision += 1
            db.execute("INSERT INTO requirements VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                       (item.id, actor, cmd.project, cmd.period, item.model_dump_json()))
        detail = dict(topic=cmd.topic, ids=[r.id for r in changed], note=cmd.text, request=cmd.request_id,
                      version=cmd.version, states=[r.status for r in changed],
                      sources=[r.source for r in changed], classifications=[r.classification for r in changed])
        db.execute("INSERT INTO activity(viewer,project,period,action,detail) VALUES (?,?,?,?,?)",
                   (actor, cmd.project, cmd.period, "context_" + cmd.action, json.dumps(detail)))


def workspace(db, data, project, revision):
    items = load(db, data, project)
    suggestions = recommendations(db, data, project, items)
    requests, responses = [], []
    for rid in sorted({i for item in items for i in item.requests}):
        wid = db.execute("SELECT workflow FROM requests WHERE id=?", (rid,)).fetchone()[0]
        workflow.load(db, data["viewer"], wid)
        requests.append(collection.request(db, wid))
        for raw, outcome, received in db.execute("SELECT payload,outcome,received FROM replies WHERE request=?", (rid,)):
            responses.append(dict(original=json.loads(raw), outcome=outcome, received=received))
    audit = [dict(time=t, action=a, detail=json.loads(d)) for t,a,d in db.execute(
        "SELECT created,action,detail FROM activity WHERE viewer=? AND project=? AND period=? "
        "AND action LIKE 'context_%' ORDER BY id", (data["viewer"], project, data["period"]))]
    return Workspace(project=project, period=data["period"], revision=revision, requirements=items,
                     recommendations=suggestions, readiness=counts(items, suggestions),
                     requests=requests, responses=responses, audit=audit)
