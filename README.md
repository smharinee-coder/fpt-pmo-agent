# FPT PMO Information & Reporting Agent

NTU ASEAN PEAK student proof of concept. **Milestone 16 · Evidence recommendations and PMO review** with synthetic records, a deterministic mock planner and simulated Teams and Outlook delivery. No Microsoft account, model runtime, network service or enterprise permission is needed for the demo. This illustrates a proposed process. No FPT approval of financial definitions, ISMS compliance or production readiness is implied.

## Current workspace

[Evidence review walkthrough, rules and limits](docs/EVIDENCE_REVIEW.md) · Compare Gamma’s November revenue before and after the Finance sign-off. The deterministic recommendation requires a separate PMO decision.

Ask **Show Beta’s Q3 worklogs**, then **How did you calculate that?**, **Why?**, **Who should I ask?** and **Draft a message**. Review the optional clarification before approval. Delivery is a separate simulation.

Start with [the review guide](docs/WORKSPACE_UI.md). Project Overview now shows PMO Review Status. Expand PMO actions for evidence details. Use Financial Information for readiness and Information Requests → Supplementary for extra requirements. Provider controls are in Agent Connections and Diagnostics.

## Final release

- **For a quick walkthrough** open [the standalone file](demo/FPT_PMO_Final_Prototype.html) in Chrome or Edge. No installation, server or internet needed. Its embedded JavaScript simulates the backend and saves changes in tab session storage where supported. Reset before presenting. OCR and Microsoft authentication are unavailable in this file.
- **For authoritative validation** use the full Python application. Read [the technical handover](docs/HANDOVER.md) for setup and exact ZIP verification commands.
- [Three-minute and extended presentations](docs/FINAL_DEMO.md) · [Evaluation and limits](docs/FINAL_EVALUATION.md).
- Previously built archives may predate these conversation changes. The release ZIP is named `FPT-PMO-Final-Prototype.zip`. Older milestone notes describe earlier versions. The final guides take precedence.

## Start here

See [AI integration, OCR installation and evaluation](docs/AI_INTEGRATION.md). Update the virtual environment with `.venv\Scripts\python.exe -m pip install -r requirements.txt` before launching. The default is offline. Microsoft Work IQ is gated and live inference remains unverified. For optional local English screenshot processing install `requirements-ocr.txt` on Windows and run `set PMO_OCR=windows` before launch. Use **Ask PMO Assistant → Tools & image**.

Start with the [workspace guide and presentation walkthrough](docs/WORKSPACE_UI.md). The browser covers all 16 reporting contexts, delegated collection and all three report types. The earlier Milestone 6 ZIP predates this workspace.

For implementation details see [project data](docs/PROJECT_DATA.md), [delegated collection](docs/AGENT_FEATURES.md) and [comprehensive reporting](docs/COMPREHENSIVE_REPORTING.md).

For a fresh copy, use the current source tree and open Windows Command Prompt in the folder containing this README. Install Python 3.11 first. Internet or an approved package mirror is needed for installation only.

```bat
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m app.dashboard
```

## Launch the interactive dashboard in Windows Command Prompt

