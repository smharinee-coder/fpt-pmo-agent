"""CMD interface to local margin report snapshots, decisions and exports."""
import argparse
import sqlite3
from contextlib import closing

from . import reports
from .report_output import export
from .storage import ROOT, read_json


def show(report):
    f = report.facts
    print(f"Synthetic | {f.period} | {report.scope} v{report.version} | {report.status} | "
          f"{report.audience} | {f.resolved}/{f.required} resolved")
    if not report.current:
        print("HISTORICAL: superseded or evidence changed")
    if not report.editor_note or report.audience == "pmo":
        print("Deterministic commentary |", f.commentary)
    if report.editor_note:
        print("PMO commentary |", report.editor_note)
    for item in f.projects:
        print(item.name, "|", f.currency, item.figures.model_dump_json())
        for field, refs in item.candidates.items():
            print(" ", field, item.gaps.get(field, "used"), item.sources.get(field, []))
            if len(refs) > 1:
                print("  Competing records", refs)
        for event in item.decisions:
            print(" ", event.actor, event.utc, event.ref, event.reason)
        if report.audience == "pmo":
            print("  Owners", item.owners)
            print("  Checks", *item.checks, sep=" | ")
    print("Totals", f.totals.model_dump_json() if f.totals else "withheld")
    print(f.calculation, "| Illustrative only. Release is simulated.")


def main():
    parser = argparse.ArgumentParser(description="Offline margin reporting")
    parser.add_argument("action", choices=["draft", "show", "review", "edit", "reject", "approve",
                                           "release", "history", "export", "reassess"])
    parser.add_argument("scope", help="portfolio or one project ID")
    parser.add_argument("version", nargs="?", type=int)
    parser.add_argument("text", nargs="*")
    parser.add_argument("--audience", choices=["senior", "pmo"], default="pmo")
    args = parser.parse_args()
    if (args.version is None) != (args.action in ("draft", "history", "reassess")):
        parser.error("Supply a version except for draft, history and reassess")
    if args.text and args.action not in ("edit", "reject"):
        parser.error("Only edit and reject accept free text")
    runs = sorted((ROOT / "data" / "portfolio").glob("run-*.db"))
    if not runs:
        parser.error("Run python -m app.portfolio start first")
    path = runs[-1]
    actor = read_json("fixtures/portfolio.json")["viewer"]
    try:
        with closing(sqlite3.connect(path)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            reports.setup(db)
            if args.action == "history":
                for event in reports.history(db, actor, args.scope):
                    print(event.utc, "UTC", event.actor, f"v{event.version}", event.status, event.note)
                return
            if args.action == "reassess":
                print(reports.reassess(db, actor, args.scope))
                return
            version = args.version
            if args.action not in ("show", "export"):
                version = reports.change(db, actor, args.scope, args.action, version, " ".join(args.text)).version
            report = reports.get(db, actor, args.scope, version, args.audience)
            show(report)
            if args.action == "export":
                print(*export(report, ROOT / "data" / "exports" / path.stem), sep="\n")
    except (ValueError, PermissionError, sqlite3.IntegrityError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
