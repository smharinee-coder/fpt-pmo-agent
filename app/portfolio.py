"""Offline portfolio CLI. All actions are local to a dedicated synthetic run."""
import argparse
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal

from . import collection, evm, orgchart, reports, workflow
from .financial_history import financial_records
from .periods import DEFAULT, select, database_period
from .margin import calculate_margin
from .planner import interpret
from .storage import ROOT, connect, read_json, require_access


def seed(path, data):
    period = select(data["period"])
    records = (data["records"] + collection.spreadsheet("close.csv")
               if period.id == DEFAULT else financial_records(data, "margin"))
    data = dict(data, records=records)
    if data.get("routing"):
        data = orgchart.prepare(data)
    db = connect(path, data)
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS reporting_context(period TEXT PRIMARY KEY)")
        if not db.execute("SELECT 1 FROM reporting_context").fetchone():
            db.execute("INSERT INTO reporting_context VALUES (?)", (period.id,))
        if database_period(db) != period.id:
            raise ValueError("Wrong period database")
    collection.setup(db)
    return db


def seed_evm(db, data):
    """Add EVM once to either a new or an existing November workspace."""
    period = select(data["period"])
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS evm_seed(period TEXT PRIMARY KEY)")
        if db.execute("SELECT 1 FROM evm_seed WHERE period=?", (data["period"],)).fetchone():
            return
        if data.get("routing") and period.id == DEFAULT:
            extra = read_json("fixtures/evm_bundle.json")["record"]
            db.execute("INSERT INTO records VALUES (?,?,?)", (extra["ref"], extra["project"], json.dumps(extra)))
        for project, field, owner in ([] if data.get("routing") else data["owners"]):
            if field == "actual_cost":
                for metric in evm.FIELDS:
                    assigned = "finance" if metric == "budget_at_completion" else owner
                    db.execute("INSERT INTO owners VALUES (?,?,?)", (project, metric, assigned))
        records = (collection.spreadsheet("evm_close.csv") if period.id == DEFAULT
                   else financial_records(data, "evm"))
        for row in records:
            db.execute("INSERT INTO records VALUES (?,?,?)", (row["ref"], row["project"], json.dumps(row)))
        db.execute("INSERT INTO evm_seed VALUES (?)", (data["period"],))


def workflows(db, data, report_type="margin"):
    if database_period(db) != data["period"]:
        raise ValueError("Wrong reporting context")
    result = {}
    for project, *_ in data["projects"]:
        require_access(db, data["viewer"], project)
        row = workflow.latest(db, data["viewer"], project, report_type, data["period"])
        if row:
            result[project] = row[0]
    return result


def begin(db, data, instruction, report_type=None):
    # Fan out a single portfolio objective through the existing project controller.
    scope = interpret(instruction, "portfolio")
    report_type = report_type or scope.get("report_type", "margin")
    if report_type not in ("evm", "margin") or scope.get("goal") != report_type or scope.get("period") != data["period"]:
        raise ValueError("Specify a portfolio margin or EVM report for the configured month and year")
    viewer = data["viewer"]
    existing = workflows(db, data, report_type)
    if report_type == "evm":
        seed_evm(db, data)
    for project, _, _ in data["projects"]:
        if project not in existing:
            existing[project] = workflow.start(
                db, viewer, project, instruction, interpreter=lambda text, name: scope.copy()
            )
        workflow.run(db, viewer, existing[project])
    return existing


def summary(db, data, report_type="margin"):
    if report_type == "evm":
        facts = reports.snapshot(db, data["viewer"], "evm:portfolio", data["period"])
        projects = {}
        for p in facts.projects:
            metrics = p.figures.model_dump(mode="json")
            projects[p.project] = dict(name=p.name, state=p.state, gaps=p.gaps,
                references=p.candidates, values={f: metrics[f] for f in p.sources},
                metrics=metrics, reported_status=p.reported_status,
                calculated_status=p.figures.status, hidden_issue=p.hidden_issue)
        return dict(projects=projects, resolved=facts.resolved, required=facts.required,
                    totals=facts.totals.model_dump(mode="json") if facts.totals else None,
                    calculated_status=facts.totals.status if facts.totals else "Unknown",
                    hidden_issues=facts.hidden_issues, cutoff=facts.cutoff, assumptions=facts.assumptions)
    if report_type != "margin":
        raise ValueError("Unknown report type")
    ids = workflows(db, data)
    if len(ids) != len(data["projects"]) or not ids:
        raise ValueError("Start a portfolio assessment first")
    result = {"projects": {}, "resolved": 0, "required": 2 * len(ids), "totals": None}
    revenue = cost = Decimal(0)
    currencies = set()
    for project, wid in ids.items():
        _, name, currency, state, ctx, _, values = collection.current(db, data["viewer"], wid)
        if ctx["period"] != data["period"]:
            raise ValueError("Mixed reporting periods")
        currencies.add(currency)
        result["resolved"] += len(values)
        result["projects"][project] = dict(name=name, state=state, values=values, gaps=ctx["gaps"],
                                            references=ctx["references"], metrics=ctx.get("metrics"))
        if state == "metrics_ready" and not ctx["gaps"]:
            revenue += values["revenue"]
            cost += values["actual_cost"]
    if (result["resolved"] == result["required"] and len(currencies) == 1
            and all(p["state"] == "metrics_ready" for p in result["projects"].values())):
        metrics = calculate_margin(revenue, cost)
        result["totals"] = dict(currency=currencies.pop(), revenue=revenue, actual_cost=cost,
                                profit=metrics["margin"], percent=metrics["percent"])
    return result