For an existing setup in Downloads, use the commands below. If you extracted elsewhere, change the first line to your actual folder.

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
.venv\Scripts\python.exe -m app.dashboard
```

Open [the local workspace](http://127.0.0.1:8000/) in Chrome or Edge. Leave CMD open. Stop the server with Ctrl+C. No Node, build step, separate database service or Microsoft sign-in is needed. For a new checkout, see the Python environment setup below.

1. Choose **Reset demo** and confirm to restore November 2026. In Financial Information, check 4/6 margin fields and 9/12 EVM inputs.
2. Select Project Beta and open **Ask PMO Assistant**. Identify missing information, draft the cost request, approve it and simulate delivery. Try the partial reply, then the confirmed cost.
3. Select Project Gamma and ask what is missing. Draft, approve and simulate delivery. Choose Finance clarification, compare both values and record the rationale for USD 120,000.
4. Choose **All projects → Financial Information**. Check 6/6 and 16.00%. Draft the report, record review and give final approval. Inspect the HTML and JSON downloads and **Audit History**.

The assistant uses a limited deterministic intent router. Confirm consequential decisions with the versioned controls. Refresh after another tab changes shared records. Activity times are UTC.

The local server binds only to 127.0.0.1. It uses one server-selected synthetic PMO, a single process and one shared workspace across tabs. There is no enterprise authentication. Keep the server on loopback. Use synthetic text only. Each run stores local conversation and workflow history in data/dashboard. Reset switches to a fresh run and retains the old database. The CLI's data/portfolio files are separate. The default workspace makes no Copilot calls.

### Dashboard tests

Run `.venv\Scripts\python.exe -m pytest -q` for regression and HTTP tests. The browser checks use optional Playwright with installed Chrome or Edge. They skip if the testing tools are absent. To install for testing only, run `.venv\Scripts\python.exe -m pip install playwright`. Use `.venv\Scripts\python.exe -m pytest -q tests\test_browser.py` to exercise the workflow in headless Chrome or Edge. Set `set PMO_SCREENSHOTS=1` first to save browser captures under docs/screenshots. Tests use temporary databases and ephemeral localhost ports.

## Milestone 4 | offline management reports

Sample exports are excluded from the source ZIP. Run `python -m examples.generate` first to create them. Open the [initial PMO draft](examples/reports/2026-11-portfolio-v1-pmo-draft.html), [partial senior draft](examples/reports/2026-11-portfolio-v2-senior-draft.html), [complete senior draft](examples/reports/2026-11-portfolio-v3-senior-draft.html), [portfolio JSON](examples/reports/2026-11-portfolio-v3-senior-draft.json) or [Gamma source review](examples/reports/2026-11-P003-v1-pmo-draft.html). These are synthetic snapshots with scripted collection decisions. They have no final human approval. Open HTML locally in a browser and use Ctrl+P to print or save as PDF.

### Quick verification in Windows Command Prompt

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
.venv\Scripts\activate.bat
python -m pytest -q -s tests\test_reports.py::test_upward_workflow
python -m pytest -q
```

The first test scripts the PMO decisions through 4/6, 5/6 and 6/6, approval and simulated release. All tests use isolated databases. To regenerate the sample drafts from the fixtures, run `python -m examples.generate` from the project root. It uses an in-memory database and replaces the sample files only.

### Guided demo with your own decisions

Use the November collection walkthrough below. Start a fresh run if you want the version numbers below to match. Reset retains existing databases. After each milestone in collection, run the corresponding draft command once.

| When | CMD command | New version in a fresh run |
|---|---|---|
| Immediately after portfolio start | `python -m app.report draft portfolio` | v1 at 4/6 |
| After Beta's confirmed reply | `python -m app.report draft portfolio` | v2 at 5/6 |
| After selecting the approved Gamma source | `python -m app.report draft portfolio` | v3 at 6/6 |
| Any time after portfolio start | `python -m app.report draft P001` | Separate Alpha series, v1 |

You can also draft P002 or P003 individually. The scope **portfolio** always includes all projects in this run. A missing permission denies the portfolio. A ready project can be approved independently while another remains incomplete.

After drafting the complete version, review the source references and both presentations. The edit command replaces the displayed management commentary with your text and creates v4. Skip edit to retain deterministic commentary and substitute 3 for 4 below. Use the version displayed by your own commands.

```bat
python -m app.report history portfolio
python -m app.report show portfolio 3
python -m app.report show portfolio 3 --audience senior
python -m app.report edit portfolio 3 Finance confirmed the Gamma change order. Beta uses closed costs.
python -m app.report show portfolio 4
python -m app.report review portfolio 4
python -m app.report approve portfolio 4
python -m app.report release portfolio 4
python -m app.report export portfolio 4 --audience senior
python -m app.report history portfolio
```

