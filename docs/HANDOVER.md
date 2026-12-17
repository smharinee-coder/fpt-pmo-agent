# Technical handover | Standalone PMO student prototype

## Install once

Use Windows, Python 3.11 with the Python launcher, and a recent Chrome or Edge. Extract the ZIP to a writable folder. Open Command Prompt inside **FPT PMO Agent**, where requirements.txt is located. Install while a package index or mirror is available.

```bat
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m app.dashboard
```

For later sessions use only the last command in the same folder. Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Leave CMD open. Ctrl+C stops the process. No PowerShell activation, Node, separate database or tenant configuration is required. The standard requirements include the HTTP and Microsoft authentication libraries used by optional adapter tests. The dashboard makes no Microsoft calls.

If port 8000 is occupied, check whether the demo is already running. Stop only your own previous demo before starting another. Reload after a stale-tab warning. If an old view remains selected, return to All projects. Use a single server process and one presenter at a time.

## Architecture and trust boundaries

The browser loads static HTML, CSS and JavaScript from loopback FastAPI. The app selects the synthetic PMO from the fixture. It validates project access on the server. Clients submit a revision and a restricted command. The process lock and revision check prevent replay across browser tabs in this single-process setup. There is no secure user login. Local file access gives access to the demo data.

| File | Responsibility |
|---|---|
| app/dashboard.py, app/web/ | Server routes, constrained chat intents, state assembly, local controls and browser views |
| app/planner.py, app/workflow.py | Mock action proposals, permitted actions, evidence checks, state transitions, stopping and resumption |
| app/storage.py, app/margin.py | SQLite setup, viewing permissions, source and owner validation, decimal calculations |
| app/collection.py, app/portfolio.py | CSV ingestion, request versions, owner checks, simulated delivery, replies, conflict decisions, aggregation |
| app/reports.py, app/report_output.py | Typed snapshots, audience views, decision history and HTML/JSON exports |
| app/agent.py, app/demo.py, app/report.py | Earlier offline CLI entry points. The dashboard uses its own database. |
| app/copilot.py, app/workiq.py | Optional Work IQ desktop experiment, tested only with simulated responses |
| tests/ | Unit, SQLite workflow, mocked provider, HTTP and browser checks |

The browser reads **GET /api/state**. Mutations go to **POST /api/action** with the current revision and a local request header. The server accepts a fixed action vocabulary. Chat can navigate or draft reports. Buttons record consequential decisions. **GET /api/report/{scope}/{version}** accepts a run identifier, audience, format and download flag. The reports service checks authority and returns exact decimal strings in JSON. The current overview reflects live demo state while the preview reflects the selected historical version.

## Storage and fixture contract

- **fixtures/portfolio.json** supplies users, projects, permissions, field owners, channels and Jira records. **close.csv** holds supplementary data. **replies.json** holds synthetic envelopes and English text. **gamma-approval.csv** is imported on receipt. Original single-project and Copilot fixtures are independent.
- **templates/margin.json** names the two required fields, classifications and margin_v1. Evidence is scoped by project, period, currency, field, source, classification and authorised owner. Missing or conflicting values are withheld. A resolution binds to the competing records. The Jira row remains unchanged.
- **data/dashboard/active** identifies the current SQLite file. First load and confirmed reset seed a new run. The previous file stays on disk. None of these files belongs in the source ZIP. The CLI uses data/pmo.db and data/portfolio separately.
- SQLite users, projects, access and owners define local scope. Records hold source payloads. Workflows and steps hold current state, references and observations. Requests and replies hold version, status, sender and message history alongside steps. Reports and report_events store versions, calculations, decisions and content fingerprints. Chat and revision persist browser interaction state. Times are UTC.
- Readiness counts resolved fields across all three projects. The single-currency demo sums validated revenue and actual costs. Profit equals revenue less actual cost. Divide total profit by total revenue for weighted margin. Percentages round half up to two places. Zero revenue requires review. These illustrative rules need business confirmation.

To adapt the demonstration, change copies of synthetic fixtures, update tests, then reset. Keep project IDs, reference IDs and owner assignments consistent. The current response extractor expects explicit labelled confirmation sentences and matching envelope metadata. It does not interpret arbitrary documents. Do not introduce customer data.

## Verification

```bat
.venv\Scripts\python.exe -m pip install playwright==1.66.0
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pytest -q -s tests\test_reports.py::test_upward_workflow
```

Playwright is needed only for the browser tests, which use installed Chrome or Edge. Check for skipped tests if it or the browser is absent. The tests use temporary databases. For an offline fallback after setup, run `.venv\Scripts\python.exe -m examples.generate` to produce synthetic HTML and JSON drafts in examples/reports without touching the dashboard. For a live rehearsal follow [the presenter script](DEMO.md). See [evaluation evidence](EVALUATION.md).

## Limits and future work

The planner and commentary are deterministic. No inference quality, time savings or enterprise compatibility has been measured. The PMO can both review and approve. Exports and local audit records can be copied or modified by someone with filesystem access. Integrity checks do not make SQLite tamper-proof. The standalone app is not suitable for public networking, concurrent production use or confidential information.

Before enterprise deployment, FPT would need to confirm financial policies, source authority, role separation, authenticated identities, record retention, secure hosting and integration permissions. Review each connector independently. Microsoft Copilot remains a proposed provider. A pilot would require verified isolation, permission consent, capacity and billing checks, protected delegated authentication and model-output evaluation. Recheck current documentation before implementation. Keep tool authorisation, calculations and approvals in Python. See [optional integration notes](microsoft-future.md). No ISMS certification or live integration is claimed.
