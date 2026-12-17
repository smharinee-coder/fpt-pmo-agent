"""Build synthetic report previews with scripted decisions in an isolated memory database."""
from contextlib import closing
from pathlib import Path

from app import collection, portfolio, reports
from app.report_output import export
from app.storage import read_json


def generate():
    fixture = read_json("fixtures/portfolio.json")
    actor = fixture["viewer"]
    folder = Path(__file__).parent / "reports"
    with closing(portfolio.seed(":memory:", fixture)) as db:
        reports.setup(db)
        ids = portfolio.begin(db, fixture, "Prepare the November 2026 portfolio margin report")

        def preview(scope, audience):
            version = reports.change(db, actor, scope, "draft").version
            view = reports.get(db, actor, scope, version, audience)
            print(*export(view, folder), sep="\n")

        preview("portfolio", "pmo")
        for key in ("beta", "gamma"):
            message = read_json("fixtures/replies.json")[key]
            wid = ids[message["project"]]
            req = collection.draft(db, actor, wid, message["field"], fixture["channels"])
            for decision in ("approve", "send"):
                collection.decide(db, actor, wid, req["version"], decision)
            collection.receive(db, actor, wid, message)
            if key == "gamma":
                collection.resolve(db, actor, wid, message["field"], message["ref"],
                                   "Synthetic Finance sign-off includes change order CO-17.")
            preview("portfolio", "senior")
        preview("P003", "pmo")


if __name__ == "__main__":
    generate()
