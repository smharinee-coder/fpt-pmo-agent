"""Single-process, loopback-only UI for the synthetic portfolio. No remote clients."""
from . import interpretation, provider, screen, recommendation, charts
from starlette.concurrency import run_in_threadpool
from . import periods, project_data, requirements, supplementary, orgchart, planner
from .financial_history import scoped_replies
from decimal import Decimal
import json
import re
import sqlite3
from contextlib import closing
from threading import RLock
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import collection, portfolio, reports, report_output, workflow
from .margin import Evidence, rejection
from .storage import ROOT, SCHEMA, SUPPLEMENTARY, read_json


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    report_type: Literal["margin", "evm", "comprehensive"] = "margin"
    period: str = "2026-11"
    revision: str
    action: Literal["chat", "draft", "edit", "approve", "reject", "send", "reply",
                    "resolve", "report", "reset"]
    scope: str = "portfolio"
    field: str = ""
    text: str = Field(default="", max_length=1500)
    ref: str = ""
    review_id: str | None = None
    version: int | None = None
    decision: Literal["draft", "edit", "review", "approve", "release", "reject"] = "draft"
    confirm: bool = False
    request_id: int | None = None


def initialize(path, data):
    with closing(portfolio.seed(path, data)) as db:
        reports.setup(db)
        db.executescript("""
        CREATE TABLE chat(id INTEGER PRIMARY KEY, question TEXT, answer TEXT);
        CREATE TABLE revision(n INTEGER);
        INSERT INTO revision VALUES (0);
        """)
        portfolio.begin(db, data, f"Prepare the {data['period']} portfolio margin report")


def seed(folder, data):
    folder.mkdir(parents=True, exist_ok=True)
    token = uuid4().hex
    initialize(folder / (token + ".db"), data)
    tmp = folder / "active.tmp"
    tmp.write_text(token, encoding="ascii")
    tmp.replace(folder / "active")


def revision(db, token):
    return f"{token}-{db.execute('SELECT n FROM revision').fetchone()[0]}"


def ensure_evm(db, data):
    if data.get("routing") and not db.execute("SELECT 1 FROM routing LIMIT 1").fetchone():
        raise ValueError("Use Reset demo from the margin dashboard to start the delegated scenario.")
    if len(portfolio.workflows(db, data, "evm")) != len(data["projects"]):
        portfolio.begin(db, data, f"Prepare the {data['period']} portfolio EVM report")
    db.execute("CREATE TABLE IF NOT EXISTS evm_chat(id INTEGER PRIMARY KEY, question TEXT, answer TEXT)")


def replies(report_type, data):
    if report_type == "evm":
        messages = read_json("fixtures/evm.json")["replies"]
        if data.get("routing"):
            messages.pop("evm-gamma", None)
            messages.update(read_json("fixtures/evm_bundle.json")["replies"])
    else:
        messages = read_json("fixtures/replies.json")
    return scoped_replies(messages, data, report_type)


def report_scope(scope, report_type):
    return scope if report_type == "margin" else report_type + ":" + scope


