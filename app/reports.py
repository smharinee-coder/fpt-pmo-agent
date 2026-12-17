"""Versioned PMO reports. Callers supply a trusted local actor, never model input."""
from .periods import database_period, select, ReportingPeriod
import hashlib
import json
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, computed_field

from . import collection, evm, workflow
from .margin import Evidence, Period, calculate_margin
from .storage import read_json, require_access

Audience = Literal["pmo", "senior"]


class Figures(BaseModel):
    revenue: Decimal | None
    actual_cost: Decimal | None
    profit: Decimal | None
    margin_pct: Decimal | None


class Resolution(BaseModel):
    field: str
    actor: str
    utc: str
    ref: str
    amount: Decimal
    reason: str
    options: dict[str, list[str]]


class Project(BaseModel):
    project: str
    name: str
    figures: Figures
    gaps: dict[str, str]
    candidates: dict[str, dict[str, list[str]]]
    sources: dict[str, list[str]]
    evidence: list[Evidence]
    decisions: list[Resolution]
    state: str
    owners: dict[str, str]
    checks: list[str]
    evidence_digest: str


class Snapshot(BaseModel):
    period: Period
    currency: str
    calculation: str
    resolved: int
    required: int
    projects: list[Project]
    totals: Figures | None
    commentary: str
    synthetic: bool = True
    generation: Literal["deterministic"] = "deterministic"


    @computed_field
    @property
    def context(self) -> ReportingPeriod:
        return select(self.period)


class EvmProject(Project):
    figures: evm.Figures
    reported_status: evm.Status
    hidden_issue: bool


class EvmSnapshot(Snapshot):
    calculation: Literal["evm_v1"]
    projects: list[EvmProject]
    totals: evm.Figures | None
    cutoff: str
    hidden_issues: list[str]
    assumptions: str


class ManagementProject(BaseModel):
    project: str
    name: str
    sections: dict
    accepted: list[dict]
    outstanding: list[dict]
    recommendations: list[dict]
    coverage: dict[str, int]


class ManagementSnapshot(Snapshot):
    calculation: Literal["comprehensive_v1"]
    projects: list[ManagementProject]
    margin: Snapshot
    evm: EvmSnapshot
    template: dict
    limitations: list[str]
    totals: dict | None


class Event(BaseModel):
    version: int
    status: Literal["draft", "reviewed", "rejected", "approved", "released"]
    actor: str
    utc: str
    note: str
    digest: str


class Report(BaseModel):
    scope: str
    version: int
    facts: ManagementSnapshot | EvmSnapshot | Snapshot
    editor_note: str
    events: list[Event]
    current: bool
    audience: Audience = "pmo"
    release_mode: Literal["simulation"] = "simulation"

    @property
    def status(self):
        return self.events[-1].status


