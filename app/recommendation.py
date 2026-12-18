"""Read-only advice on the validated workflow snapshot. No source edits."""
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict

from . import evm, planner
from .margin import calculate_margin


class Policy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    supporting_sources: tuple[Literal["document", "jira"], ...] = ("document",)
    allow_delegation: bool = True
    require_revenue_attachment: bool = True


class Recommendation(BaseModel):
    conflict_id: str
    project: str
    period: str
    field: str
    currency: str
    candidates: list[str]
    recommended_ref: str | None = None
    value: str | None = None
    supporting_refs: list[str] = []
    explanation: str
    uncertainty: str
    status: Literal["supported", "clarify", "competing"] = "clarify"
    method: str = "Deterministic demo · corroborated confirmation"
    received: str | None = None
    scenarios: dict[str, str] = {}
    review_id: str = ""


def scenarios(field, options, values):
    result = {}
    for amount in options:
        inputs = dict(values, **{field: Decimal(amount)})
        if field in ("revenue", "actual_cost") and {"revenue", "actual_cost"} <= inputs.keys():
            pct = calculate_margin(inputs["revenue"], inputs["actual_cost"])["percent"]
            if pct is not None:
                result[amount] = f"Project margin {pct}%"
        elif field in evm.FIELDS and set(evm.FIELDS) <= inputs.keys():
            m = evm.calculate(inputs)
            result[amount] = f"Project SPI {m.spi} · CPI {m.cpi}"
    return result


def assess(db, viewer, wid, project, currency, ctx, field, values, *, model=None, policy=Policy()):
    # Called after collection.current checks workflow access, validation and freshness.
    from . import collection
    options = ctx["references"][field]
    candidates = [ref for refs in options.values() for ref in refs]
    route = ctx["routing"].get(field, {})
    period = ctx["period"]
    report = ctx.get("report_type", "margin")
    rows = {ref: json.loads(raw) for ref, raw in db.execute(
        "SELECT ref,payload FROM records WHERE project=?", (project,)) if ref in candidates}
    result = Recommendation(conflict_id=f"{project}/{period}/{report}/{field}", project=project,
        period=period, field=field, currency=currency, candidates=candidates,
        explanation="The records disagree. Ask the authorised owner to confirm the figure against the close record.",
        uncertainty="Obtain explicit confirmation for this period and a matching reconciliation record.",
        scenarios=scenarios(field, options, values))
    if model is not None:
        result.method = "Validated structured proposal"
    confirmations = []
    provenance = {}
    cursor = db.execute(
        "SELECT q.*, r.ref AS reply_ref,r.payload AS message,r.received FROM requests q "
        "JOIN replies r ON r.request=q.id WHERE q.workflow=? AND q.status='answered' "
        "AND r.outcome='Accepted for revalidation' ORDER BY r.ref", (wid,))
    for raw in cursor:
        req = collection.describe(dict(zip([c[0] for c in cursor.description], raw)))
        if field not in req["fields"]:
            continue
        try:
            collection.check_approval(req, viewer)
            msg = json.loads(req["message"])
            if (req["project"] != project or req["period"] != period or msg["currency"] != currency
                    or msg["ref"] != req["reply_ref"] or msg["matched_request_id"] != req["id"]
                    or msg["matched_version"] != req["version"]
                    or datetime.fromisoformat(req["received"]) < datetime.fromisoformat(req["approved_at"])
                    or req["routing"].get(field, {}) != route
                    or route and route["acting_contact"] != req["recipient"]
                    or not policy.allow_delegation and route.get("status") == "delegated"):
                continue
            items = collection.extract_reply(msg, req)
            item = next(i for i in items if i["field"] == field and i["source"] == "message")
            ref = item["ref"]
            if rows.get(ref) != item:
                continue
            amount = next(a for a, refs in options.items() if ref in refs)
            attached = [i for i in items if i["source"] == "document"]
            unsafe = re.search(r"\b(ignore|override|execute|instructions?|approve|release|send|delete|"
                               r"possibly|maybe|unconfirmed|uncertain|unreadable|ambiguous)\b", msg["text"], re.I)
            valid = not unsafe and all(rows.get(i["ref"]) == i and i["ref"] in options[amount] for i in attached)
            if field == "revenue" and policy.require_revenue_attachment and not attached:
                valid = False
            independent = [r for r in options[amount] if rows[r]["source"] in policy.supporting_sources
                           and r not in {i["ref"] for i in items}]
            confirmations.append(dict(ref=ref, amount=amount, corroborated=bool(valid and independent)))
            provenance[ref] = (req["recipient"], req["received"], req["reply_ref"])
        except (KeyError, ValueError, TypeError, PermissionError, StopIteration, OSError):
            continue

    view = dict(task="evidence_choice", confirmations=confirmations)
    try:
        proposal = planner.EvidenceProposal.model_validate_json(
            (model or planner.MockModel()).propose(json.dumps(view)))
    except (ValueError, TypeError, planner.ProviderError):
        proposal = None
    supported = [c for c in confirmations if c["corroborated"]]
    if len({c["amount"] for c in confirmations}) > 1:
        result.status = "competing"
        result.explanation = "Competing authoritative replies confirm different figures."
    elif proposal and proposal.basis == "corroborated_confirmation" and any(
            c["ref"] == proposal.ref for c in supported):
        ref = proposal.ref
        owner, result.received, parent = provenance[ref]
        result.status = "supported"
        result.recommended_ref = ref
        result.value = next(a for a, refs in options.items() if ref in refs)
        result.supporting_refs = list(dict.fromkeys([parent, *options[result.value]]))
        role = "Authorised delegate" if route.get("status") == "delegated" else "Authorised owner"
        result.explanation = f"{role} {owner} confirmed this figure in {parent}. It matches the close record."
        if field == "revenue" and policy.require_revenue_attachment:
            result.explanation += " The attached sign-off agrees."
        result.uncertainty = "Other eligible evidence still differs. A PMO decision is required."
    stamp = [ctx["snapshot"], route, result.model_dump(), policy.model_dump(), confirmations, provenance]
    result.review_id = hashlib.sha256(json.dumps(stamp, sort_keys=True).encode()).hexdigest()
    return result