Read the displayed draft before recording review. Each command saves a separate event with the synthetic PMO identity, UTC time, version and content digest. Only a reviewed, complete, current version can be approved. Release requires that same approved version and records a **local simulation**. No recipients are contacted. Exports are allowed for review at any stage and do not constitute release. The command prints the local paths under data/exports for the current run. Each export includes stage and version. An already downloaded file remains a point-in-time copy.

**Rejection demo.** For a fresh Alpha draft, run `python -m app.report reject P001 1 Explain the source of actual costs`. Rejected versions cannot be approved. Create a replacement with `python -m app.report edit P001 1 The November close provides confirmed costs for Alpha.` and review version 2. Editing after approval also requires renewed review. The original deterministic text remains in the evidence snapshot. Human commentary requires judgement and does not change financial inputs.

**Changed evidence.** Normal collection events already revalidate the project. Generate a new draft after those events. A direct database evidence change outside the collection workflow also blocks review, approval and release. For that exceptional case, finish pending communication and run `python -m app.report reassess P001` with the affected project ID. Reassessment discards earlier conflict choices for that project and preserves the decision trail. Resolve any new gaps, draft again and repeat review. Reassessment reads SQLite records. To reload edited fixture files, start a fresh portfolio run instead.

### Dashboard contracts and limits

- app/reports.py provides Pydantic Report, Snapshot, Project, Figures, Resolution and Event models. Use setup(db), change(db, actor, scope, action, version, text), get(db, actor, scope, version, audience) and history(db, actor, scope). Read operations check project grants. The actor must own the workflow and report. In this offline demo the same synthetic PMO can author, review and approve. Identity verification and segregation of duties need a future deployment decision.
- app/report_output.py provides contract(report), html(report) and export(report, folder). The PMO view includes checks, owners and eligible evidence snapshots. The senior view keeps financial figures, decisions and source references. Both use one immutable version. Monetary values and percentages are exact decimal strings in JSON. Unavailable values are null. The totals object is null until eligible. Project profit and margin derive from the revenue and actual cost sources. Portfolio totals derive from those projects.
- The calculation ID comes from templates/margin.json. Increment it when formulas change and update the matching calculator. Each draft stores the values, references, decisions and evidence fingerprints in reports. The report_events table records every version and decision. Integrity checks detect inconsistent content, but a local SQLite file is not tamper-proof. Historical versions remain readable and are labelled when no longer current.
- Only the existing margin template is supported. Commentary is deterministic or PMO-edited. There is no live AI call or enterprise distribution. The local dashboard uses these same services.

## November 2026 portfolio walkthrough