def setup(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS reports(
        scope TEXT, version INTEGER, author TEXT REFERENCES users, body TEXT NOT NULL,
        PRIMARY KEY(scope,version));
    CREATE TABLE IF NOT EXISTS report_events(
        id INTEGER PRIMARY KEY, scope TEXT, version INTEGER, actor TEXT REFERENCES users,
        created TEXT DEFAULT CURRENT_TIMESTAMP, status TEXT, note TEXT, digest TEXT,
        FOREIGN KEY(scope,version) REFERENCES reports(scope,version));
    """)


def projects(db, actor, scope):
    scope = scope.removeprefix("evm:").removeprefix("comprehensive:")
    ids = [p for p, in db.execute("SELECT id FROM projects ORDER BY id")]
    if scope != "portfolio":
        ids = [scope]
    for project in ids:
        require_access(db, actor, project)
    return ids


def figures(values):
    revenue, cost = values.get("revenue"), values.get("actual_cost")
    metrics = calculate_margin(revenue, cost) if None not in (revenue, cost) else {}
    return Figures(revenue=revenue, actual_cost=cost, profit=metrics.get("margin"),
                   margin_pct=metrics.get("percent"))


def snapshot(db, actor, scope, period=None):
    period = period or database_period(db)
    if period != database_period(db):
        raise ValueError("Incorrect report period")
    if scope.startswith("comprehensive:"):
        from .management import build
        projects(db, actor, scope)
        return build(db, actor, scope.removeprefix("comprehensive:"), period)
    is_evm = scope.startswith("evm:")
    report_type = "evm" if is_evm else "margin"
    if is_evm:
        fixture = read_json("fixtures/evm.json")
        # PM colours are held constant in the synthetic history.
        thresholds = evm.template()
    ids = projects(db, actor, scope)
    config = read_json(f"templates/{report_type}.json")
    items, currencies, periods = [], set(), set()
    for project in ids:
        row = workflow.latest(db, actor, project, report_type, period)
        if not row:
            raise ValueError("Start the portfolio assessment first")
        wid = row[0]
        _, name, currency, state, ctx, owners, values = collection.current(db, actor, wid)
        currencies.add(currency)
        periods.add(ctx["period"])
        refs = ctx["references"]
        sources = {field: next(keys for amount, keys in refs[field].items() if Decimal(amount) == value)
                   for field, value in values.items()}
        decisions = []
        for _, utc, action, raw, _ in workflow.history(db, actor, wid):
            if action == "resolve":
                event = json.loads(raw)
                field = next((f for f, options in refs.items()
                              if any(event["ref"] in group for group in options.values())), "historical")
                decisions.append(Resolution(field=field, utc=utc, **event))
        candidates = {ref for amounts in refs.values() for group in amounts.values() for ref in group}
        rows = db.execute("SELECT ref,payload FROM records WHERE project=? ORDER BY ref", (project,))
        evidence = [Evidence.model_validate_json(raw) for ref, raw in rows if ref in candidates]
        model = EvmProject if is_evm else Project
        result = evm.calculate(values, thresholds) if is_evm else figures(values)
        extra = {}
        if is_evm:
            reported = fixture["reported"].get(project, "Unknown")
            extra = dict(reported_status=reported, hidden_issue=evm.hidden_issue(reported, result.status))
        items.append(model(project=project, name=name, figures=result, evidence=evidence, **extra,
                             gaps=ctx["gaps"], candidates=refs, sources=sources, decisions=decisions,
                             state=state, owners=owners, checks=ctx["evidence"],
                             evidence_digest=ctx["snapshot"]))
    if len(periods) != 1 or len(currencies) != 1:
        raise ValueError("A report requires one period and one currency")
    currency = currencies.pop()
    resolved = sum(len(p.sources) for p in items)
    required = len(items) * len(config["fields"])
    totals = None
    if resolved == required and all(p.state == "metrics_ready" and not p.gaps for p in items):
        combined = {f: sum(getattr(p.figures, f) for p in items) for f in config["fields"]}
        totals = evm.calculate(combined, thresholds) if is_evm else figures(combined)
        if not is_evm and totals.margin_pct is None:
            totals = None
    if is_evm:
        cutoff = select(period).cutoff.isoformat()
        hidden = [p.project for p in items if p.hidden_issue]
        lines = [f"{p.name}: PM {p.reported_status}, EVM {p.figures.status}."
                 + (" Hidden issue for review." if p.hidden_issue else "")
                 + (" Unresolved: " + ", ".join(p.gaps) + "." if p.gaps else "")
                 for p in items]
        if totals:
            lines.append(f"{totals.status} overall. SPI {totals.spi}, CPI {totals.cpi}. "
                         f"EAC {currency} {totals.eac:,.2f} if current cost efficiency continues.")
        else:
            lines.append("Overall status Unknown. Totals withheld pending evidence or review.")
        return EvmSnapshot(period=period, cutoff=cutoff,
                           currency=currency, calculation=config["calculation"], projects=items,
                           resolved=resolved, required=required, totals=totals, hidden_issues=hidden,
                           assumptions=evm.assumptions(thresholds), commentary=" ".join(lines))
    label = "The portfolio" if scope == "portfolio" else items[0].name
    if totals:
        commentary = (f"{label} recorded {currency} {totals.revenue:,.2f} in revenue and "
                      f"{currency} {totals.actual_cost:,.2f} in actual costs. "
                      f"The resulting {'weighted ' if scope == 'portfolio' else ''}margin was "
                      f"{totals.margin_pct:.2f}%.")
        for p in items:
            if p.decisions:
                last = p.decisions[-1]
                if last.ref in p.sources.get(last.field, []):
                    commentary += f" {p.name} uses the {last.field.replace('_', ' ')} confirmed by {last.ref}."
    else:
        issues = [f"{p.name} has {'conflicting' if issue == 'conflict' else issue} {field.replace('_', ' ')}"
                  for p in items for field, issue in p.gaps.items()]
        commentary = ". ".join(issues)
        commentary = (commentary + ". " if commentary else "") + "Final figures are withheld pending review."
    return Snapshot(period=periods.pop(), currency=currency, calculation=config["calculation"],
                    projects=items, resolved=resolved, required=required, totals=totals, commentary=commentary)


def history(db, actor, scope):
    projects(db, actor, scope)
    rows = db.execute("SELECT e.version,e.status,e.actor,e.created,e.note,e.digest FROM report_events e "
                      "JOIN reports r USING(scope,version) WHERE scope=? AND r.author=? ORDER BY e.id",
                      (scope, actor))
    return [Event(version=v, status=s, actor=a, utc=t, note=n, digest=d) for v,s,a,t,n,d in rows]


def digest(body):
    return hashlib.sha256(body.encode()).hexdigest()


def log(db, actor, scope, version, status, note, fingerprint):
    db.execute("INSERT INTO report_events(scope,version,actor,status,note,digest) VALUES(?,?,?,?,?,?)",
               (scope, version, actor, status, note, fingerprint))


def get(db, actor, scope, version, audience: Audience = "pmo") -> Report:
    projects(db, actor, scope)
    row = db.execute("SELECT body FROM reports WHERE scope=? AND version=? AND author=?",
                     (scope, version, actor)).fetchone()
    if not row:
        raise PermissionError("Report unavailable for this actor or version")
    events = history(db, actor, scope)
    trail = [e for e in events if e.version == version]
    if not trail or any(e.digest != digest(row[0]) for e in trail):
        raise ValueError("Report integrity check failed")
    body = json.loads(row[0])
    model = EvmSnapshot if scope.startswith("evm:") else Snapshot
    if scope.startswith("comprehensive:"):
        model = ManagementSnapshot
    facts = model.model_validate(body["facts"])
    if facts.period != database_period(db) or body["facts"].get("context", facts.context.model_dump(mode="json")) != facts.context.model_dump(mode="json"):
        raise ValueError("Report context mismatch")
    # Keep historical versions readable even after evidence moves on.
    if set(projects(db, actor, scope)) != {p.project for p in facts.projects}:
        raise PermissionError("Report scope changed")
    try:
        current = events[-1].version == version and facts == snapshot(db, actor, scope)
    except ValueError:
        current = False
    return Report(scope=scope, version=version, facts=facts, editor_note=body["editor_note"],
                  events=trail, current=current, audience=audience)


def reassess(db, actor, project, report_type="margin", period=None):
    """Revalidate an updated project without carrying over an earlier conflict choice."""
    period = period or database_period(db)
    if period != database_period(db):
        raise ValueError("Incorrect report period")
    with db:
        db.execute("BEGIN IMMEDIATE")
        require_access(db, actor, project)
        row = workflow.latest(db, actor, project, report_type, period)
        if not row:
            raise ValueError("No workflow to reassess")
        wid = row[0]
        _, _, currency, _, state, ctx = workflow.load(db, actor, wid)
        if state in workflow.ACTIVE or state in {"draft", "approved", "awaiting_response"}:
            raise ValueError("Finish the pending collection step first")
        if "snapshot" not in ctx or workflow.evidence(db, project, currency, ctx)[0] == ctx["snapshot"]:
            raise ValueError("No changed evidence to reassess")
        ctx.pop("resolutions", None)
        collection.restart(db, actor, wid, ctx, "reassess", {"summary": "Recheck changed evidence"})
    return workflow.run(db, actor, wid)


def change(db, actor, scope, action, version=None, text="") -> Report:
    """Serialize decisions. Every modification creates an immutable new draft."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        projects(db, actor, scope)
        text = text.strip()
        if len(text) > 1200 or (text and not text.isprintable()):
            raise ValueError("Use one printable line up to 1200 characters")
        if action != "draft":
            if version is None:
                raise ValueError("Specify the version you reviewed")
            report = get(db, actor, scope, version)
            if not report.current:
                raise ValueError("Version or evidence changed. Reassess evidence and draft again.")
        if action in ("draft", "edit"):
            if action == "edit" and not text:
                raise ValueError("Supply the revised PMO commentary")
            facts = snapshot(db, actor, scope)
            body = json.dumps({"facts": facts.model_dump(mode="json"), "editor_note": text}, sort_keys=True)
            new = db.execute("SELECT COALESCE(MAX(version),0)+1 FROM reports WHERE scope=?", (scope,)).fetchone()[0]
            db.execute("INSERT INTO reports VALUES (?,?,?,?)", (scope, new, actor, body))
            note = f"Edited commentary from v{version}" if action == "edit" else "New evidence snapshot"
            log(db, actor, scope, new, "draft", note, digest(body))
            return get(db, actor, scope, new)

        transitions = {"review": (("draft",), "reviewed"), "reject": (("draft","reviewed"), "rejected"),
                       "approve": (("reviewed",), "approved"), "release": (("approved",), "released")}
        if action not in transitions or report.status not in transitions[action][0]:
            raise ValueError("Invalid report transition. Review the latest draft before approval.")
        if action in ("approve", "release") and report.facts.totals is None:
            raise ValueError("Incomplete or unresolved reports cannot be approved or released")
        if action == "reject" and not text:
            raise ValueError("Provide a rejection reason")
        if action == "release":
            text = "Simulated local release only. Nothing sent."
        log(db, actor, scope, version, transitions[action][1], text, report.events[-1].digest)
        return get(db, actor, scope, version)