def state(db, data, token, report_type="margin"):
    if report_type == "comprehensive":
        ensure_evm(db, data)
        return management_state(db, data, token)
    if report_type == "evm":
        ensure_evm(db, data)
    viewer = data["viewer"]
    summary = portfolio.summary(db, data, report_type)
    ids = portfolio.workflows(db, data, report_type)
    currency = data["projects"][0][2]
    template = workflow.template_for(report_type)
    context = periods.select(data["period"])
    evidence, requests, inbox, audit, versions = [], [], [], [], []
    for project, wid in ids.items():
        _, _, unit, _, ctx, owners, values = collection.current(db, viewer, wid)
        item_state = summary["projects"][project]
        item_state["advice"] = {
            f: recommendation.assess(db, viewer, wid, project, unit, ctx, f, values).model_dump()
            for f, issue in ctx["gaps"].items() if issue == "conflict"}
        classifications = {f: ctx["gaps"].get(f, "resolved") for f in template.fields}
        item_state.update(owners=owners, currency=unit, decisions=ctx.get("resolutions", {}),
                          routing=ctx["routing"], stale=ctx["stale"], field_status=classifications,
                          proposed_requests=ctx["groups"] if ctx["groups"] and
                          item_state["state"] in ("awaiting_request_approval", "awaiting_conflict_resolution", "rejected") else {})
        for ref, raw in db.execute("SELECT ref,payload FROM records WHERE project=? ORDER BY ref", (project,)):
            record = json.loads(raw)
            if record.get("field") not in template.fields:
                continue
            item = Evidence.model_validate(record)
            acting = {(ref, item.field): ctx["acting_sources"].get(ref)}
            reason = rejection(item, data["period"], unit, owners, template.fields[item.field], acting)
            if reason and item.kind == "estimate" and classifications[item.field] == "missing":
                classifications[item.field] = "awaiting_confirmation"
            outcome = "Accepted"
            if reason:
                outcome = "Excluded"
            elif ctx["gaps"].get(item.field) == "conflict":
                outcome, reason = "Conflict", "PMO decision required"
            elif values.get(item.field) != Decimal(item.amount):
                outcome, reason = "Alternative", "Another value was selected by the PMO"
            evidence.append(dict(record, outcome=outcome, reason=reason))
        cursor = db.cursor()
        cursor.row_factory = sqlite3.Row
        for row in cursor.execute("SELECT * FROM requests WHERE workflow=? ORDER BY id DESC", (wid,)):
            req = collection.describe(dict(row))
            requests.append(req)
            if req["status"] == "answered" and req["item_count"] > 1:
                item_state["proposed_requests"].pop(req["recipient"], None)
            if req["status"] == "sent":
                classifications.update(dict.fromkeys(req["fields"], "awaiting_confirmation"))
        for n, stamp, action, raw, status in workflow.history(db, viewer, wid):
            audit.append(dict(project=project, time=stamp, action=action, state=status,
                              detail=json.loads(raw), sequence=n))
    for row in db.execute("SELECT payload,outcome,received,workflow FROM replies "
                          "JOIN requests ON requests.id=replies.request ORDER BY replies.rowid DESC"):
        if row[3] not in ids.values():
            continue
        inbox.append(dict(json.loads(row[0]), outcome=row[1], received=row[2]))
    received = {item["ref"] for item in inbox}
    available = []
    for key, msg in replies(report_type, data).items():
        if msg["ref"] not in received and any(req["status"] == "sent" and req["project"] == msg["project"]
                and req["fields"] == msg.get("fields", [msg.get("field")]) for req in requests):
            description = {"partial": "Partial reply", "wrong-month": "Wrong period",
                           "wrong-owner": "Unauthorised sender"}.get(key, "Confirmed cost" if
                           msg.get("field") == "actual_cost" else "Finance clarification")
            if report_type == "evm":
                description = "Wrong period" if msg["period"] != data["period"] else "Confirmed earned value"
            if "fields" in msg:
                description = "Partial response" if key == "gamma-partial" else "Complete bundled response"
            available.append(dict(key=key, description=description, project=msg["project"], channel=msg["channel"],
                                  attachment=msg.get("attachment")))
    for target in ["portfolio", *ids]:
        scope = report_scope(target, report_type)
        for event in reports.history(db, viewer, scope):
            audit.append(dict(project=scope, time=event.utc, action="report_" + event.status,
                              state=event.status, detail=dict(summary=f"Report v{event.version} · {event.note}",
                              actor=event.actor, digest=event.digest)))
        numbers = db.execute("SELECT version FROM reports WHERE scope=? AND author=? ORDER BY version DESC",
                             (scope, viewer)).fetchall()
        for number, in numbers:
            r = reports.get(db, viewer, scope, number)
            versions.append(dict(scope=scope, version=number, status=r.status, current=r.current,
                                 complete=r.facts.totals is not None, resolved=r.facts.resolved,
                                 required=r.facts.required, text=r.editor_note or r.facts.commentary))
    audit.reverse()
    audit.sort(key=lambda item: item["time"], reverse=True)
    table = "evm_chat" if report_type == "evm" else "chat"
    return dict(report_type=report_type, required_fields=list(template.fields), summary=summary, period=data["period"], month=context.label,
                context=context.model_dump(mode="json"), categories=project_data.CATEGORIES,
                chat_context=chat_context(db, report_type, data["period"]),
                currency=currency, token=token, revision=revision(db, token), viewer=viewer,
                people=dict(db.execute("SELECT id,name FROM users")), evidence=evidence, requests=requests, inbox=inbox,
                available=available, audit=audit, reports=versions,
                chat=[dict(question=q,answer=a) for q,a in db.execute(f"SELECT question,answer FROM {table} ORDER BY id")])


