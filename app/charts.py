"""Allowlisted display plans. Values are bound to authorised workspace views in charts.js."""
from typing import Literal
import json
from pydantic import BaseModel, ConfigDict, Field
from . import periods, planner, evm

# Category, title, unit, series labels, interpretation
METRICS = {
    "percent": ("Margin", "Margin", "%", ["Margin"], "Profit ÷ revenue × 100. Portfolio margin uses total profit and revenue."),
    "revenue": ("Margin", "Revenue", "USD", ["Revenue"], "Validated revenue for the period."),
    "actual_cost": ("Margin", "Actual cost", "USD", ["Actual cost"], "Confirmed period cost. Estimates are excluded."),
    "profit": ("Margin", "Profit", "USD", ["Profit"], "Validated revenue minus actual cost."),
    "indices": ("EVM", "Schedule and cost efficiency", "ratio", ["SPI","CPI"], "SPI = EV ÷ PV. CPI = EV ÷ actual cost to date. Below 1 indicates a shortfall. Portfolio indices use aggregate inputs."),
    "spi": ("EVM", "Schedule performance", "ratio", ["SPI"], "Earned value ÷ planned value. Below 1 is behind schedule."),
    "cpi": ("EVM", "Cost performance", "ratio", ["CPI"], "Earned value ÷ actual cost to date. Below 1 indicates cost overrun."),
    "inputs": ("EVM", "Cumulative inputs", "USD", ["Budget at completion","Planned value","Earned value","Actual cost to date"], "BAC is the total budget. PV, EV and AC are cumulative at cutoff."),
    "hours": ("Worklogs", "Planned and actual hours", "hours", ["Planned","Actual"], "Recorded hours compared with plan. Cause and cost are unconfirmed."),
    "variance": ("Worklogs", "Effort variance", "hours", ["Variance"], "Actual minus planned hours. Positive means excess effort."),
    "tickets": ("Tickets", "Task completion", "tickets", ["Completed","Open"], "Open includes unfinished, blocked and overdue tasks."),
    "milestones": ("Delivery", "Milestone status and delay", "days", ["Status","Delay days"], "Reported milestone status and delay by record."),
    "quality": ("Quality", "Quality checks", "checks", ["Passed","Failed"], "Recorded test results. Missing results are withheld."),
    "defects": ("Quality", "Open defects", "defects", ["Open defects"], "Count of recorded open defects."),
    "health": ("Review", "Project health", "status", ["Reported health","Calculated health"], "Reported status and calculated EVM health are separate judgements."),
    "gaps": ("Review", "Information gaps", "status", ["Outstanding information","PMO Review Status"], "Open financial fields and PMO review actions, including supplementary requirements."),
    "requests": ("Review", "Outstanding requests", "status", ["Recipient","Request"], "Draft, approved and sent requests awaiting completion."),
    "conflicts": ("Review", "Competing evidence", "USD", ["Field","Candidate","Source"], "Unresolved alternatives only. A PMO decision is required before use.")
}


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    metric: str
    projects: list[str] = Field(min_length=1, max_length=50)
    period: str
    comparison: Literal["projects", "portfolio", "months", "quarters"]
    style: Literal["auto","bar","line","scatter","table","card"] = "auto"


class Spec(Selection):
    title: str
    category: str
    cutoff: str
    series: list[str]
    units: str
    definition: str
    axes: list[str]
    allowed: list[str]
    thresholds: dict[str,str]
    limitation: str = ""


def catalogue():
    bands = evm.template()
    return dict(metrics=METRICS, thresholds=dict(green=str(bands.green), amber=str(bands.amber)))


def plan(q, permitted, model=None):
    p = periods.select(q.period)
    if q.metric not in METRICS or len(set(q.projects)) != len(q.projects) or not set(q.projects) <= set(permitted):
        raise ValueError("Choose an available metric and authorised projects")
    category, title, units, series, definition = METRICS[q.metric]
    history = q.comparison in ("months","quarters")
    if q.comparison == "portfolio" and (category not in ("Margin","EVM") or set(q.projects)!=set(permitted)):
        raise ValueError("Portfolio totals require all projects and a financial metric")
    if category in ("Review","Delivery") and q.comparison!="projects":
        raise ValueError("Use a project table for status records")
    single = not history and (len(q.projects)==1 or q.comparison=="portfolio") and len(series)==1
    allowed = ["table"]
    if category not in ("Review","Delivery"):
        allowed.insert(0,"bar")
        if history:
            allowed.insert(0,"line")
        elif q.metric=="indices":
            allowed.insert(0,"scatter")
        elif single:
            allowed.insert(0,"card")
    view = dict(task="chart", metric=q.metric, comparison=q.comparison, allowed=allowed)
    proposal = planner.ChartProposal.model_validate_json((model or planner.MockModel()).propose(json.dumps(view)))
    if proposal.style not in allowed:
        raise ValueError("Unsupported chart proposal")
    style = q.style if q.style in allowed else proposal.style
    warning = "" if q.style in ("auto", *allowed) else f"Use {style} for this comparison. {q.style} is unsuitable."
    return Spec(**{**q.model_dump(),"style":style}, title=title, category=category, cutoff=p.cutoff.isoformat(),
                series=series, units=units, definition=definition, allowed=allowed, limitation=warning,
                axes=["SPI","CPI"] if style=="scatter" else [q.comparison,units],
                thresholds=catalogue()["thresholds"] if category in ("EVM","Review") else {})
