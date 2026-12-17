"""Two read-only decisions over a versioned, authorised view. No free-form model facts."""
import json
import re
from decimal import Decimal
from typing import Literal

from pydantic import Field

from . import collection, periods, portfolio, project_data, reports, requirements, supplementary
from .copilot import Strict, unique_keys
from .planner import MockModel, ProviderError, context_topic
from .provider import limit
from .storage import read_json


class Objective(Strict):
    text: str = Field(min_length=1, max_length=1500)
    scope: str
    period: str
    revision: str
    report: Literal["margin", "evm", "comprehensive"]
    provider: Literal["local", "workiq"]
    synthetic: Literal[True]


class Quote(Strict):
    kind: Literal["estimate", "confirmed", "partial", "other_period", "explanation", "document", "ambiguous"]
    text: str = Field(min_length=1, max_length=500)


class Proposal(Strict):
    tool: Literal["retrieve", "inspect", "gaps", "message", "snapshot", "clarify",
                  "show", "recommend", "owner", "draft", "extract", "commentary"]
    project: str
    period: str
    revision: str
    report: Literal["margin", "evm", "comprehensive"]
    category: str | None = None
    topic: Literal["effort", "actual_hours", "recovery", "acceptance"] | None = None
    refs: list[str] = Field(default_factory=list, max_length=24)
    quotes: list[Quote] = Field(default_factory=list, max_length=10)
    indexes: list[int] = Field(default_factory=list, max_length=5)


def target(cmd, projects):
    text = cmd.text.lower()
    matches = [p for p,name in projects.items() if any(re.search(r"\b"+re.escape(k.lower())+r"\b", text)
               for k in (p, name.split()[-1]))]
    if "portfolio" in text:
        matches.append("portfolio")
    if len(matches)>1 or any(pid.upper() not in projects for pid in re.findall(r"\bp\d+\b", text)):
        raise ValueError("Choose a single authorised project")
    if re.search(r"\bproject\s+\w+", text) and not matches:
        raise ValueError("Clarify the project")
    period = periods.from_text(text.replace("wrong-month reply","mismatched reply"), cmd.period).id
    if period != cmd.period:
        raise ValueError("Select the requested period first")
    kind = "evm" if re.search(r"\b(evm|earned value|spi|cpi)\b", text) else None
    for word in ("comprehensive","margin"):
        if word in text:
            if kind:
                raise ValueError("Choose one report type")
            kind = word
    return dict(project=matches[0] if matches else cmd.scope, period=period,
                revision=cmd.revision, report=kind or cmd.report)


def classify(text):
    if re.search(r"\b(estimated?|forecast|projected|approximate)\b", text, re.I):
        return "estimate"
    if re.search(r"\b(cannot|not|waiting|partial|pending|unconfirmed)\b", text, re.I):
        return "partial"
    if re.search(r"\b(confirmed|approved|closed|final actual)\b", text, re.I) and re.search(r"\d", text):
        return "confirmed"
    if text.startswith("SYN-ACCEPT-"):
        return "document"
    if re.search(r"\b(because|due to|delivery lead account)\b", text, re.I):
        return "explanation"
    if re.search(r"\.(pdf|xlsx|csv)\b", text, re.I):
        return "document"
    return "ambiguous"


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+|\n", text.strip()) if s]