def management_state(db, data, token):
    actor = data["viewer"]
    projects, versions, events = {}, [], []
    for project in reports.projects(db, actor, "portfolio"):
        items = requirements.load(db, data, project)
        suggestions = requirements.recommendations(db, data, project, items)
        projects[project] = requirements.counts(items, suggestions)
    for target in ["portfolio", *projects]:
        scope = report_scope(target, "comprehensive")
        trail = reports.history(db, actor, scope)
        events.extend(dict(scope=scope, **event.model_dump()) for event in trail)
        for version in sorted({event.version for event in trail}, reverse=True):
            report = reports.get(db, actor, scope, version)
            versions.append(dict(scope=scope, version=version, status=report.status, current=report.current,
                                 resolved=report.facts.resolved, required=report.facts.required,
                                 complete=report.facts.totals is not None))
    return dict(period=data["period"], context=periods.select(data["period"]), token=token,
                revision=revision(db, token), report_type="comprehensive", viewer=actor,
                summary=dict(margin=portfolio.summary(db, data), evm=portfolio.summary(db, data, "evm"),
                             supplementary=projects), reports=versions, audit=events,
                chat_context=chat_context(db, "comprehensive", data["period"]),
                chat=[dict(question=q, answer=a) for q,a in db.execute("SELECT question,answer FROM chat ORDER BY id")])


def chat_context(db, report_type, period):
    db.execute("CREATE TABLE IF NOT EXISTS chat_context(kind TEXT PRIMARY KEY, period TEXT, scope TEXT)")
    row = db.execute("SELECT period,scope FROM chat_context WHERE kind=?", (report_type,)).fetchone()
    return dict(period=row[0], scope=row[1]) if row else dict(period=period, scope="portfolio")


def view_answer(db, data, selected, category, text):
    lines = []
    for project, info in selected.items():
        result = project_data.retrieve(db, data, project, category)
        summary = result["summary"]
        label = info["name"]
        if category == "overview":
            row = result["records"][0]
            line = f"PM {row['reported_status']}, progress {row['progress_pct']}%, updated {row['updated']}."
        elif category == "worklogs":
            line = (f"{summary['actual']} actual hours vs {summary['planned']} planned, "
                    f"variance {summary['variance']:+} hours. Cause unknown.")
        elif category == "tickets":
            ids = [r["ticket_id"] for r in result["records"] if not r["completed"]
                   and r["due"] < result["context"]["cutoff"]]
            line = f"{summary['overdue']} overdue tickets" + (" · " + ", ".join(ids) if ids else "")
            if "overdue" not in text:
                line += f", {summary['completed']} completed, {summary['open']} open, {summary['blocked']} blocked"
        elif category == "documents":
            line = "Absent from inspected sources (excluding optional plans): " + (", ".join(summary["absent"]) or "none")
        else:
            line = f"{len(result['records'])} {category} entries · " + ", ".join(result["references"])
        lines.append(f"{label} · {line}")
    return "\n".join(lines)


