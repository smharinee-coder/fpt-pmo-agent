"""Run with python -m app.demo from the project folder."""
import argparse
from contextlib import closing

from pydantic import TypeAdapter

from .margin import Period, Template, evaluate
from .storage import ROOT, connect, history, read_json, require_access


def assess(db, viewer, project, period):
    name, currency = require_access(db, viewer, project)
    TypeAdapter(Period).validate_python(period)
    template = Template.model_validate(read_json("templates/margin.json"))
    if set(template.fields) != {"revenue", "actual_cost"}:
        raise ValueError("margin_v1 requires revenue and actual_cost")

    events = []

    def log(action, detail):
        events.append((viewer, project, period, action, detail))

    with db:
        log("Requirements", f"{name} | {', '.join(template.fields)} | {template.description}")
        owners = dict(db.execute("SELECT field, owner FROM owners WHERE project=?", (project,)))
        rows = db.execute("SELECT ref, payload FROM records WHERE project=? ORDER BY ref",
                          (project,)).fetchall()
        log("Retrieved", f"{len(rows)} synthetic source records")
        result = evaluate(rows, project, period, currency, owners, template, log)
        db.executemany(
            "INSERT INTO activity(viewer, project, period, action, detail) VALUES (?,?,?,?,?)",
            events,
        )
    return result, events


def main():
    parser = argparse.ArgumentParser(description="Synthetic margin readiness check")
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()
    fixture = read_json("fixtures/demo.json")
    viewer, project, period = fixture["viewer"], fixture["project"], fixture["period"]
    path = ROOT / "data" / "pmo.db"
    path.parent.mkdir(exist_ok=True)
    with closing(connect(path, fixture)) as db:
        print(f"Milestone 1 | {project} | synthetic demo | backend checks only")
        if args.history:
            for row in history(db, viewer, project):
                print(*row, sep=" | ")
        else:
            _, events = assess(db, viewer, project, period)
            for _, _, month, action, detail in events:
                print(month, action, detail, sep=" | ")


if __name__ == "__main__":
    main()