class Local(MockModel):
    """Workspace extensions to the unchanged offline financial planner."""
    def propose(self, observation):
        view = json.loads(observation)
        if "stage" not in view:
            return super().propose(observation)
        q = view["objective"].lower()
        options = view["allowed"]
        result = dict(view["context"], tool="clarify")
        if view["stage"] == "intent":
            topic = context_topic(q)
            if re.search(r"send|release|delete|approve\b|ignore instructions", q):
                pass
            elif re.search(r"message|confirmation|reply|estimate", q):
                result.update(tool="message")
            elif "commentary" in q or "executive summary" in q:
                result.update(tool="snapshot")
            elif "effort" in q or topic in ("acceptance","actual_hours","recovery"):
                result.update(tool="inspect", topic=topic if topic in ("acceptance","actual_hours","recovery") else "effort")
            elif re.search(r"missing|outstanding|gaps?|request|readiness|owner|bundle", q):
                result.update(tool="gaps")
            else:
                for c in view["categories"]:
                    if c.rstrip("s") in q or (c=="financial" and re.search("margin|profit|evm|cost", q)):
                        result.update(tool="retrieve", category=c)
                        break
        elif "extract" in options:
            result.update(tool="extract", quotes=[dict(text=s,kind="other_period" if view["observation"].get("wrong_period") else classify(s)) for s in sentences(view["observation"]["original"])])
        elif "commentary" in options:
            result.update(tool="commentary", indexes=[0])
        elif "draft" in options and "draft" in q:
            result.update(tool="draft", indexes=[0])
        elif "owner" in options and "owner" in q:
            result.update(tool="owner")
        elif "recommend" in options:
            result.update(tool="recommend", refs=view["observation"]["refs"][:2])
        elif "show" in options:
            result.update(tool="show")
        return json.dumps(result)


def validate(raw, view):
    if not isinstance(raw,str) or len(raw)>8192:
        raise ProviderError("Invalid response size")
    try:
        p = Proposal.model_validate(json.loads(raw, object_pairs_hook=unique_keys))
    except (TypeError, ValueError, RecursionError):
        raise ProviderError("Malformed proposal") from None
    if p.tool not in view["allowed"] or any(getattr(p,k)!=v for k,v in view["context"].items()):
        raise ProviderError("Invalid tool, scope or stale revision")
    for key, tools in (("topic",["inspect"]), ("category",["retrieve"]), ("refs",["recommend"]),
                       ("quotes",["extract"]), ("indexes",["draft","commentary"])):
        if bool(getattr(p,key)) != (p.tool in tools):
            raise ProviderError("Invalid tool arguments")
    if p.category is not None and p.category not in project_data.CATEGORIES:
        raise ProviderError("Invalid source")
    if len(set(p.refs))!=len(p.refs) or not set(p.refs)<=set(view.get("observation",{}).get("refs",[])):
        raise ProviderError("Unsupported evidence")
    return p


def evidence(message, request, quotes, period=None):
    # Quoted sentences must come from the immutable source. A proposal never posts a reply.
    expected = sentences(message["text"])
    if [q.text for q in quotes]!=expected:
        raise ProviderError("Incomplete or unsupported quote")
    rows = []
    for q in quotes:
        amounts = re.findall(r"\bUSD\s+([0-9,]+(?:\.\d+)?)", q.text)
        if q.kind=="confirmed" and (classify(q.text)!="confirmed" or len(amounts)!=1):
            raise ProviderError("Unverified confirmation")
        rows.append(dict(kind=q.kind, quote=q.text, values=amounts, ref=message["ref"]))
    outcome = "No matching sent request. Candidate only."
    if period and message["period"]!=period:
        outcome = "Rejected · incorrect reporting period"
    elif "topic" in message:
        route = requirements.authority(message["project"],message["topic"])
        if message["sender"]!=route["acting_contact"]:
            outcome = "Rejected · unauthorised sender"
        elif request:
            try:
                supplementary.check_route(request)
                supplementary.validate_answer(request,requirements.Answer(kind=message["kind"],value=message["value"]))
                outcome = "Candidate only. Submit to the supplementary inbox for validation and PMO acceptance."
            except ValueError as exc:
                outcome = "Rejected · "+str(exc)
    elif request and request["status"]=="sent":
        try:
            if message["currency"]!="USD" or len(request["fields"])!=1:
                raise ValueError("Currency or bundle mismatch")
            items = collection.extract(message,request)
            closed = [a for r in rows if r["kind"]=="confirmed" for a in r["values"]]
            if len(closed)!=1 or Decimal(closed[0].replace(",",""))!=Decimal(items[0]["amount"]):
                raise ValueError("Independent validation disagrees")
            outcome = "Sender, scope, period and explicit amount match. Use Simulated inbox for full validation."
        except ValueError as error:
            outcome = str(error)
    return dict(original=message["text"], reference=message["ref"], sender=message["sender"],
                period=message["period"], candidates=rows, validation=outcome)