def chat(db, data, cmd):
    """Small, deterministic intent router. It cannot issue any approval or delivery."""
    question = cmd.text.strip()
    if not question:
        raise ValueError("Enter a reporting question")
    text = question.casefold().replace("’", "'")
    is_evm = cmd.report_type == "evm" or re.search(
        r"\b(evm|earned value|spi|cpi|schedule|hidden issues?)\b", text)
    if is_evm:
        if re.search(r"\bmargin\b", text):
            raise ValueError("Choose margin or EVM separately")
        ensure_evm(db, data)
    summary = portfolio.summary(db, data, "evm" if is_evm else "margin")
    projects = summary["projects"]
    hits = [p for p, item in projects.items() if any(re.search(r"\b" + re.escape(k.lower()) + r"\b", text)
            for k in (p, item["name"], item["name"].split()[-1]))]
    scope = hits[0] if len(hits) == 1 else "portfolio" if "portfolio" in text else cmd.scope
    named = {p["name"].split()[-1].lower() for p in projects.values()}
    unsupported = (len(hits) > 1 or ("portfolio" in text and hits) or
                   any(word not in named and word.upper() not in projects
                       for word in re.findall(r"\bproject\s+(\w+)", text)) or
                   any(pid.upper() not in projects for pid in re.findall(r"\bp\d+\b", text)))
    categories = {"worklog": "worklogs", "effort": "worklogs", "ticket": "tickets",
                  "milestone": "milestones", "quality": "quality", "daily": "daily",
                  "weekly": "weekly", "risk": "risks", "document": "documents",
                  "retrieve": "overview", "overview data": "overview"}
    category = next((v for k,v in categories.items() if k in text), None)
    selected = projects if scope == "portfolio" else {scope: projects[scope]}
    gaps = [f"{item['name']} · {field.replace('_',' ')} {reason}"
            for item in selected.values() for field, reason in item["gaps"].items()]
    navigation = {"scope": scope, "tab": "Overview"}
    target = report_scope(scope, "evm" if is_evm else "margin")
    card = dict(period=data["period"], scope=scope, type="evm" if is_evm else "margin", kind="text")
    if unsupported:
        answer = "Please choose one listed project or the portfolio."
        navigation = {}
    elif re.search(r"\b(approve|release|reject|send|delete|reset|edit)\b", text):
        answer = "Use Requests or Reports to inspect the exact version and confirm your decision."
        navigation = {}
    elif ("comprehensive" in text or ("management report" in text and not is_evm) or cmd.report_type == "comprehensive") and (
            re.search(r"\b(generate|prepare|create|draft|build)\b", text) and "report" in text
            and not re.search(r"\b(not|don't|requirement)\b", text)):
        ensure_evm(db, data)
        report = reports.change(db, data["viewer"], "comprehensive:" + scope, "draft")
        card.update(kind="report", type="comprehensive", version=report.version)
        answer = (f"Comprehensive draft v{report.version} · {report.facts.resolved}/{report.facts.required} "
                  f"checks. {report.facts.commentary}")
        navigation = {}
    elif "outstanding" in text and "requirement" in text:
        card.update(kind="requirements")
        pending = [f"{p}: {r.title} ({r.classification}, {r.status})" for p in selected
                   for r in requirements.load(db, data, p) if r.status != "accepted"]
        answer = "\n".join(pending) or "No outstanding supplementary requirements."
    elif text.startswith("add requirement:"):
        title = question.partition(":")[2].strip()
        if scope == "portfolio" or not title:
            answer = "Select one project and give the requirement a title."
        else:
            command = requirements.Command(action="create", revision=cmd.revision, period=data["period"],
                                           project=scope, title=title, classification="required")
            card.update(kind="requirements")
            supplementary.change(db, data, command)
            item = requirements.load(db, data, scope)[-1]
            answer = f"Added {item.title} · {item.status}. {item.route['reason']}"
    elif "customer acceptance" in text or ("effort" in text and "explain" in text):
        topic = "acceptance" if "customer acceptance" in text else "effort"
        if scope == "portfolio":
            answer = "Select one project for this supplementary question."
        elif text.startswith("add ") and "requirement" in text:
            command = requirements.Command(action="create", revision=cmd.revision, period=data["period"],
                                           project=scope, topic=topic, classification="required")
            card.update(kind="requirements")
            supplementary.change(db, data, command)
            answer = f"Added a required {topic} item for {scope}. Review it before any outreach."
        else:
            card.update(kind="finding", topic=topic)
            finding = requirements.inspect(db, data, scope, topic)
            answer = f"{finding.observed} {finding.unknown} Sources: {', '.join(finding.refs)}"
    elif re.search(r"\b(missing|outstanding|resolved?|conflicts?|gaps?|evidence|readiness|pending|incomplete)\b", text):
        if not is_evm:
            for pid, p in selected.items():
                absent = project_data.retrieve(db, data, pid, "documents")["summary"]["absent"]
                gaps.extend(f"{p['name']} · {doc.replace('_', ' ')} absent from inspected sources" for doc in absent)
        answer = "\n".join(gaps) if gaps else "All required financial fields in this selection are resolved."
        card.update(kind="gaps")
        navigation["tab"] = "Evidence"
    elif category:
        card.update(kind="view", category=category)
        answer = view_answer(db, data, selected, category, text)
    elif "request" in text or "contact" in text:
        answer = "Review the owners and draft requests for open fields in Requests."
        card.update(kind="gaps")
        navigation["tab"] = "Requests"
    elif (re.search(r"\b(generate|prepare|create|draft|build)\b", text) and
          ("report" in text or "margin" in text) and not re.search(r"\b(not|don't|delivery|forecast|budget)\b", text)):
        r = reports.change(db, data["viewer"], target, "draft")
        card.update(kind="report", version=r.version)
        answer = f"Draft v{r.version} · {r.facts.resolved}/{r.facts.required} fields resolved.\n{r.facts.commentary}"
        navigation.update(tab="Reports", version=r.version,
                          audience="senior" if "senior" in text or "management" in text else "pmo")
    elif is_evm:
        card.update(kind="metrics")
        snap = reports.snapshot(db, data["viewer"], target)
        lines = [snap.commentary]
        for p in snap.projects:
            if p.figures.spi is not None:
                schedule = "behind schedule by earned value" if p.figures.sv < 0 else "at or ahead of plan"
                lines.append(f"{p.name} SPI {p.figures.spi}, CPI {p.figures.cpi} · {schedule}.")
        answer = "\n".join(lines)
    elif any(key in text for key in ("margin", "revenue", "profit", "actual cost", "overview", "status")):
        card.update(kind="metrics")
        snap = reports.snapshot(db, data["viewer"], scope)
        answer = snap.commentary
    else:
        answer = "I can check missing information, show project margins or draft a November report. Try “What is missing for Project Beta?”"
        navigation = {}
    if is_evm and cmd.report_type == "margin":
        navigation = {}
        answer = "EVM · " + answer
    answer = periods.select(data["period"]).label + " · " + answer
    navigation["card"] = card
    return navigation, answer, None if unsupported else scope