def display(db, data):
    result = summary(db, data)
    print(f"{data['period']} | Offline mock planner | Synthetic data | Illustrative metrics")
    for project, item in result["projects"].items():
        print(project, item["name"], "|", item["state"])
        for field, options in item["references"].items():
            sources = " / ".join(f"{amount} [{', '.join(refs)}]" for amount, refs in options.items())
            print(" ", field, item["gaps"].get(field, item["values"].get(field)), "|", sources or "no eligible source")
        if item["metrics"]:
            print("  Margin", item["metrics"]["percent"] + "%")
    print(f"Resolved {result['resolved']}/{result['required']}")
    t = result["totals"]
    if t is None:
        print("Portfolio margin withheld pending evidence and review.")
    else:
        print(f"{t['currency']} | Revenue {t['revenue']:,.2f} | Actual cost {t['actual_cost']:,.2f} "
              f"| Profit {t['profit']:,.2f} | Weighted margin {t['percent']}%")


def command(db, data, args):
    action = args[0]
    project = args[1] if len(args) > 1 else None
    rest = args[2:]
    viewer = data["viewer"]
    if action == "start":
        begin(db, data, " ".join(args[1:]) or input("Portfolio instruction: "))
    elif action != "status":
        wid = workflows(db, data).get(project)
        if not wid:
            raise ValueError("Start the assessment and specify an authorised project ID")
        if action == "history":
            for number, stamp, tool, details, state in workflow.history(db, viewer, wid):
                print(number, stamp, tool, state, details)
            return
        if action == "draft":
            collection.draft(db, viewer, wid, rest[0], data["channels"])
        elif action in {"edit", "reject", "approve", "send"}:
            text = " ".join(rest[1:]) if len(rest) > 1 else None
            collection.decide(db, viewer, wid, int(rest[0]), action, text)
        elif action == "reply":
            collection.receive(db, viewer, wid, read_json("fixtures/replies.json")[rest[0]])
            print(json.loads(workflow.history(db, viewer, wid)[-1][3])["summary"])
        elif action == "resolve":
            collection.resolve(db, viewer, wid, rest[0], rest[1], " ".join(rest[2:]))
        elif action != "show":
            raise ValueError("Unknown action")
        req = collection.request(db, wid)
        if req:
            print(f"#{req['id']} v{req['version']} | {req['status']} | {req['channel']} "
                  f"to {req['recipient']} | {req['field']}\n{req['body']}")
        if action == "show":
            ctx = workflow.load(db, viewer, wid)[-1]
            print(*ctx["evidence"], sep="\n")
            for field in ctx["gaps"]:
                print("  Owner of", field, ":", ctx["owners"].get(field, "unassigned"))
            for ref, payload, outcome in db.execute(
                "SELECT replies.ref,payload,outcome FROM replies JOIN requests ON requests.id=replies.request "
                "WHERE workflow=?", (wid,)):
                print(ref, outcome, json.loads(payload)["text"])
    display(db, data)


def main():
    parser = argparse.ArgumentParser(description="Offline PMO portfolio | no external traffic")
    parser.add_argument("action", choices=["reset", "start", "status", "show", "history", "draft",
                                          "edit", "approve", "reject", "send", "reply", "resolve"])
    parser.add_argument("args", nargs="*")
    options = parser.parse_args()
    data = read_json("fixtures/portfolio.json")
    folder = ROOT / "data" / "portfolio"
    folder.mkdir(parents=True, exist_ok=True)
    prior = sorted(folder.glob("run-*.db"))
    if options.action == "reset" or not prior:
        path = folder / datetime.now(timezone.utc).strftime("run-%Y%m%d-%H%M%S-%f.db")
    else:
        path = prior[-1]
    try:
        with closing(seed(path, data)) as db:
            if options.action == "reset":
                print("Fresh synthetic portfolio seeded. Previous runs retained.", path)
            else:
                command(db, data, [options.action, *options.args])
    except (IndexError, KeyError, ValueError, PermissionError, sqlite3.IntegrityError) as exc:
        parser.error(f"{exc}. Check the action, project, version and fixture arguments in README.md")


if __name__ == "__main__":
    main()
