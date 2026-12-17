"""Local CMD interface. Uses a fixed synthetic viewer, never an HTTP server."""
import argparse
import json
from contextlib import closing

from .storage import ROOT, connect, read_json
from .workflow import clarify, history, run, start


def main():
    parser = argparse.ArgumentParser(description="Offline mock planner | synthetic data only")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--history", type=int)
    mode.add_argument("--resume", type=int)
    parser.add_argument("--clarify", nargs="+", help="Complete replacement instruction for --resume")
    parser.add_argument("--limit", type=int, default=15)
    parser.add_argument("instruction", nargs="*")
    args = parser.parse_args()
    if args.clarify and args.resume is None:
        parser.error("--clarify requires --resume")
    if not 1 <= args.limit <= 100:
        parser.error("Choose a limit from 1 to 100")
    fixture = read_json("fixtures/demo.json")
    viewer = fixture["viewer"]
    path = ROOT / "data" / "pmo.db"
    path.parent.mkdir(exist_ok=True)
    with closing(connect(path, fixture)) as db:
        workflow = args.history if args.history is not None else args.resume
        if workflow is None:
            text = " ".join(args.instruction) or input("PMO request: ")
            workflow = start(db, viewer, fixture["project"], text)
        try:
            if args.clarify:
                clarify(db, viewer, workflow, " ".join(args.clarify))
            if args.history is None:
                run(db, viewer, workflow, limit=args.limit)
            print(f"Workflow {workflow} | offline mock | synthetic data")
            for n, _, action, result, state in history(db, viewer, workflow):
                observation = json.loads(result)
                print(n, action, "->", observation["summary"], "|", state)
                for item in observation.get("evidence", []):
                    print("  ", item)
        except (PermissionError, ValueError) as error:
            parser.error(str(error))


if __name__ == "__main__":
    main()
