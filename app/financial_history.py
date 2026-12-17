"""Build one isolated ledger from monthly flows and exact-cutoff snapshots."""
import csv
from decimal import Decimal

from . import collection, evm, orgchart
from .periods import DEFAULT, select
from .storage import ROOT, read_json


def rows(filename):
    with (ROOT / "fixtures" / filename).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def index(rows, project, months):
    result = {}
    for row in rows:
        if row["project"] != project or row["month"] not in months:
            continue
        if row["month"] in result or row["currency"] != "USD":
            raise ValueError("Overlapping or incompatible financial coverage")
        result[row["month"]] = row
    return result


def amount(value, originals, project, field, month):
    if "!" in value:
        item = originals[value]
        if (item["project"], item["field"], item["period"], item["currency"], item["kind"]) != (
                project, field, month, "USD", "confirmed"):
            raise ValueError("Incorrect linked source")
        return Decimal(item["amount"])
    return Decimal(value)


def financial_records(data, kind):
    period = select(data["period"])
    history = rows("financial_history.csv")
    close = collection.spreadsheet("close.csv")
    cumulative = collection.spreadsheet("evm_close.csv")
    originals = {r["ref"]: r for r in close + cumulative}
    november = (data["records"] + close if kind == "margin" else
                cumulative + [read_json("fixtures/evm_bundle.json")["record"]])
    accounts = orgchart.prepare(data)["owners"] if data.get("routing") else data["owners"]
    owners = {(p, field): owner for p, field, owner in accounts}
    output = []
    for project, _, currency in data["projects"]:
        if currency != "USD":
            raise ValueError("Unsupported currency")
        fields = ("revenue", "actual_cost") if kind == "margin" else evm.FIELDS
        months = period.months if kind == "margin" else period.months[-1:]
        prior = [m for m in months if m != DEFAULT]
        ledger = index(history, project, prior)
        if set(ledger) != set(prior):
            continue  # No partial sums when monthly coverage is incomplete.
        for field in fields:
            if any(not ledger[m][field] for m in prior):
                continue
            refs = [ledger[m][field] if "!" in ledger[m][field] else f"JIRA-{project}-{m}-{field}"
                    for m in prior]
            base = sum((amount(ledger[m][field], originals, project, field, m)
                        for m in prior), Decimal(0))
            if DEFAULT in months:
                for item in november:
                    if item["project"] != project or item["field"] != field:
                        continue
                    if item["period"] != DEFAULT:
                        # Only cumulative history is relevant as stale evidence.
                        if kind == "evm":
                            output.append(item)
                        continue
                    if item["currency"] != currency:
                        raise ValueError("Incompatible November source")
                    sources = refs + [item["ref"]]
                    output.append(dict(item, period=period.id, ref=period.id + ":" + "+".join(sources),
                                       amount=f"{base + Decimal(item['amount']):.2f}"))
            else:
                primary = field == "revenue"
                owner = owners.get((project, field))
                if not owner and not data.get("routing"):
                    owner = "finance" if field == "budget_at_completion" else owners.get((project, "actual_cost"))
                output.append(dict(project=project, period=period.id, field=field, currency=currency,
                                   amount=f"{base:.2f}", ref=period.id + ":" + "+".join(refs),
                                   source="jira" if primary else "document",
                                   kind="official" if primary else "confirmed",
                                   owner=None if primary else owner))
    return output


def scoped_replies(messages, data, kind):
    period = select(data["period"])
    if period.id == DEFAULT:
        return messages
    if period.closed:
        return {}
    result = {}
    flows = financial_records(data, kind) if kind == "margin" else []
    for key, msg in messages.items():
        if msg["period"] != DEFAULT or key in ("partial", "wrong-owner"):
            continue
        # A fresh confirmation must explicitly name the period and cutoff.
        text = msg["text"].replace("November 2026", period.label)
        if kind == "margin":
            field, project = msg["field"], msg["project"]
            classification = "estimate" if field == "actual_cost" else "confirmed"
            basis = next((r for r in flows if r["project"] == project and r["field"] == field
                          and r["kind"] == classification), None)
            if basis is None:
                continue
            if field == "actual_cost":
                confirmed = Decimal(collection.extract(msg, dict(msg, recipient=msg["sender"]))[0]["amount"])
                estimate = next(r for r in collection.spreadsheet("close.csv")
                                if r["project"] == project and r["field"] == field
                                and r["period"] == DEFAULT and r["kind"] == "estimate")
                total = Decimal(basis["amount"]) - Decimal(estimate["amount"]) + confirmed
                text = f"The confirmed actual cost for {period.label} is USD {total:.2f}."
            else:
                text = f"The approved revenue for {period.label} is USD {basis['amount']}."
        scoped = dict(msg, ref=f"{period.id}:{msg['ref']}", period=period.id, text=text)
        scoped.pop("attachment", None)
        result[period.id + ":" + key] = scoped
    return result