def execute(db, data, cmd):
    actor = data["viewer"]
    if cmd.report_type == "comprehensive":
        if cmd.action != "report":
            raise ValueError("Use /api/requirements for supplementary decisions")
        ensure_evm(db, data)
    ids = portfolio.workflows(db, data, "margin" if cmd.report_type == "comprehensive" else cmd.report_type)
    if cmd.scope not in ("portfolio", *ids):
        raise ValueError("Select an available project")
    if cmd.action == "report":
        if cmd.text and cmd.decision not in ("edit", "reject"):
            raise ValueError("Only edits and rejections accept text")
        r = reports.change(db, actor, report_scope(cmd.scope, cmd.report_type),
                           cmd.decision, cmd.version, cmd.text)
        return dict(tab="Reports", scope=cmd.scope, version=r.version)
    if cmd.scope not in ids:
        raise ValueError("Choose one project")
    wid = ids[cmd.scope]
    if cmd.request_id is not None:
        req = collection.request(db, wid)
        if not req or (req["id"], req["version"]) != (cmd.request_id, cmd.version):
            raise ValueError("Request changed. Refresh and review again.")
    if cmd.action == "draft":
        collection.draft(db, actor, wid, cmd.field, data["channels"])
        return {"tab": "Requests"}
    if cmd.action == "resolve":
        collection.resolve(db, actor, wid, cmd.field, cmd.ref, cmd.text, cmd.review_id)
    elif cmd.action == "reply":
        message = replies(cmd.report_type, data).get(cmd.ref)
        if not message or message["project"] != cmd.scope:
            raise ValueError("Unknown simulated reply")
        if cmd.version is not None:
            message = dict(message, version=cmd.version)
        collection.receive(db, actor, wid, message)
    else:
        collection.decide(db, actor, wid, cmd.version, cmd.action, cmd.text or None)
        if cmd.action == "send":
            return {"tab": "Inbox"}
    return {}


