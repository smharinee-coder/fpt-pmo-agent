"""Self-contained report exports. No scripts, network resources or mail delivery."""
import json
from html import escape

from .reports import Report


def contract(report: Report):
    """Dashboard payload. Audience changes presentation only."""
    data = report.model_dump(mode="json")
    data["status"] = report.status
    data["complete"] = report.facts.totals is not None
    data["period_closed"] = report.facts.context.closed
    data["period_label"] = report.facts.context.label
    data["commentary"] = report.editor_note or report.facts.commentary
    data["commentary_origin"] = "PMO edit" if report.editor_note else "deterministic"
    if report.audience == "senior":
        facts = data["facts"]
        snapshots = [facts["margin"], facts["evm"]] if "template" in facts else [facts]
        for snapshot in snapshots:
            for project in snapshot["projects"]:
                for key in ("owners", "checks", "state", "evidence_digest", "evidence"):
                    project.pop(key)
    return data


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#edf2f5;color:#193449;font:15px/1.5 'Segoe UI',sans-serif}
main{margin:30px auto;padding:36px;max-width:1040px;background:white;border-top:6px solid #08796e}
header,section,footer{margin-bottom:24px}small,footer{color:#4e6574;font-size:13px}
h1,h2,h3,p{margin:0 0 10px}h1{font-size:32px;line-height:1.2}h2{font-size:19px}h3{font-size:16px}
b,a{color:#066a63}aside{background:#eef7f5;padding:18px;margin:16px 0;border-left:4px solid #08796e}
.warn{color:#804300;background:#fff4df;border-color:#bd6a00}table{width:100%;border-collapse:collapse}
th,td{text-align:right;padding:11px 7px;border-bottom:1px solid #d5e0e5;font-variant-numeric:tabular-nums}
th:first-child,td:first-child{text-align:left}th{background:#193449;color:white}
tfoot{font-weight:bold;background:#edf7f5}article{padding:14px 0;border-top:1px solid #cfdce3}
article,aside,tr{break-inside:avoid}p,small{overflow-wrap:anywhere}.scroll{overflow:auto}
@media(max-width:680px){main{margin:0;padding:16px}h1{font-size:24px}}
@media print{body{background:white;font-size:10pt}main{margin:0;padding:10px}th{color:#193449;background:#eee}
.scroll{overflow:visible}a{text-decoration:none}h2,h3{break-after:avoid}}
"""


def row(title, figures, gaps):
    cells = []
    for key in ("revenue", "actual_cost", "profit", "margin_pct"):
        value = getattr(figures, key) if figures else None
        label = gaps.get(key, "withheld").title() if value is None else f"{value:,.2f}" + ("%" if key == "margin_pct" else "")
        cells.append(f"<td>{escape(label)}</td>")
    return f"<tr><td>{title}</td>{''.join(cells)}</tr>"


def evm_table(facts):
    parts = [f"<h2>Reporting cutoff {escape(facts.cutoff)}</h2>"]
    for project in facts.projects:
        flag = " · Hidden issue for review" if project.hidden_issue else ""
        parts.append(f"<p>{escape(project.name)} · PM {project.reported_status} · "
                     f"EVM {project.figures.status}{flag}</p>")
    columns = [("BAC PV EV AC", ("budget_at_completion", "planned_value", "earned_value", "actual_cost_to_date")),
               ("SPI CPI SV CV EAC VAC", ("spi", "cpi", "sv", "cv", "eac", "vac"))]
    rows = [(p.name, p.figures) for p in facts.projects]
    if facts.totals and len(rows) > 1:
        rows.append(("Portfolio · " + facts.totals.status, facts.totals))
    for labels, fields in columns:
        parts.append('<section class="scroll"><table><tr><th>Project</th>')
        parts.extend(f"<th>{label}</th>" for label in labels.split())
        parts.append("</tr>")
        for name, figures in rows:
            parts.append(f"<tr><td>{escape(name)}</td>")
            for field in fields:
                value = getattr(figures, field)
                parts.append(f"<td>{value:,}</td>" if value is not None else "<td>—</td>")
            parts.append("</tr>")
        parts.append("</table></section>")
    parts.append("<h2>Sources and decisions</h2>")
    return parts


def html(report: Report):
    if report.facts.calculation == "comprehensive_v1":
        from .management import html as management_html
        return management_html(report, STYLE)
    facts = report.facts
    pmo = report.audience == "pmo"
    is_evm = facts.calculation == "evm_v1"
    kind = "EVM" if is_evm else "margin"
    title = "Portfolio" if report.scope in ("portfolio", "evm:portfolio") else facts.projects[0].name
    audience = "PMO review" if pmo else "Senior management"
    status = "Released (simulation)" if report.status == "released" else report.status.title()
    parts = [f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} {kind} | {escape(facts.context.label)} | v{report.version}</title><style>{STYLE}</style>
<main><header><small>SYNTHETIC DATA &nbsp; / &nbsp; {audience} &nbsp; / &nbsp; {escape(facts.context.label)} · cutoff {facts.context.cutoff}</small>
<h1>{escape(title)} {kind} report</h1>
<b>Version {report.version} &nbsp; / &nbsp; {status}</b> &nbsp; &middot; &nbsp;
{facts.resolved}/{facts.required} fields resolved &nbsp; &middot; &nbsp; {escape(facts.currency)}</header>"""]
    if not report.current:
        parts.append('<aside class="warn">Historical snapshot. Superseded or evidence changed.</aside>')
    if not facts.totals:
        parts.append('<aside class="warn">Incomplete. Final calculations and release withheld.</aside>')
    origin = "PMO-edited commentary" if report.editor_note else "Deterministic commentary"
    parts.append(f"<aside><small>{origin}</small><p>{escape(report.editor_note or facts.commentary)}</p></aside>")
    if pmo and report.editor_note:
        parts.append(f"<section><small>Original deterministic commentary</small><p>{escape(facts.commentary)}</p></section>")
    if is_evm:
        parts.extend(evm_table(facts))
    else:
        parts.append("""<section class="scroll"><table><thead><tr><th>Project</th><th>Revenue</th>
    <th>Actual cost</th><th>Profit</th><th>Margin</th></tr></thead><tbody>""")
        for i, project in enumerate(facts.projects):
            parts.append(row(f'<a href="#p{i}">{escape(project.name)}</a>', project.figures, project.gaps))
        parts.append("</tbody>")
        if report.scope == "portfolio":
            parts.append("<tfoot>" + row("Portfolio", facts.totals, {}) + "</tfoot>")
        parts.append("</table></section><h2>Sources and decisions</h2>")
    for i, project in enumerate(facts.projects):
        parts.append(f'<article id="p{i}"><h3>{escape(project.name)}</h3>')
        for field, candidates in project.candidates.items():
            selected = project.sources.get(field, [])
            lines = []
            for amount, refs in candidates.items():
                marker = "used" if refs == selected else "alternative"
                lines.append(f"{escape(amount)} [{escape(', '.join(refs))}] ({marker})")
            gap = project.gaps.get(field)
            if gap:
                lines.insert(0, f"<strong>{escape(gap.title())}</strong>")
            if pmo:
                lines.append("Owner " + escape(project.owners.get(field, "unassigned")))
            parts.append(f"<p>{escape(field.replace('_',' ').title())} &middot; {' / '.join(lines)}</p>")
        for decision in project.decisions:
            parts.append(f"<p>Resolution &middot; {escape(decision.actor)} selected "
                         f"{escape(decision.ref)} ({decision.amount:,.2f}) on {escape(decision.utc)} UTC. "
                         f"{escape(decision.reason)}</p>")
        if pmo:
            parts.append(f"<small>{escape(project.state)} &middot; " +
                         "<br>".join(escape(note) for note in project.checks) + "</small>")
        parts.append("</article>")
    parts.append("<h2>Version history</h2>")
    for event in report.events:
        parts.append(f"<p>{escape(event.utc)} UTC &middot; {escape(event.actor)} &middot; "
                     f"{event.status} &middot; {escape(event.note)}</p>")
    if is_evm:
        parts.append(f"<footer>{escape(facts.assumptions)} Simulated delivery only.</footer></main></html>")
        return "\n".join(parts)
    parts.append(f"""<footer>Illustrative calculations &middot; {escape(facts.calculation)}.
Profit = revenue minus actual cost. Margin = profit divided by revenue.
Portfolio margin uses combined totals. Two decimal places, rounded half up.
Simulated sources and distribution. No live AI inference or external delivery.</footer></main></html>""")
    return "\n".join(parts)


def export(report: Report, folder):
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{report.facts.period}-{report.scope.replace(':', '-')}-v{report.version}-{report.audience}-{report.status}"
    if not report.current:
        name += "-historical"
    paths = [folder / (name + ext) for ext in (".json", ".html")]
    paths[0].write_text(json.dumps(contract(report), indent=2, ensure_ascii=False), encoding="utf-8")
    paths[1].write_text(html(report), encoding="utf-8")
    return paths
