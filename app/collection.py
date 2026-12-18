"""Local human decisions and simulated correspondence. No network or model client."""
from .periods import select
from decimal import Decimal
import csv
import hashlib
import json
import re

from . import workflow, recommendation
from .margin import Evidence, rejection
from .storage import ROOT


def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS requests(
        id INTEGER PRIMARY KEY, workflow INTEGER REFERENCES workflows, project TEXT,
        period TEXT, field TEXT, recipient TEXT, channel TEXT, body TEXT,
        version INTEGER, status TEXT, approved_by TEXT, approved_at TEXT);
    CREATE UNIQUE INDEX IF NOT EXISTS one_pending ON requests(project,period,field)
        WHERE status IN ('draft','approved','sent');
    CREATE TABLE IF NOT EXISTS replies(
        ref TEXT PRIMARY KEY, request INTEGER REFERENCES requests, payload TEXT,
        outcome TEXT, received TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    columns = {row[1] for row in db.execute("PRAGMA table_info(requests)")}
    for column in ("fields", "routing", "approval_digest"):
        if column not in columns:
            db.execute(f"ALTER TABLE requests ADD COLUMN {column} TEXT")


def spreadsheet(filename):
    """Use only packaged demo CSVs. Never open a path supplied in message text."""
    if filename not in {"close.csv", "gamma-approval.csv", "evm_close.csv"}:
        raise ValueError("Unknown demo attachment")
    with (ROOT / "fixtures" / filename).open(encoding="utf-8", newline="") as stream:
        return [dict(row, ref=f"{filename}!E{line}", source="document")
                for line, row in enumerate(csv.DictReader(stream), 2)]


def current(db, viewer, wid):
    project, name, currency, _, state, ctx = workflow.load(db, viewer, wid)
    if "snapshot" not in ctx:
        raise ValueError("Complete retrieval first")
    fingerprint, owners, values = workflow.evidence(db, project, currency, ctx)
    if fingerprint != ctx["snapshot"] or ctx["remaining"]:
        raise ValueError("Evidence changed or retrieval incomplete. Reassessment required.")
    return project, name, currency, state, ctx, owners, values


def request(db, wid):
    cursor = db.execute("SELECT * FROM requests WHERE workflow=? ORDER BY id DESC LIMIT 1", (wid,))
    row = cursor.fetchone()
    return describe(dict(zip([col[0] for col in cursor.description], row))) if row else None


def describe(req):
    req["fields"] = json.loads(req["fields"]) if req.get("fields") else [req["field"]]
    req["routing"] = json.loads(req.get("routing") or "{}")
    req["item_count"] = len(req["fields"])
    return req


def approval_digest(req):
    keys = ("id", "workflow", "recipient", "channel", "project", "period", "field",
            "fields", "body", "version", "routing")
    content = json.dumps({k: req[k] for k in keys}, sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()


def proposed(ctx, owners, field):
    if field not in ctx["gaps"]:
        raise ValueError("Choose an unresolved field")
    route = ctx["routing"].get(field)
    contact = route["acting_contact"] if route else owners.get(field)
    if not contact:
        raise ValueError("No authorised contact. Ask PMO for clarification.")
    fields = ctx["groups"].get(contact, [field])
    return contact, fields, {f: ctx["routing"][f] for f in fields if f in ctx["routing"]}


def validate_request(req, project, ctx, owners):
    contact, fields, routing = proposed(ctx, owners, req["field"])
    if (req["recipient"] != contact or req["fields"] != fields or req["routing"] != routing
            or req["period"] != ctx["period"] or req["project"] != project):
        raise PermissionError("Request scope or authority changed. Draft again.")


def check_approval(req, viewer):
    if (req["approved_by"] != viewer or not req["approved_at"]
            or req["approval_digest"] != approval_digest(req)):
        raise PermissionError("Missing or changed approval")


def prompt(ctx, field, currency):
    label = field.replace("_", " ")
    details = [f"{currency} {amount} ({', '.join(refs)})"
               for amount, refs in ctx["references"][field].items()]
    if details:
        reason = "Reconcile conflicting records showing " + " and ".join(details) + "."
    elif ctx["gaps"][field] == "stale":
        old = ", ".join(f"{r['period']} ({r['ref']})" for r in ctx["stale"][field])
        reason = f"The available {label} record relates to {old}."
    else:
        reason = f"Confirmed {label} is missing."
    for note in ctx["evidence"]:
        if f" {field} " in note and "(estimate " in note:
            reason += f" {note.split()[0]} contains only an estimate of {currency} {note.split()[2]}."
    return f"{reason} Please confirm {label} for {select(ctx['period']).label} in {currency} and provide a source."


def insert_request(db, wid, project, period, owner, channel, body, version, fields, routing):
    """Called under the caller's write lock for both collection paths."""
    field = fields[0]
    rid = db.execute("INSERT INTO requests(workflow,project,period,field,recipient,channel,body,"
                     "version,fields,routing,status) VALUES (?,?,?,?,?,?,?,?,?,?,'draft')",
                     (wid, project, period, field, owner, channel, body, version,
                      json.dumps(fields), json.dumps(routing))).lastrowid
    return rid


def transition_request(db, req, viewer, action, text=None, recipient=None):
    """Apply an exact-version decision after the caller validates scope and routing."""
    state = req["status"]
    transitions = {"edit": ("draft", "approved"), "approve": ("draft",),
                   "reject": ("draft", "approved"), "send": ("approved",)}
    if state not in transitions.get(action, ()):
        raise ValueError("Invalid request transition")
    owner = req["recipient"]
    if not owner or (recipient or req["recipient"]) != owner:
        raise PermissionError("Only the assigned field owner can be contacted")
    if action != "edit" and (recipient is not None or text is not None):
        raise ValueError("Edit separately before approval")
    rid = req["id"]
    if action == "edit":
        if not text or not text.strip() or len(text) > 1500 or not text.isprintable():
            raise ValueError("Enter a printable message of 1 to 1500 characters")
        db.execute("UPDATE requests SET version=version+1,body=?,recipient=?,status='draft',"
                   "approval_digest=NULL,approved_by=NULL,approved_at=NULL WHERE id=?", (text, owner, rid))
    elif action == "approve":
        db.execute("UPDATE requests SET status='approved',approved_by=?,approval_digest=?,approved_at=CURRENT_TIMESTAMP "
                   "WHERE id=?", (viewer, approval_digest(req), rid))
    elif action == "reject":
        db.execute("UPDATE requests SET status='rejected',approval_digest=NULL,approved_by=NULL,approved_at=NULL WHERE id=?", (rid,))
    else:
        check_approval(req, viewer)
        db.execute("UPDATE requests SET status='sent' WHERE id=?", (rid,))


def draft(db, viewer, wid, field, channels):
    with db:
        db.execute("BEGIN IMMEDIATE")
        project, name, currency, state, ctx, owners, _ = current(db, viewer, wid)
        if state not in ("awaiting_request_approval", "awaiting_conflict_resolution", "rejected"):
            raise ValueError("Cannot draft in this state")
        owner, fields, routing = proposed(ctx, owners, field)
        previous = request(db, wid)
        if (previous and previous["status"] == "answered" and previous["item_count"] > 1
                and field in previous["fields"] and ctx["gaps"][field] == "conflict"):
            raise ValueError("Review the competing sources and record a PMO decision")
        channel = channels.get(owner)
        if channel not in ("Teams", "Outlook"):
            raise ValueError("No simulated channel for this owner")
        pending = db.execute("SELECT field,fields FROM requests WHERE project=? AND period=? "
                             "AND status IN ('draft','approved','sent')", (project, ctx["period"]))
        for first, raw in pending:
            if set(fields).intersection(json.loads(raw) if raw else [first]):
                raise ValueError("A request is already pending")
        version = db.execute("SELECT COALESCE(MAX(version),0)+1 FROM requests "
                             "WHERE workflow=?", (wid,)).fetchone()[0]
        field = fields[0]
        body = f"Hello, we are preparing the {select(ctx['period']).label} {ctx.get('report_type', 'margin')} review for {name}."
        for number, item in enumerate(fields, 1):
            body += f" {number}. " + prompt(ctx, item, currency)
        rid = insert_request(db, wid, project, ctx["period"], owner, channel, body, version, fields, routing)
        workflow.save(db, wid, ctx, "draft", "draft_request",
                      {"summary": body, "recipient": owner, "channel": channel,
                       "version": version, "request": rid, "field": field, "fields": fields,
                       "routing": routing, "actor": viewer})
        return request(db, wid)


def decide(db, viewer, wid, version, action, text=None, recipient=None):
    """Edits revoke approval. Delivery is a local status and immutable step only."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        project, _, _, state, ctx, owners, _ = current(db, viewer, wid)
        req = request(db, wid)
        if not req or req["version"] != version or req["status"] != state:
            raise ValueError("Stale request or version")
        validate_request(req, project, ctx, owners)
        owner, rid = req["recipient"], req["id"]
        transition_request(db, req, viewer, action, text, recipient)
        updated = request(db, wid)
        state = "awaiting_response" if action == "send" else updated["status"]
        title = "Simulated delivery" if action == "send" else action
        workflow.save(db, wid, ctx, state, action,
                      {"summary": f"{title} #{rid} v{updated['version']} via {req['channel']} to {owner}",
                       "actor": viewer, "request": updated})
        return updated


def extract(message, req):
    """Require explicit confirmation wording and match sender, month, field and currency."""
    if message["sender"] != req["recipient"]:
        raise ValueError("Unauthorised sender")
    if any(message[key] != req[key] for key in ("project", "period", "field", "channel")):
        raise ValueError("Incorrect project, period, field or channel")
    period_label = re.escape(select(req["period"]).label)
    label = {"actual_cost": "confirmed actual cost", "revenue": "approved revenue"}.get(
        req["field"], "confirmed " + req["field"].replace("_", " "))
    pattern = (rf"\bThe {label} for {period_label} is "
               rf"{re.escape(message['currency'])} ([0-9]{{1,3}}(?:,[0-9]{{3}})+|[0-9]+)(?:\.([0-9]{{2}}))?\.(?=\s|$)")
    # Only extract complete affirmative sentences. A substring in a hypothetical
    # or negated sentence must not become a financial fact.
    matches = re.findall(r"(?:^|(?<=[.!?])\s+|\n)(?:After reconciliation, )?" + pattern, message["text"], re.I)
    if len(matches) != 1:
        raise ValueError("Partial or ambiguous response. Explicit confirmation required.")
    whole, fraction = matches[0]
    amount = whole.replace(",", "") + "." + (fraction or "00")
    items = [dict(ref=message["ref"], source="message", amount=amount, kind="confirmed",
                  project=req["project"], period=req["period"], field=req["field"],
                  currency=message["currency"], owner=message["sender"])]
    if message.get("attachment"):
        items.extend(spreadsheet(message["attachment"]))
    return items


def extract_reply(message, req):
    """A bundle succeeds as a unit. Reuse the single-field confirmation grammar."""
    if (message.get("version", req["version"]) != req["version"]
            or message.get("request_version", req["version"]) != req["version"]
            or message.get("request_id", req["id"]) != req["id"]):
        raise ValueError("Incorrect request version")
    if message.get("sender") != req["recipient"]:
        raise ValueError("Unauthorised sender")
    if message.get("fields", [message.get("field")]) != req["fields"]:
        raise ValueError("Incorrect requested fields")
    if len(req["fields"]) == 1:
        return extract(message, req)
    if message.get("attachment") or "field" in message:
        raise ValueError("Unexpected attachment or field on bundled response")
    if any(message.get(k) != req[k] for k in ("project", "period", "channel")):
        raise ValueError("Incorrect project, period or channel")
    items = []
    for number, field in enumerate(req["fields"], 1):
        part = dict(message, field=field, ref=f"{message['ref']}#{number}")
        try:
            items.extend(extract(part, dict(req, field=field)))
        except ValueError:
            raise ValueError("Partial reply. Every item in the request needs an explicit confirmation. "
                             f"Missing or ambiguous: {field.replace('_', ' ')}.") from None
    # Reject additional claims instead of choosing between conflicting sentences.
    claims = re.findall(r"\b(?:confirmed|approved)\b[^.!?]*\bis\s+[A-Z]{3}\s+\d", message["text"], re.I)
    amounts = re.findall(r"\b[A-Z]{3}\s+[0-9]", message["text"], re.I)
    if len(claims) != len(items) or len(amounts) != len(items):
        raise ValueError("Ambiguous bundled confirmations")
    return items


def restart(db, viewer, wid, ctx, event, detail):
    scope = {k: ctx[k] for k in ("period", "goal", "resolutions", "report_type") if k in ctx}
    workflow.save(db, wid, scope, "planning", event, dict(detail, actor=viewer))


def receive(db, viewer, wid, message):
    with db:
        db.execute("BEGIN IMMEDIATE")
        project, _, currency, state, ctx, owners, _ = current(db, viewer, wid)
        req = request(db, wid)
        if state != "awaiting_response" or not req or req["status"] != "sent":
            raise ValueError("An approved, delivered request is required")
        template = workflow.template_for(ctx.get("report_type", "margin"))
        validate_request(req, project, ctx, owners)
        check_approval(req, viewer)
        if "field" in message and message["field"] not in template.fields:
            raise ValueError("Reply belongs to another report or unsupported field")
        ref = message["ref"]
        if db.execute("SELECT 1 FROM replies WHERE ref=?", (ref,)).fetchone():
            raise ValueError("Reply already processed")
        try:
            if message.get("currency") != currency:
                raise ValueError("Incorrect currency")
            items = extract_reply(message, req)
            authorised = dict.fromkeys(req["fields"], req["recipient"])
            for row in items:
                item = Evidence.model_validate(row)
                if (item.project != project or item.field not in req["fields"] or item.owner != req["recipient"] or item.kind != "confirmed"
                        or rejection(item, ctx["period"], currency, authorised, template.fields[item.field])):
                    raise ValueError("Invalid evidence or source authority")
        except (ValueError, KeyError, TypeError) as exc:
            outcome = str(exc) if type(exc) is ValueError else "Malformed evidence"
            items = []
        else:
            outcome = "Accepted for revalidation"
        message = dict(message, matched_request_id=req["id"], matched_version=req["version"])
        db.execute("INSERT INTO replies(ref,request,payload,outcome) VALUES (?,?,?,?)",
                   (ref, req["id"], json.dumps(message), outcome))
        detail = {"summary": f"{ref} from {message.get('sender', 'unknown')} | {outcome}",
                  "ref": ref, "request": req["id"], "sources": [item["ref"] for item in items]}
        if not items:
            workflow.save(db, wid, ctx, state, "excluded_reply", detail)
            return state
        db.executemany("INSERT INTO records VALUES (?,?,?)",
                       [(item["ref"], project, json.dumps(item)) for item in items])
        for item in items:
            if item["owner"] != owners.get(item["field"]):
                db.execute("INSERT INTO acting_sources VALUES (?,?,?,?,?,?,?)",
                           (item["ref"], project, item["field"], item["owner"],
                            req["id"], req["version"], json.dumps(item)))
        db.execute("UPDATE requests SET status='answered' WHERE id=?", (req["id"],))
        restart(db, viewer, wid, ctx, "response", detail)
    return workflow.run(db, viewer, wid)


def resolve(db, viewer, wid, field, ref, reason, review_id=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        project, _, unit, state, ctx, _, values = current(db, viewer, wid)
        if state != "awaiting_conflict_resolution" or ctx["gaps"].get(field) != "conflict":
            raise ValueError("No open conflict for this field")
        if any(field in group and len(group) > 1 for group in ctx["groups"].values()):
            raise ValueError("Complete the grouped clarification before resolving this conflict")
        advice = recommendation.assess(db, viewer, wid, project, unit, ctx, field, values)
        if review_id is not None and review_id != advice.review_id:
            raise ValueError("Recommendation changed. Review the refreshed evidence.")
        options = ctx["references"][field]
        amount = next((value for value, refs in options.items() if ref in refs), None)
        if amount is None or not reason.strip():
            raise ValueError("Select an eligible source and supply a reason")
        decision = {"amount": amount, "options": options, "ref": ref, "reason": reason}
        ctx.setdefault("resolutions", {})[field] = decision
        disposition = ("abstained" if not advice.recommended_ref else
                       "accepted" if Decimal(amount) == Decimal(advice.value) else "overridden")
        restart(db, viewer, wid, ctx, "resolve",
                {"summary": f"Selected {field} {amount} from {ref}. {reason}",
                 "recommendation": advice.model_dump(), "disposition": disposition,
                 "review_acknowledged": review_id is not None, **decision})
    return workflow.run(db, viewer, wid)