Use Windows Command Prompt in the existing project. For a new checkout, see the Python 3.11 setup below. Each command is a separate process. SQLite retains the state between them. To see the whole acceptance test with scripted PMO decisions in an isolated temporary database, run the first two lines.

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
.venv\Scripts\python.exe -m pytest -q -s tests\test_portfolio.py::test_full_portfolio
.venv\Scripts\activate.bat
python -m app.portfolio reset
python -m app.portfolio start Prepare the November 2026 portfolio margin report
python -m app.portfolio status
```

Reset creates a new timestamped database in data/portfolio and makes it the current run. It preserves previous runs, the original fixtures and data/pmo.db. Start also seeds an empty installation. Repeating start on the current run resumes existing project workflows. Reset to import fixture edits or start the demonstration again. The start command also accepts an interactive prompt with no trailing text. Use a single month and year with the words portfolio and margin. The offline grammar is intentionally narrow.

| Project | Starting evidence | Collection decision |
|---|---|---|
| P001 Alpha | Jira revenue and confirmed spreadsheet cost | Both fields ready. No outreach. |
| P002 Beta | Jira revenue, a forecast and an older close | Missing actual cost. Ask the Beta Cost Controller. |
| P003 Gamma | Jira and Finance disagree on revenue. Cost is confirmed. | Ask the Finance Lead or explicitly resolve the conflict. |

The initial display should show **4/6 resolved** and withhold the portfolio calculation. Use show to inspect sources, excluded values, owners, the current message and any replies. Review each draft before approving the displayed version.

### Beta | stale cost and unconfirmed estimate

```bat
python -m app.portfolio show P002
python -m app.portfolio draft P002 actual_cost
python -m app.portfolio edit P002 1 Please confirm Project Beta actual cost for November 2026 in USD after reconciliation.
python -m app.portfolio approve P002 2
python -m app.portfolio send P002 2
python -m app.portfolio reply P002 partial
python -m app.portfolio reply P002 beta
python -m app.portfolio show P002
```

The partial reply leaves the request open. The Teams confirmation distinguishes the 70,000 forecast from the 68,000 actual. Revalidation should bring the count to 5/6. To demonstrate excluded replies, use **wrong-month** or **wrong-owner** instead of partial before accepting beta. Each reply reference can be processed once per run.

### Gamma | competing revenue

```bat
python -m app.portfolio draft P003 revenue
python -m app.portfolio approve P003 1
python -m app.portfolio send P003 1
python -m app.portfolio reply P003 gamma
python -m app.portfolio show P003
python -m app.portfolio resolve P003 revenue MAIL-312 Finance sign-off includes change order CO-17
python -m app.portfolio status
python -m app.portfolio history P003
```

Outlook confirmation and its CSV attachment support the higher value. The competing Jira record stays intact. The count remains 5/6 until the PMO selects a validated reference with a reason. History lists UTC timestamps, step numbers, decisions, request versions, actor, results and evidence. Use history P002 for the cost workflow.

The expected final check is 6/6, Alpha 24%, Beta 15%, Gamma 10%, total revenue USD 300,000, cost USD 252,000, profit USD 48,000 and weighted margin 16%. These are acceptance targets. The software calculates from evidence and the tests also change the inputs to verify recalculation. This view is a collection and metrics preview. Use app.report above for versioned reporting and approval.

### Rejection and edits

For a separate rejection demonstration, reset and start, then run these commands.

```bat
python -m app.portfolio draft P002 actual_cost
python -m app.portfolio reject P002 1
python -m app.portfolio history P002
python -m app.portfolio draft P002 actual_cost
```

Rejection prevents delivery. The new draft uses a higher version. Editing a draft or an approved but unsent request clears approval and increments the version. Always use the latest displayed version. Only the configured owner can receive that field. A send records local simulated delivery only. It cannot send email or Teams messages. Do not enter real data in edits or decision reasons.

### How the portfolio works

- **fixtures/portfolio.json** defines fictional project IDs, Jira tickets, synthetic role identities, viewing permissions, information owners and channels. The portfolio PMO sees all three projects. The Alpha PMO sees only Alpha. Owner assignments do not grant portfolio access.
- **fixtures/close.csv** contains the synthetic spreadsheet. Each extracted amount points to column E and its row number. **fixtures/replies.json** contains simulated incoming text and envelope metadata. Future messages and **fixtures/gamma-approval.csv** enter the evidence database only on explicit reply simulation.
- **app/portfolio.py** delegates each project to the existing controlled planner, checks access to the full scope and aggregates only complete same-period, single-currency results. **app/collection.py** handles drafts, version-specific decisions, simulated delivery, reply validation and explicit conflict choices. It adds requests and replies to the existing SQLite schema for this demo. **app/workflow.py** rechecks eligibility after a response or decision. The selected value applies only to the reviewed candidate set.
- **tests/test_portfolio.py** tests the initial and final calculations, rejection, reapproval, replay and duplicate prevention, partial or invalid messages, CSV extraction, source preservation, permission limits and reset across separate CLI invocations. Run all tests with `python -m pytest -q`.
- **Separate preliminary CLI** — the [Microsoft Copilot adapter](docs/microsoft-future.md) has been tested with simulated responses. It has never been validated against the live service. Its authentication and billing have no role in this workflow. The mock is deterministic software, with no genuine AI inference.

### Synthetic assumptions and decisions for FPT to confirm

| Demo rule | Confirm before any enterprise use |
|---|---|
| A calendar month, three independent projects, USD only and no eliminations | Reporting cut-off, fiscal periods, portfolio membership, intercompany adjustments, currency conversion and FX date |
| Jira provides an official revenue candidate. Finance may confirm an alternative. | Revenue recognition, approved changes, billing versus recognised revenue, tax treatment, source precedence and authority |
| A confirmed monthly cost is eligible. Forecasts and earlier periods are excluded. | Direct and indirect costs, labour, invoices, accruals, overheads, closing status, freshness and corrections |
| Illustrative profit = revenue minus actual cost. Margin = profit / revenue × 100. Portfolio margin uses total profit / total revenue. Decimal rounding is half up at two percentage places. Zero revenue requires review. | Approved KPI formula and terminology, rounding policy, negative or zero revenue handling, materiality and missing-data policy |
| Each project has two equally counted required fields. No portfolio figures until every project is ready. | Report templates, field definitions, optional fields, completeness thresholds and exception policy |
| One assigned owner per field and a synthetic local PMO performing both approval and resolution | Verified identity, delegations, project entitlements, escalation, approval separation, rejection and SLA rules |
| Local CSVs and predefined English confirmation sentences with matching sender, period, field and currency | File formats and signing, trusted sender mapping, attachment validation, language coverage, ambiguity handling and manual review |
| Local SQLite logs and reusable fictional accounts | Data classification, security review, retention, deletion, audit integrity, authentication, deployment and user access controls |

The local identity is fixed for repeatable demos. Anyone with access to the local files can change the data. There is no secure enterprise login or immutable audit store. The text extractor supports the packaged sentence patterns only. It cannot determine whether a human's statement is truthful. No direct changes to Jira are possible.

## Milestone 2 quick start in Command Prompt

Run from the project root. No model installation or API key is needed.

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
.venv\Scripts\python.exe -m app.agent Prepare the November 2026 margin report for Project Alpha
.venv\Scripts\python.exe -m app.agent Prepare a margin report for Project Alpha
```

