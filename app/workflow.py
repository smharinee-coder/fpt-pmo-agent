"""Small SQLite-backed controller. The model proposes, this module authorises."""
import hashlib
import json
from decimal import Decimal

from pydantic import ValidationError

from . import evm, orgchart
from .margin import Template, calculate_margin, inspect_evidence
from .planner import Action, MockModel, ProviderError, interpret
from .storage import read_json, require_access

ACTIVE = {"planning", "collecting", "validating"}


def start(db, viewer, project, instruction, *, interpreter=interpret):
    name, _ = require_access(db, viewer, project)
    scope = interpreter(instruction, name)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if require_access(db, viewer, project)[0] != name:
            raise PermissionError("Project changed during interpretation")
        return db.execute(
            "INSERT INTO workflows(viewer,project,instruction,state,context) VALUES (?,?,?,?,?)",
            (viewer, project, instruction, "planning", json.dumps(scope))
        ).lastrowid


def load(db, viewer, workflow):
    row = db.execute("SELECT project,instruction,state,context FROM workflows "
                     "WHERE id=? AND viewer=?", (workflow, viewer)).fetchone()
    if not row:
        raise PermissionError("Workflow access denied")
    project, instruction, state, raw = row
    name, currency = require_access(db, viewer, project)
    return project, name, currency, instruction, state, json.loads(raw)


def history(db, viewer, workflow):
    load(db, viewer, workflow)
    return db.execute("SELECT number,created,action,observation,state FROM steps "
                      "WHERE workflow=? ORDER BY number", (workflow,)).fetchall()


def save(db, workflow, ctx, state, action, result):
    number = db.execute("SELECT COUNT(*) FROM steps WHERE workflow=?", (workflow,)).fetchone()[0]
    db.execute("INSERT INTO steps(workflow,number,action,observation,state) VALUES (?,?,?,?,?)",
               (workflow, number + 1, action, json.dumps(result), state))
    db.execute("UPDATE workflows SET state=?,context=? WHERE id=?",
               (state, json.dumps(ctx), workflow))
    return state


def clarify(db, viewer, workflow, instruction):
    """Only an explicit user clarification can restart an ambiguous request."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        _, name, _, _, state, _ = load(db, viewer, workflow)
        scope = interpret(instruction, name)
        if state != "awaiting_clarification" or not scope:
            raise ValueError("Expected a pending clarification and one complete instruction")
        db.execute("UPDATE workflows SET instruction=? WHERE id=?", (instruction, workflow))
        save(db, workflow, scope, "planning", "user_clarification", {"summary": instruction})


def latest(db, viewer, project, report_type, period):
    return db.execute("""
        SELECT id FROM workflows WHERE viewer=? AND project=?
        AND COALESCE(json_extract(context,'$.report_type'),'margin')=?
        AND json_extract(context,'$.period')=? ORDER BY id DESC LIMIT 1
    """, (viewer, project, report_type, period)).fetchone()


def template_for(report_type):
    if report_type == "evm":
        return evm.template()
    if report_type != "margin":
        raise ValueError("Unknown report type")
    template = Template.model_validate(read_json("templates/margin.json"))
    if set(template.fields) != {"revenue", "actual_cost"}:
        raise ValueError("Invalid margin template")
    return template


def evidence(db, project, currency, ctx):
    """Fingerprint only the selected report's fields, including excluded periods."""
    template = template_for(ctx.get("report_type", "margin"))
    owners = dict(db.execute("SELECT field, owner FROM owners WHERE project=? ORDER BY field", (project,)))
    rows = db.execute("SELECT ref,payload FROM records WHERE project=? ORDER BY ref",
                      (project,)).fetchall()
    owners = {f: owner for f, owner in owners.items() if f in template.fields}
    relevant = []
    groups = {}
    for ref, raw in rows:
        try:
            item = json.loads(raw)
            if item.get("field") not in template.fields:
                continue
            source = item.get("source")
        except (ValueError, AttributeError):
            source = None
        if source not in ("jira", "message", "document"):
            raise ValueError("Unrecognised source")
        relevant.append((ref, raw))
        groups.setdefault(source, []).append((ref, raw))

    fingerprint = hashlib.sha256(repr((relevant, owners, currency, template)).encode()).hexdigest()
    selected = [row for s in ctx["seen"] for row in groups.get(s, [])]
    notes = []
    routes = orgchart.routes_for(db, project)
    ctx["routing"] = {f: routes[f] for f in template.fields if f in routes}
    ctx["stale"] = {}
    # Only an exact previously accepted payload can use acting authority.
    acting = {(ref, field): contact for ref, field, contact in db.execute(
        "SELECT a.ref,a.field,a.contact FROM acting_sources a JOIN records r USING(ref,project) "
        "WHERE a.project=? AND a.payload=r.payload", (project,))}
    ctx["acting_sources"] = {ref: contact for (ref, f), contact in acting.items() if f in template.fields}
    candidates, gaps, values = inspect_evidence(
        selected, project, ctx["period"], currency, owners, template,
        lambda event, detail: notes.append(detail) if event in ("Candidate", "Excluded") else None,
        stale=ctx["stale"] if routes else None, acting=acting
    )
    ctx.update(fields=list(template.fields), remaining=sorted(set(groups) - set(ctx["seen"])),
               gaps=gaps, zero=values.get("revenue") == 0, evidence=notes,
               references={f: {str(k): v for k, v in amounts.items()}
                           for f, amounts in candidates.items()})
    # A PMO decision applies only to the exact competing evidence reviewed.
    # Never overwrite a source record or resolve based on retrieval order.
    if not ctx["remaining"]:
        for field, decision in ctx.get("resolutions", {}).items():
            if gaps.get(field) == "conflict" and ctx["references"][field] == decision["options"]:
                values[field] = Decimal(decision["amount"])
                del gaps[field]
                notes.append(f"PMO selected {decision['ref']} for {field}")
    ctx["groups"] = orgchart.groups(ctx)
    return fingerprint, owners, values


