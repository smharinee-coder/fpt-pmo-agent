"""Evidence rules and illustrative calculations. No model or network calls."""
from decimal import Decimal, ROUND_HALF_UP, localcontext
from typing import Annotated, Literal

from pydantic import BaseModel, Field, ValidationError

from .evm import FIELDS as EVM_FIELDS

Period = Annotated[str, Field(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2]|Q[1-4]|FY)$")]


class Template(BaseModel):
    calculation: Literal["margin_v1"]
    description: str
    fields: dict[str, list[Literal["official", "confirmed"]]]


class Evidence(BaseModel):
    ref: str
    project: str
    period: Period
    source: Literal["jira", "document", "message"]
    field: str
    amount: str = Field(pattern=r"^-?[0-9]{1,15}(\.[0-9]{1,2})?$")
    currency: str
    kind: Literal["official", "confirmed", "estimate"]
    owner: str | None = None


def rejection(item, period, currency, owners, allowed, acting=None):
    if item.field in EVM_FIELDS and Decimal(item.amount) < 0:
        return "negative cumulative amount"
    if item.period < period:
        return "stale period"
    if item.period != period:
        return "wrong period"
    if item.currency != currency:
        return "currency mismatch"
    if item.source == "jira":
        if item.kind != "official":
            return "invalid Jira classification"
    elif item.kind == "official":
        return "supplementary evidence cannot be official"
    elif not item.owner or (owners.get(item.field) != item.owner and
                            (acting or {}).get((item.ref, item.field)) != item.owner):
        return "unauthorised owner"
    if item.kind not in allowed:
        return f"{item.kind} does not meet template"
    return None


def calculate_margin(revenue: Decimal, actual_cost: Decimal):
    """Illustrative only. The inputs are validated decimal amounts."""
    with localcontext() as ctx:
        ctx.prec = 40
        margin = revenue - actual_cost
        percent = None
        if revenue != 0:
            percent = (margin * 100 / revenue).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {"margin": margin, "percent": percent}


def inspect_evidence(rows, project, period, currency, owners, template, log, stale=None, acting=None):
    candidates = {field: {} for field in template.fields}
    for ref, payload in rows:
        try:
            item = Evidence.model_validate_json(payload)
        except ValidationError:
            log("Excluded", f"{ref} invalid record")
            continue
        if item.project != project or item.ref != ref:
            log("Excluded", f"{ref} inconsistent identity")
            continue
        if item.field not in candidates:
            continue
        allowed = template.fields[item.field]
        reason = rejection(item, period, currency, owners, allowed, acting)
        if (stale is not None and reason == "stale period" and
                not rejection(item, item.period, currency, owners, allowed, acting)):
            stale.setdefault(item.field, []).append(dict(period=item.period, ref=ref))
        if reason:
            log("Excluded", f"{ref} {item.field} {item.amount} ({reason})")
            continue
        amount = Decimal(item.amount)
        candidates[item.field].setdefault(amount, []).append(ref)
        log("Candidate", f"{ref} {item.field} {amount} {currency}")

    gaps = {}
    values = {}
    for field, amounts in candidates.items():
        if len(amounts) == 1:
            values[field] = next(iter(amounts))
        else:
            gaps[field] = "conflict" if amounts else "missing"
            if not amounts and field in (stale or {}):
                gaps[field] = "stale"
            owner = owners.get(field, "unassigned")
            log("Review", f"{field} {gaps[field]} | owner {owner}")

    return candidates, gaps, values


def evaluate(rows, project, period, currency, owners, template, log):
    candidates, gaps, values = inspect_evidence(
        rows, project, period, currency, owners, template, log
    )
    metrics = None
    if gaps:
        log("Blocked", "Resolve gaps before calculation")
    else:
        metrics = calculate_margin(values["revenue"], values["actual_cost"])
        percent = metrics["percent"]
        label = f"{percent}%" if percent is not None else "undefined (zero revenue), review required"
        log("Calculated", f"Margin {metrics['margin']:.2f} {currency} | percentage {label}")
    return {"candidates": candidates, "gaps": gaps, "metrics": metrics}