The first run should pause on conflicting evidence. The second asks for a month and year. Replace 2 below with the workflow number printed by the second command.

```bat
.venv\Scripts\python.exe -m app.agent --resume 2 --clarify Check margin readiness for Project Alpha November 2026
.venv\Scripts\python.exe -m app.agent --history 2
.venv\Scripts\python.exe -m pytest -q -s tests\test_workflow.py::test_scenarios
.venv\Scripts\python.exe -m pytest -q
```

Use --resume with the workflow number to continue an interrupted active run. A pending approval or conflict stays paused. Only an ambiguous request accepts --clarify with a full replacement instruction. The configurable --limit defaults to 15 proposals per invocation. A blocked workflow requires a new assessment.

### Agent architecture and Python contracts

- app/agent.py runs the offline mock only. It exposes no HTTP routes. The trusted local fixture selects a viewer and one project. Anyone with local file access can change the fixture or database. Do not use real records.
- app/planner.py recognises limited English margin requests with the selected project name and one month and year or YYYY-MM. Include readiness, ready, missing, gaps or completeness to check inputs without calculating. The grammar cannot reliably interpret arbitrary prose. The mock inspects the latest observation and proposes one Pydantic Action. It uses rules and has no learned language understanding.
- app/workflow.py exposes start(db, viewer, project, instruction) returning a workflow ID, run(db, viewer, workflow, model=None, limit=15) returning a state, clarify(db, viewer, workflow, instruction) and history(db, viewer, workflow). History rows contain step number, UTC timestamp, proposal or event, JSON observation and resulting state. SQLite workflows and steps persist separately from the original demo activity. Use app.agent --history for agent runs.
- The controller checks access, permitted next actions and exact arguments. It inventories local source groups and validates selected records with app/margin.py. It checks all available groups for conflicts before calculation. Only the backend supplies amounts, recipients and permissions. A changed source snapshot blocks the run to prevent stale decisions.
- metrics_ready means illustrative numbers are available. check_complete means a readiness assessment has finished, possibly with gaps. awaiting_request_approval is a checkpoint only. No request exists yet. The portfolio command adds explicit human decisions at these checkpoints. Zero revenue requires manual review.
- tests/test_workflow.py changes copies of the demo fixture in isolated databases. The complete scenario has two confirmed message fields. The supplementary scenario starts with Jira revenue and finds confirmed document cost. The missing scenario has only revenue. The conflict scenario supplies confirmed cost and conflicting revenue. The ambiguous scenario omits the period.