def registry(state, ctx):
    """Exact allowed calls for this state. No caller-supplied scope or amounts."""
    if state == "planning":
        return [Action(tool="requirements" if ctx else "clarify")]
    if state not in {"collecting", "validating"}:
        return []
    calls = [Action(tool="retrieve", source=s) for s in ctx["remaining"]]
    gaps = ctx["gaps"]
    lookups = [Action(tool="owner", field=f) for f in gaps if f not in ctx["owners"]]
    if calls:
        return calls + (lookups if ctx["seen"] else [])
    if ctx["goal"] == "readiness":
        return lookups + [Action(tool="finish_check")]
    if any(len(fields) > 1 for fields in ctx["groups"].values()):
        return lookups or [Action(tool="request_approval")]
    if "conflict" in gaps.values():
        return lookups + [Action(tool="review_conflict")]
    if lookups:
        return lookups
    if gaps:
        return [Action(tool="request_approval")] if all(ctx["owners"].values()) else []
    return [Action(tool="review_zero" if ctx["zero"] else "calculate")]


def step(db, viewer, workflow, model):
    with db:
        db.execute("BEGIN IMMEDIATE")
        before = load(db, viewer, workflow)
        project, name, currency, instruction, state, ctx = before
        if state not in ACTIVE:
            return state

        def block(reason):
            return save(db, workflow, ctx, "blocked", "stop", {"summary": reason})

        if state != "planning":
            try:
                fingerprint, owners, values = evidence(db, project, currency, ctx)
            except ValueError:
                return block("Invalid evidence source or template")
            if fingerprint != ctx["snapshot"]:
                return block("Source data changed. Start a fresh assessment.")
        allowed = registry(state, ctx)
        if not allowed:
            return block("No authorised owner or valid next action")
        observation = dict(ctx, instruction=instruction, project=name, state=state,
                           allowed=[a.model_dump(exclude_none=True) for a in allowed])
        # No writer lock while an external model is thinking. Compare the initial
        # workflow and revalidate the evidence under a fresh lock before execution.
        db.commit()
        error = None
        try:
            proposal = model.propose(json.dumps(observation))
        except ProviderError as exc:
            error = str(exc)
        db.execute("BEGIN IMMEDIATE")
        current = load(db, viewer, workflow)
        if current != before:
            raise ValueError("Workflow changed while awaiting model response. Proposal discarded.")
        if state != "planning":
            try:
                fingerprint, owners, values = evidence(db, project, currency, ctx)
            except ValueError:
                return block("Invalid evidence source or template")
            if fingerprint != ctx["snapshot"]:
                return block("Source data changed. Start a fresh assessment.")
        if error is not None:
            return block(error)
        try:
            action = Action.model_validate_json(proposal)
        except (ValidationError, TypeError):
            return block("Rejected malformed model proposal")
        if action not in allowed:
            return block("Rejected tool or arguments for current state")

        def record(next_state, summary, **data):
            return save(db, workflow, ctx, next_state, action.model_dump_json(exclude_none=True),
                        dict(summary=summary, **data))

        if action.tool == "clarify":
            return record("awaiting_clarification", f"Specify a margin request for {name}, one month and year.")
        if action.tool == "requirements":
            ctx.update(seen=[], owners={})
            try:
                ctx["snapshot"], _, _ = evidence(db, project, currency, ctx)
            except ValueError:
                return block("Invalid evidence source or template")
            return record("collecting", f"{ctx['period']} | required: {', '.join(ctx['fields'])}",
                          available=ctx["remaining"])
        if action.tool == "retrieve":
            ctx["seen"].append(action.source)
            evidence(db, project, currency, ctx)
            summary = ", ".join(f"{k} {v}" for k, v in ctx["gaps"].items()) or "Inputs present"
            return record("validating", summary, evidence=ctx["evidence"], gaps=ctx["gaps"],
                          remaining=ctx["remaining"])
        if action.tool == "owner":
            route = ctx["routing"].get(action.field)
            owner = route["acting_contact"] if route else owners.get(action.field)
            if route and not owner:
                return record("awaiting_pmo_clarification", route["reason"], routing=route)
            ctx["owners"][action.field] = owner
            return record("validating", f"{action.field} | contact {owner or 'unassigned'}", routing=route)
        if action.tool == "finish_check":
            issues = [f"{field} {reason}" for field, reason in ctx["gaps"].items()]
            if ctx["zero"]:
                issues.append("zero revenue")
            return record("check_complete", ", ".join(issues) or "Inputs ready",
                          gaps=ctx["gaps"], zero=ctx["zero"])
        if action.tool == "review_conflict":
            return record("awaiting_conflict_resolution", "PMO must resolve competing values",
                          references=ctx["references"], gaps=ctx["gaps"], groups=ctx["groups"])
        if action.tool == "request_approval":
            return record("awaiting_request_approval", "PMO review needed. No request drafted or sent.",
                          missing={f: ctx["owners"][f] for f in ctx["gaps"]},
                          groups=ctx["groups"], stale=ctx["stale"])
        if action.tool == "review_zero":
            return record("awaiting_review", "Revenue is zero. Margin percentage undefined.")
        if action.tool == "calculate":
            if ctx.get("report_type") == "evm":
                metrics = evm.calculate(values)
                ctx["metrics"] = metrics.model_dump(mode="json")
                status = "awaiting_review" if metrics.status == "Unknown" else "metrics_ready"
                return record(status, f"EVM {metrics.status} | SPI {metrics.spi} | CPI {metrics.cpi}",
                              metrics=ctx["metrics"], references=ctx["references"])
            metrics = calculate_margin(values["revenue"], values["actual_cost"])
            ctx["metrics"] = {key: str(value) for key, value in metrics.items()}
            return record("metrics_ready", f"Illustrative margin {metrics['margin']:.2f} {currency} "
                          f"({metrics['percent']}%). No final report.", metrics=ctx["metrics"],
                          references=ctx["references"])
        return block("Unsupported action")


def run(db, viewer, workflow, model=None, limit=15):
    if not 1 <= limit <= 100:
        raise ValueError("Iteration limit must be 1 to 100")
    if model is None:
        model = MockModel()
    for _ in range(limit):
        state = step(db, viewer, workflow, model)
        if state not in ACTIVE:
            return state
    with db:
        db.execute("BEGIN IMMEDIATE")
        *_, state, ctx = load(db, viewer, workflow)
        if state not in ACTIVE:
            return state
        return save(db, workflow, ctx, "blocked", "stop", {"summary": "Iteration limit reached"})
