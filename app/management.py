"""Management sections assembled from existing authorised views and financial snapshots."""
from html import escape

from . import project_data, reports, requirements
from .storage import read_json


def build(db, actor, scope, period):
    data = dict(viewer=actor, period=period)
    template = read_json("templates/comprehensive.json")
    margin = reports.snapshot(db, actor, scope, period)
    evm = reports.snapshot(db, actor, "evm:" + scope, period)
    projects = []
    required = resolved = 0
    limitations = template["limitations"].copy()
    for financial, performance in zip(margin.projects, evm.projects, strict=True):
        pid = financial.project
        if performance.project != pid:
            raise ValueError("Project scope mismatch")
        items = requirements.load(db, data, pid)
        suggestions = requirements.recommendations(db, data, pid, items)
        coverage = requirements.counts(items, suggestions)
        required += coverage["required"]
        resolved += coverage["accepted"]
        accepted, outstanding = [], []
        for item in items:
            entry = dict(id=item.id, title=item.title, classification=item.classification,
                         revision=item.revision, status=item.status)
            if item.status == "accepted":
                accepted.append(dict(entry, evidence=item.evidence.model_dump(), source=item.source,
                                     sender=item.sender, decision=item.decision))
            else:
                outstanding.append(entry)
                if item.classification == "required":
                    limitations.append(f"{financial.name} · PMO acceptance outstanding for {item.title}.")
        sections = {}
        for section in template["mandatory"] + template["optional"]:
            if section not in project_data.CATEGORIES:
                continue
            view = project_data.retrieve(db, data, pid, section)
            sections[section] = dict(records=view["records"], summary=view["summary"],
                                     references=view["references"], availability=view["availability"])
            if view["availability"] != "available":
                limitations.append(f"{financial.name} · {section} coverage is {view['availability']}.")
            if section in template["mandatory"]:
                required += 1
                resolved += int(view["availability"] == "available")
        for label, snap, item in (("margin", margin, financial), ("EVM", evm, performance)):
            if label.lower() in template["mandatory"]:
                required += 1
                resolved += int(not item.gaps and item.state == "metrics_ready")
            for field, reason in item.gaps.items():
                limitations.append(f"{financial.name} · {label} · {field} {reason}.")
        projects.append(reports.ManagementProject(
            project=pid, name=financial.name, sections=sections, accepted=accepted, outstanding=outstanding,
            recommendations=[r.model_dump() for r in suggestions if r.status in
                             ("recommended", "clarification_requested")], coverage=coverage))
    totals = None
    if resolved == required and margin.totals and evm.totals:
        totals = dict(margin=margin.totals.model_dump(mode="json"), evm=evm.totals.model_dump(mode="json"))
    commentary = (f"{len(projects)} project(s). {resolved}/{required} mandatory checks satisfied. "
                  f"{margin.commentary} {evm.commentary}")
    return reports.ManagementSnapshot(period=period, calculation=template["version"], template=template,
        projects=projects, currency=margin.currency, margin=margin, evm=evm, limitations=limitations,
        totals=totals, resolved=resolved, required=required, commentary=commentary)


def html(report, style):
    """Escape all source, response and editorial text before including it."""
    facts = report.facts
    parts = [f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Management report</title>'
             f'<style>{style}</style><main><h1>Comprehensive management report</h1>']

    def line(value, tag="p"):
        parts.append(f"<{tag}>{escape(str(value))}</{tag}>")

    line(f"Synthetic · {report.scope} · {facts.context.label} · cutoff {facts.context.cutoff} · "
         f"v{report.version} · {report.status} · {report.audience}")
    if not report.current:
        line("Historical snapshot. Fresh review required.", "aside")
    if not facts.totals:
        line("Incomplete. Approval and release blocked.", "aside")
    line(facts.commentary, "aside")
    if report.editor_note:
        line("PMO commentary · " + report.editor_note)
    for kind in ("mandatory", "optional"):
        line(kind.title() + " · " + ", ".join(facts.template[kind]))
    for name, snapshot in (("Margin", facts.margin), ("EVM", facts.evm)):
        line(f"{name} · {snapshot.resolved}/{snapshot.required} fields", "h2")
        if snapshot.totals:
            line(" · ".join(f"{k} {v}" for k,v in snapshot.totals.model_dump().items()))
        else:
            line("Totals withheld pending evidence or review.")
    for p, margin, evm in zip(facts.projects, facts.margin.projects, facts.evm.projects, strict=True):
        line(p.name, "h2")
        overview = p.sections["overview"]["records"]
        if overview:
            line(f"Reported {evm.reported_status} · progress {overview[0]['progress_pct']}% · "
                 f"calculated EVM {evm.figures.status}")
        for label, item in (("Margin", margin), ("EVM", evm)):
            line(label + " · " + " · ".join(f"{k} {v if v is not None else 'withheld'}"
                                           for k,v in item.figures.model_dump().items()))
            for field, groups in item.candidates.items():
                line(field + " · " + (" / ".join(f"{amount} [{', '.join(refs)}]" for amount, refs in groups.items())
                                      or item.gaps.get(field, "unavailable")), "small")
                parts.append("<br>")
        for key, section in p.sections.items():
            line(key.title(), "h3")
            if section["summary"]:
                line(" · ".join(f"{k} {v if v is not None else 'unavailable'}"
                                for k,v in section["summary"].items()))
            if key in ("milestones", "risks"):
                for r in section["records"]:
                    detail = (f"{r['reported_severity']} · {r['owner']} · {r['mitigation']}"
                              if key == "risks" else f"{r['delay_days']} days delay")
                    line(f"{r['description']} · {r['status']} · {detail}")
            line(", ".join(section["references"]), "small")
        line("Supplementary context", "h3")
        line(f"{p.coverage['accepted']}/{p.coverage['required']} required items accepted.")
        for entry in p.accepted:
            evidence, decision = entry["evidence"], entry["decision"]
            line(f"{entry['title']} · {evidence['value']} {evidence['unit']} · reported by {entry['sender']} "
                 f"[{entry['source']}] · accepted by {decision['actor']} at {decision['time']}")
        for entry in p.outstanding:
            line(f"{entry['classification']} · {entry['title']} · {entry['status']}")
        for finding in p.recommendations:
            line(f"Optional · {finding['title']} · {finding['observed']} {finding['unknown']}")
    line("Limitations", "h2")
    for limitation in facts.limitations:
        line(limitation)
    line("Version history", "h2")
    for event in report.events:
        line(f"{event.utc} UTC · {event.actor} · {event.status} · {event.note}")
    return "\n".join(parts + ["</main></html>"])
