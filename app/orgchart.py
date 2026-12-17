"""Synthetic, project-scoped routing. Contact selection grants no viewing access."""
import csv
from datetime import date

from .storage import ROOT, read_json


def chart():
    with (ROOT / "fixtures/org_chart.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len({p["id"] for p in rows}) != len(rows):
        raise ValueError("Duplicate organisation identity")
    return rows


def route(project, field, people, rules):
    scoped = {p["id"]: p for p in people if project in p["projects"].split("|")}
    today = date.fromisoformat(rules["assessment_date"])
    manager = rules["escalation_role"]

    def active(person):
        if not person:
            return False
        status = person["status"]
        if status.startswith("leave until "):
            return today > date.fromisoformat(status.split()[-1])
        return status == "active"

    def holders(role):
        return [p for p in scoped.values() if p["role"] == role]

    owner = None
    reason = "No eligible role holder"
    for role in rules["roles"][field]:
        candidates = holders(role)
        if len(candidates) > 1:
            reason = f"Ambiguous {role} assignment"
            break
        if candidates:
            owner = candidates[0]
            reason = f"Unique {role} selected by project and role precedence"
            break

    def result(person, status, detail):
        return dict(accountable_owner=owner["id"] if owner else None,
                    acting_contact=person["id"] if person else None,
                    role=person["role"] if person else None, status=status,
                    assessment_date=today.isoformat(), reason=f"{reason}. {detail}")

    if active(owner):
        return result(owner, "direct", "Owner is active.")
    if owner:
        reason += f". Owner {owner['id']} is on {owner['status']}"
        deputy = scoped.get(owner["delegate"])
        if active(deputy):
            return result(deputy, "delegated", f"Authorised delegate {deputy['id']} is covering.")
        fallback = scoped.get(owner["reports_to"])
    else:
        managers = holders(manager)
        fallback = managers[0] if len(managers) == 1 else None
    if active(fallback) and fallback["role"] == manager:
        return result(fallback, "escalated", f"Escalated to active project manager {fallback['id']}.")
    return result(None, "clarification", "No authorised contact. Ask the PMO to clarify.")


def prepare(data):
    people = chart()
    rules = read_json("fixtures/routing.json")
    routes = [(project, field, route(project, field, people, rules))
              for project, *_ in data["projects"] for field in rules["roles"]]
    owners = [(p, f, r["accountable_owner"]) for p, f, r in routes if r["accountable_owner"]]
    return dict(data, users=[(p["id"], p["name"]) for p in people], owners=owners, routes=routes)


def routes_for(db, project):
    rows = db.execute("SELECT field,accountable_owner,acting_contact,role,status,reason,assessment_date "
                      "FROM routing WHERE project=?", (project,))
    keys = ("accountable_owner", "acting_contact", "role", "status", "reason", "assessment_date")
    return {field: dict(zip(keys, values)) for field, *values in rows}


def groups(ctx):
    """Group only within this workflow's project, period and report type."""
    result = {}
    for field in ctx["gaps"]:
        contact = ctx["routing"].get(field, {}).get("acting_contact")
        if contact:
            result.setdefault(contact, []).append(field)
    return result