def create_app(folder=ROOT / "data" / "dashboard"):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    lock = RLock()
    session = provider.Session()
    data = read_json("fixtures/portfolio.json")

    @app.middleware("http")
    async def local(request: Request, call_next):
        if request.method != "GET" and (request.headers.get("x-pmo") != "local" or
                request.headers.get("origin", str(request.base_url).rstrip("/")) != str(request.base_url).rstrip("/")):
            return Response("Local demo only", 403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'self'; object-src 'none'; base-uri 'none'"
        return response

    def access(op, period=periods.DEFAULT):
        with lock:
            if not (folder / "active").exists():
                seed(folder, data)
            token = (folder / "active").read_text(encoding="ascii")
            if not re.fullmatch("[a-f0-9]{32}", token):
                raise HTTPException(500, "Invalid demonstration identifier")
            try:
                periods.select(period)
                if period != periods.DEFAULT:
                    token += "_" + period
                path = folder / (token + ".db")
                if not path.exists():
                    tmp = folder / (uuid4().hex + ".tmp")
                    initialize(tmp, dict(data, period=period))
                    tmp.replace(path)
                with closing(sqlite3.connect(path)) as db:
                    db.execute("PRAGMA foreign_keys=ON")
                    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='routing'").fetchone():
                        db.executescript(SCHEMA)
                        collection.setup(db)
                    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='requirements'").fetchone():
                        db.executescript(SUPPLEMENTARY)
                    if periods.database_period(db) != period:
                        raise ValueError("Wrong database period")
                    return op(db, token)
            except PermissionError as exc:
                raise HTTPException(403, str(exc)) from None
            except (ValueError, sqlite3.IntegrityError) as exc:
                raise HTTPException(409, str(exc)) from None

    @app.get("/api/state")
    def read(report_type: Literal["margin", "evm", "comprehensive"] = "margin", period: str = "2026-11"):
        return access(lambda db, token: state(db, dict(data, period=period), token, report_type), period)

    @app.get("/api/requirements", response_model=requirements.Workspace)
    def context_items(project: str, period: str = periods.DEFAULT):
        return access(lambda db, token: supplementary.workspace(
            db, dict(data, period=period), project, revision(db, token)), period)

    @app.post("/api/requirements", response_model=requirements.Workspace)
    def context_action(cmd: requirements.Command):
        def mutate(db, token):
            if cmd.revision != revision(db, token):
                raise ValueError("Workspace changed. Refresh before trying again.")
            selected = dict(data, period=cmd.period)
            supplementary.change(db, selected, cmd)
            with db:
                db.execute("UPDATE revision SET n=n+1")
            return supplementary.workspace(db, selected, cmd.project, revision(db, token))
        return access(mutate, cmd.period)

    @app.post("/api/screen")
    async def screenshot(request: Request, source: str, synthetic: bool = False):
        if not synthetic or request.headers.get("content-type") not in ("image/png","image/jpeg"):
            raise HTTPException(400,"Confirm synthetic PNG or JPEG only.")
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>screen.LIMIT:
                raise HTTPException(413,"Image exceeds 3 MiB.")
            raw.extend(chunk)
        try:
            return await run_in_threadpool(screen.inspect, bytes(raw), source)
        except ValueError as exc:
            raise HTTPException(400,str(exc)) from None

    @app.post("/api/interpret")
    def interpret(cmd: interpretation.Objective):
        def checked(fn):
            def verify(db, token):
                if revision(db,token)!=cmd.revision:
                    raise ValueError("Stale proposal. Refresh before trying again.")
                return fn(db,dict(data,period=cmd.period))
            return access(verify,cmd.period)

        def run(model):
            return interpretation.run(model,cmd,checked)

        try:
            checked(lambda db,d: reports.projects(db,d["viewer"],cmd.scope))
            if cmd.provider=="workiq":
                projects = checked(lambda db,d: {p["id"]:p["name"] for p in project_data.projects(db,d["viewer"])})
                try:
                    interpretation.target(cmd,projects)
                except ValueError:
                    return dict(kind="text",tool="clarify",provider="Backend · scope check",
                                answer="Choose one project and period. From November, use Q3 2026 for last quarter. No inference requested.")
                result = session.run(cmd.text,run)
                result["provider"] = "Microsoft 365 Copilot · Work IQ"
            else:
                result = run(interpretation.Local())
                result["provider"] = "Local · deterministic"
            return result
        except planner.ProviderError as exc:
            if cmd.provider=="workiq" and str(exc).startswith("Blocked."):
                return dict(kind="text", status="blocked", provider="Work IQ · blocked",
                            answer=str(exc)+" No local retry. Choose Provider & image to switch.")
            raise HTTPException(409,str(exc)) from None

    @app.post("/api/followup", response_model=planner.Intent)
    def followup(query: planner.FollowUp):
        return planner.Intent.model_validate_json(planner.MockModel().propose(query.model_dump_json()))

    @app.get("/api/workspace")
    def workspace(period: str = periods.DEFAULT):
        selected = dict(data, period=period)

        def assemble(db, token):
            ensure_evm(db, selected)
            actor = data["viewer"]
            ids = reports.projects(db, actor, "portfolio")
            bundle = {kind: state(db, selected, token, kind) for kind in ("margin", "evm", "comprehensive")}
            bundle["extra"] = {p: supplementary.workspace(db, selected, p, revision(db, token)) for p in ids}
            bundle["overview"] = {p: project_data.retrieve(db, selected, p, "overview") for p in ids}
            bundle["org"] = [person for person in orgchart.chart()
                             if set(person["projects"].split("|")).intersection(ids)]
            bundle["rules"] = read_json("fixtures/routing.json")
            bundle["contacts"] = {p: {topic: requirements.authority(p, topic)
                                      for topic in ("effort", "acceptance", "recovery", "actual_hours")} for p in ids}
            bundle["fixtures"] = {key: dict(ref=msg["ref"], topic=msg["topic"], project=msg["project"], period=msg["period"])
                                  for key, msg in read_json("fixtures/supplementary.json").items()}
            bundle["diagnostics"] = dict(provider=type(planner.MockModel()).__name__,
                label="Local demonstration agent — deterministic", connection="Active · local",
                method="FastAPI on loopback · SQLite · simulated Jira, Teams and Outlook",
                tools=list(planner.Action.model_json_schema()["properties"]["tool"]["enum"]),
                copilot=session.diagnostics(), vision="Unavailable",
                screenshot=screen.status(), proposal_tools=interpretation.Proposal.model_json_schema()["properties"]["tool"]["enum"], capabilities=list(project_data.CATEGORIES))
            return bundle
        return access(assemble, period)

    @app.post("/api/chart", response_model=charts.Spec)
    def chart(query: charts.Selection):
        return access(lambda db, token: charts.plan(query, reports.projects(db, data["viewer"], "portfolio")), query.period)

    @app.get("/api/periods")
    def calendar_options():
        return dict(charts=charts.catalogue(), default=periods.DEFAULT, assessment=periods.ASSESSMENT, latest_close=periods.CLOSE,
                    periods=[periods.select(key) for key in periods.IDS])

    @app.get("/api/projects")
    def project_list():
        return access(lambda db, token: project_data.projects(db, data["viewer"]))

    @app.get("/api/projects/{project}")
    @app.get("/api/projects/{project}/{category}")
    def information(project: str, category: str = "overview", period: str = periods.DEFAULT,
                    field: str | None = None, report_type: Literal["margin", "evm"] = "margin"):
        selected = dict(data, period=period)

        def retrieve(db, token):
            if report_type == "evm" and category in ("overview", "financial"):
                ensure_evm(db, selected)
            return project_data.retrieve(db, selected, project, category, field, report_type)
        return access(retrieve, period)

    def conversation(db, cmd):
        active = chat_context(db, cmd.report_type, cmd.period)
        scope = cmd.scope if "scope" in cmd.model_fields_set else active["scope"]
        if scope not in ("portfolio", *(p["id"] for p in project_data.projects(db, data["viewer"]))):
            raise ValueError("Unknown project")
        try:
            context = periods.from_text(cmd.text, cmd.period if "period" in cmd.model_fields_set else active["period"])
        except ValueError:
            answer = "Please choose a month from January to November, Q1–Q4 or full-year 2026. Q4 and the year run through November."
            navigation, target = {}, None
        else:
            selected = dict(data, period=context.id)
            routed = cmd.model_copy(update=dict(scope=scope, period=context.id))
            if context.id == cmd.period:
                navigation, answer, target = chat(db, selected, routed)
            else:
                def other(connection, token):
                    result = chat(connection, selected, routed)
                    with connection:
                        connection.execute("UPDATE revision SET n=n+1")
                    return result
                remote, answer, target = access(other, context.id)
                navigation = {"card": remote["card"]}
        if target:
            db.execute("INSERT OR REPLACE INTO chat_context VALUES (?,?,?)",
                       (cmd.report_type, context.id, target))
        table = "evm_chat" if cmd.report_type == "evm" else "chat"
        db.execute(f"INSERT INTO {table}(question,answer) VALUES (?,?)", (cmd.text, answer))
        return navigation

    @app.post("/api/action")
    def act(cmd: Command):
        def apply(db, token):
            selected = dict(data, period=cmd.period)
            if cmd.revision != revision(db, token):
                raise ValueError("Workspace changed. Refresh before trying again.")
            if cmd.action == "reset":
                if not cmd.confirm:
                    raise ValueError("Confirm reset first")
                seed(folder, data)
                return dict(data=read(cmd.report_type, cmd.period), navigation={"reset": True})
            if cmd.report_type == "evm":
                ensure_evm(db, selected)
            navigation = conversation(db, cmd) if cmd.action == "chat" else execute(db, selected, cmd)
            with db:
                db.execute("UPDATE revision SET n=n+1")
            return dict(data=state(db, selected, token, cmd.report_type), navigation=navigation)
        return access(apply, cmd.period)

    @app.get("/api/report/{scope}/{version}")
    def output(scope: str, version: int, run: str, audience: Literal["pmo", "senior"] = "pmo",
               format: Literal["html", "json"] = "html", download: bool = False, period: str | None = None):
        def render(db, token):
            if token != run:
                raise ValueError("This demonstration has been reset.")
            r = reports.get(db, data["viewer"], scope, version, audience)
            html = format == "html"
            body = report_output.html(r) if html else json.dumps(report_output.contract(r), indent=2)
            headers = {}
            if download:
                filename = f"{r.facts.period}-{scope.replace(':', '-')}-v{version}-{audience}-{r.status}.{format}"
                headers["Content-Disposition"] = f'attachment; filename="{filename}"'
            return Response(body, media_type="text/html" if html else "application/json", headers=headers)
        return access(render, period or (run.partition("_")[2] or periods.DEFAULT))

    app.mount("/", StaticFiles(directory=ROOT / "app" / "web", html=True))
    return app


if __name__ == "__main__":
    import os
    import uvicorn
    uvicorn.run(create_app(), host="127.0.0.1", port=int(os.environ.get("PMO_PORT","8000")))