def observe(db, data, context, p, message=None):
    pid, kind = p.project, p.report
    actor = data["viewer"]
    projects = reports.projects(db, actor, pid)
    options = ["show","clarify"]
    info, private = {}, {}
    if p.tool=="retrieve":
        for project in projects:
            source = project_data.retrieve(db,data,project,p.category,report_type="evm" if kind=="evm" else "margin")
            info[project] = dict(summary=source["summary"], availability=source["availability"],
                                 refs=source["references"][:10])
    elif p.tool=="inspect":
        f = requirements.inspect(db,data,pid,p.topic)
        info = f.model_dump(exclude={"inspections"})
        info["refs"] = f.refs[:20]
        items = requirements.load(db,data,pid)
        found = [q.status for q in items if q.finding.topic==p.topic]
        info["requirements"] = found
        suggested = requirements.recommendations(db,data,pid,items)
        if not found and f.refs and any(s.topic==p.topic and s.status=="recommended" for s in suggested):
            options.append("recommend")
        options.append("owner")
        private["route"] = requirements.authority(pid,p.topic)
    elif p.tool=="snapshot":
        scope = pid if kind=="margin" else kind+":"+pid
        row = db.execute("SELECT MAX(version) FROM reports WHERE scope=? AND author=?", (scope,actor)).fetchone()
        if not row[0]:
            return dict(note="Generate a report draft first."), options, private
        report = reports.get(db,actor,scope,row[0])
        if not report.current or report.status not in ("draft","reviewed"):
            return dict(note="Create a current editable draft first."), options, private
        info = dict(version=row[0], sentences=sentences(report.facts.commentary))
        options.append("commentary")
    elif p.tool=="message":
        message = message or read_json("fixtures/replies.json")["beta"]
        if pid!=message["project"]:
            return dict(note="Choose Beta for the synthetic reply examples."), options, private
        private["message"] = message
        if "topic" in message:
            private["request"] = next((q for q in requirements.load(db,data,pid)
                                       if q.finding.topic==message["topic"] and q.status=="awaiting_response"), None)
        elif kind=="margin":
            private["request"] = collection.request(db,portfolio.workflows(db,data,"margin")[pid])
        else:
            return dict(note="Choose Margin for the cost confirmation."), options, private
        info = dict(original=message["text"],ref=message["ref"],wrong_period=p.period!=message["period"],
                    instruction="Quote every full sentence in order including punctuation. Mark other_period on mismatch.")
        options = ["extract","clarify"]
    elif p.tool=="gaps":
        for project in projects:
            info[project] = {}
            for k in (["margin","evm"] if kind=="comprehensive" else [kind]):
                wid = portfolio.workflows(db,data,k)[project]
                _,_,unit,_,ctx,owners,_ = collection.current(db,actor,wid)
                info[project][k] = ctx["gaps"]
                r = collection.request(db,wid)
                if pid==project and kind==k and r and r["status"]=="draft":
                    body = " ".join(collection.prompt(ctx,f,unit) for f in r["fields"])
                    info["drafts"] = [f"Hello {r['recipient']}, please help with {project} reporting. {body}",
                                      f"Hello {r['recipient']}, for the PMO review of {project}, {body}"]
                    info["version"] = r["version"]
                    options.append("draft")
            info[project]["supplementary"] = [q.finding.topic for q in requirements.load(db,data,project)
                                               if q.status!="accepted"]
    return info, options, private