## Run in Windows Command Prompt

From the existing project folder, use the virtual environment directly. Activation is optional.

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
.venv\Scripts\python.exe -m app.demo
.venv\Scripts\python.exe -m app.demo --history
.venv\Scripts\python.exe -m pytest -q
```

For a fresh checkout with Python 3.11 installed, run these setup commands once from the project root before using the commands above.

```bat
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

SQLite comes with Python. No API key, model, server or external service is needed. FastAPI and Uvicorn are included for future API work.

## What to expect

The demo compares November 2026 Jira revenue of USD 100,000 with USD 105,000 in a supplementary sheet. It preserves both references. The sheet's USD 80,000 is an estimate. The check reports a revenue conflict for finance and missing actual cost for delivery. A blocked result is a successful detection of incomplete data. No message is sent and no final report is generated.

Each assessment appends events to data/pmo.db. History shows event ID, UTC time, viewer, project, period, action and detail. Reading history does not append events. On first launch SQLite imports the fixture. Later launches keep existing records and assignments. To try changed fixture records, use a separate fresh database via connect or move the closed local database to a backup location before running again. The viewer, project and period for the CLI and the template are read each run.

For the complete-data example, run the isolated calculation test in Command Prompt.

```bat
.venv\Scripts\python.exe -m pytest -v tests\test_foundation.py::test_matching_evidence_preserves_both_sources
```

That test supplies matching revenue and confirmed cost of USD 78,000. It expects USD 22,000 margin and 22.00%. Tests use in-memory or temporary databases and leave the demo database alone.

## How the modules work

- fixtures/demo.json holds users, project access, owners and synthetic source records. An owner assignment is scoped to one project and field. Ownership alone does not grant access to project history.
- templates/margin.json specifies the required inputs and permitted classifications for margin_v1. Only this calculation is supported.
- app/storage.py creates the small SQLite schema, loads records once and checks project access for assessment and history.
- app/demo.py coordinates the check and records what happened. It also provides the terminal interface.
- app/margin.py validates records with Pydantic, groups equal amounts while keeping their references, flags gaps and calculates with Decimal.
- tests/test_foundation.py checks the demo, alternate inputs, permissions, history and decimal arithmetic.

## Current Python contracts

There are no HTTP routes yet. Call these internal functions with a trusted viewer identity.

- connect(path, fixture) opens SQLite and seeds empty project tables. The caller closes the connection.
- assess(db, viewer, project, period) accepts a YYYY-MM period and returns (result, events). Result contains candidates grouped by field and Decimal amount, gaps by field and metrics or None. Each event contains viewer, project, period, action and detail.
- history(db, viewer, project) returns authorised events in insertion order. Both reads raise PermissionError if access is absent.
- calculate_margin(revenue, actual_cost) accepts validated Decimal inputs. Margin equals revenue minus actual cost. Percentage equals margin divided by revenue times 100, rounded half up to two places. Zero revenue yields an undefined percentage and a review warning.

## Boundaries and next steps

The offline viewer and source identities come from trusted synthetic fixtures. The offline commands demonstrate permissions without login or sender authentication. Do not expose these functions directly to a client. Source records simulate Jira, spreadsheets and messages. The check treats older months as stale, rejects future months and mismatched currencies, and accepts decimal strings with up to 15 whole digits and two fractional digits. Only confirmed owner evidence qualifies for actual cost in this template.

The older demo and agent commands remain single-project interfaces. Use app.portfolio for Milestone 3. The original app.demo command continues to run backend checks independently of the planner.