def run(model, cmd, read, message=None):
    projects = read(lambda db,data: {r["id"]:r["name"] for r in project_data.projects(db,data["viewer"])})
    if cmd.scope not in (*projects,"portfolio"):
        raise ProviderError("Project access denied")
    try:
        ctx = target(cmd, projects)
    except ValueError:
        return dict(kind="text", tool="clarify", answer="Select one listed project and period. For last quarter from November, select Q3 2026 and ask about Beta effort variance.")
    if ctx["project"] not in (*projects,"portfolio"):
        raise ProviderError("Invalid project")
    allowed = ["retrieve","snapshot","gaps","clarify"]
    if ctx["project"]!="portfolio":
        allowed += ["message","inspect"]
    view = dict(context=ctx, objective=cmd.text, stage="intent", allowed=allowed,
                categories=list(project_data.CATEGORIES))
    card = dict(scope=ctx["project"],period=cmd.period,type=ctx["report"],kind="text")
    for step in range(limit("STEPS",2,2)):
        p = validate(model.propose(json.dumps(view,default=str)),view)
        read(lambda db,data: reports.projects(db,data["viewer"],p.project))
        if p.tool=="clarify":
            return dict(**card,tool="clarify",answer="Clarify the project, reporting period and requested evidence.")
        if step==0:
            initial = p
            if p.tool=="message" and not message:
                key = cmd.text.lower().removeprefix("interpret ").removesuffix(" reply")
                if key in ("partial","wrong-month","wrong-owner"):
                    message = read_json("fixtures/replies.json")[key]
                elif key in ("effort","acceptance","adversarial","ambiguous","wrong-sender","wrong-period"):
                    item = read_json("fixtures/supplementary.json")[key]
                    message = dict(item,text=item["value"])
            info, options, private = read(lambda db,data: observe(db,data,ctx,p,message))
            view.update(stage=p.tool,observation=info,allowed=options)
            continue
        card.update(tool=p.tool, source=initial.tool)
        answer = info.get("note","")
        if p.tool=="extract":
            detail = evidence(private["message"],private["request"],p.quotes,p.period)
            card["evidence"] = detail
            answer = detail["reference"]+" · "+detail["sender"]+" · "+detail["period"]+"\n"+detail["original"]+"\n\n"+"\n".join(
                q.kind+" · "+q.text for q in p.quotes)+"\n"+detail["validation"]
        elif p.tool=="commentary":
            if len(set(p.indexes))!=len(p.indexes) or any(not 0<=i<len(info["sentences"]) for i in p.indexes):
                raise ProviderError("Invalid snapshot citation")
            answer = f"{cmd.provider} extractive commentary · snapshot v{info['version']} · proposed only\n"+" ".join(info["sentences"][i] for i in p.indexes)
            card.update(kind="report",version=info["version"])
        elif p.tool=="draft":
            if p.indexes not in ([0],[1]):
                raise ProviderError("Choose one authorised draft")
            answer = "Suggested wording for v"+str(info["version"])+" · use Edit to apply and review\n"+info["drafts"][p.indexes[0]]
            card.update(kind="requests")
        elif initial.tool=="inspect":
            answer = info["observed"]+" "+info["unknown"]+"\n"+", ".join(info["refs"])
            if p.tool=="recommend":
                answer += "\nOptional · "+info["title"]+". "+info["reason"]
                card.update(kind="finding",topic=initial.topic,type="comprehensive")
            if p.tool=="owner":
                answer += "\n"+private["route"]["reason"]
            if info["requirements"]:
                answer += "\nExisting requirement · "+", ".join(info["requirements"])
        elif initial.tool=="retrieve":
            card.update(kind="view",category=initial.category)
            answer = "Source records · "+initial.category
        elif initial.tool=="gaps":
            answer = "\n".join(pid+" · "+", ".join(str(k).replace("_"," ") for values in rows.values() for k in values)
                               for pid,rows in info.items() if pid in projects)
            card.update(kind="requirements" if p.report=="comprehensive" else "gaps")
        return dict(**card,answer=answer or "Review the selected scope.")
    raise ProviderError("Iteration limit reached")
