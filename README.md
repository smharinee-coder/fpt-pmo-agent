# FPT PMO Agent

A local web application that assists a Project Management Office in collecting financial evidence, detecting information gaps, and producing versioned management reports for a synthetic IT services portfolio.

Jira provides official revenue and schedule data, but actual costs, earned value figures and qualitative project context routinely arrive late, conflict, or are assigned to the wrong owner. This application models that collection problem: it identifies which fields are missing or conflicting, routes requests to the right contact (including acting delegates during leave), applies human approval gates before any simulated delivery, and assembles a traceable management report once every required field is resolved.

The backend is a deterministic Python server. The conversational assistant uses a rule-based intent router. All Jira, Teams and Outlook interactions are simulated using packaged fixtures. No external service, Microsoft account, or AI model is required to run the application.

---

## Application preview

**Portfolio overview — 4/6 fields resolved, portfolio totals withheld**

![Portfolio overview](docs/screenshots/overview.png)

**Earned value comparison — 12/12 resolved, hidden issue flagged for Beta**

![EVM dashboard](docs/screenshots/evm.png)

**Bundled outreach — EV and AC routed to acting deputy during leave**

![Bundled request](docs/screenshots/bundle.png)

**Conversational assistant — gap identification and report drafting**

![PMO assistant](docs/screenshots/assistant.png)

**Evidence review — competing revenue sources, PMO selects with reason**

![Evidence review](docs/screenshots/review.png)

**Comprehensive management report — supplementary context accepted**

![Management report](docs/screenshots/management.png)

---

## Key features

| Feature | Implementation |
|---|---|
| **Cross-source retrieval** | Reads evidence from simulated Jira, document (CSV) and message (Teams/Outlook) sources in a defined precedence order |
| **Gap detection** | Identifies missing, stale, conflicting and unconfirmed fields per project per period; withholds portfolio totals until all required fields are resolved |
| **Owner and delegate routing** | Resolves the accountable contact per field using org chart rules; falls back to an authorised delegate or project manager when the owner is on leave |
| **Bundled outreach** | Groups multiple open fields for the same contact into a single draft request |
| **Human approval gates** | Every request requires explicit PMO draft → approve → send steps; editing a draft invalidates approval and increments the version |
| **Simulated delivery** | Approval logs a local simulation; no message leaves the application |
| **Conflict resolution** | Competing eligible values (e.g. Jira vs Finance revenue) are held open until the PMO selects one with a documented reason |
| **Evidence fingerprinting** | Each workflow step records a SHA-256 snapshot of the source evidence; a changed snapshot blocks further progress and requires reassessment |
| **Versioned reports** | Reports follow draft → review → approve → release; each version is immutable; approval requires a complete, reviewed, current snapshot |
| **Three report types** | Margin (revenue, actual cost, profit, weighted margin), EVM (BAC, PV, EV, AC, SPI, CPI, EAC, VAC, hidden issues), Comprehensive (financial + qualitative context) |
| **Supplementary collection** | PMO can raise required or optional information items (effort variance, customer acceptance, recovery plans, custom topics) and collect evidence through the same request workflow |
| **Deterministic assistant** | Rule-based intent router answers gap, metric, and report questions; routes consequential actions back to the workspace controls |
| **Audit trail** | Every workflow step, request decision, reply, resolution and report event is recorded in SQLite with UTC timestamps and content digests |

---

## System architecture

```mermaid
graph TD
    Browser["Browser\nSingle-page app\napp/web/"] -->|REST over loopback| API

    subgraph API["FastAPI server · app/dashboard.py"]
        Router["Request router"]
        Chat["Intent router\napp/planner.py"]
        Controller["Workflow controller\napp/workflow.py"]
        Collection["Collection engine\napp/collection.py"]
        Reports["Report service\napp/reports.py"]
    end

    Router --> Chat
    Router --> Controller
    Router --> Collection
    Router --> Reports

    subgraph Data["Data layer"]
        SQLite["SQLite\nWorkflows, steps, requests,\nreplies, reports, audit"]
        Fixtures["Fixtures\nJira, documents, messages,\norg chart, routing rules"]
    end

    Controller --> SQLite
    Collection --> SQLite
    Reports --> SQLite
    Controller --> Fixtures
    Collection --> Fixtures

    subgraph Calc["Calculation modules"]
        Margin["app/margin.py\nRevenue · cost · profit"]
        EVM["app/evm.py\nSPI · CPI · EAC · VAC"]
        OrgChart["app/orgchart.py\nOwner · delegate · escalation"]
    end

    Controller --> Margin
    Controller --> EVM
    Controller --> OrgChart

    subgraph Optional["Optional · not active by default"]
        WorkIQ["Microsoft Work IQ\napp/workiq.py · app/copilot.py\nRequires tenant config and credits"]
    end

    Controller -.->|"Interchangeable model interface\nMockModel active by default"| Optional
```

**Boundaries:**
- The server binds to `127.0.0.1` only. All state mutations require the `X-PMO: local` header and a same-origin check.
- `MockModel` (deterministic rules) is the active model. The `Copilot` adapter in `app/copilot.py` connects to Microsoft Work IQ but requires a configured Entra tenant, delegated permissions, and confirmed synthetic isolation before use. It has never been validated against the live service.
- Jira, Teams and Outlook are simulated entirely through packaged JSON/CSV fixtures.

---

## Workflow

### Downstream: information collection

```mermaid
sequenceDiagram
    participant PMO
    participant App
    participant Evidence as Evidence sources<br/>(Jira / CSV / message)
    participant Owner as Field owner / delegate

    PMO->>App: Start portfolio assessment
    App->>Evidence: Retrieve Jira, document, message sources
    App-->>PMO: Show gaps (missing / stale / conflicting)
    PMO->>App: Draft outreach request
    App-->>PMO: Show proposed recipient, fields, body
    PMO->>App: Approve request (version locked)
    PMO->>App: Confirm simulated delivery
    Owner-->>App: Reply received (simulated)
    App->>App: Validate sender, period, currency, ownership
    App-->>PMO: Show accepted or excluded reply, updated gap count
    alt Conflict remains
        PMO->>App: Select reference with documented reason
    end
    App-->>PMO: All fields resolved, totals available
```

### Upstream: reporting

```mermaid
sequenceDiagram
    participant PMO
    participant App

    PMO->>App: Draft report (snapshot taken)
    App-->>PMO: Show resolved/required count, commentary
    PMO->>App: Record review
    PMO->>App: Approve version
    App->>App: Check: complete, reviewed, current snapshot
    PMO->>App: Release (simulated local only)
    PMO->>App: Export HTML or JSON
```

Each approval step checks that the version is complete, that the evidence snapshot matches the current database state, and that the transitions are in order. Editing commentary, changing evidence, or approving an outdated version requires starting from a new draft.

---

## Technology stack

| Layer | Technology |
|---|---|
| Web server | FastAPI 0.168, Uvicorn 0.57 |
| Data validation | Pydantic 2.14 |
| Database | SQLite (stdlib) |
| Calculations | Python `decimal` with `ROUND_HALF_UP` |
| Authentication (optional adapter) | MSAL 1.40, delegated Entra sign-in |
| HTTP client (optional adapter) | Requests 2.34 |
| Image processing | Pillow 13.0 (available, not currently used in core flow) |
| Cryptography | cryptography 51.0 (available for future use) |
| Testing | pytest 9.2, optional Playwright (browser tests) |
| Frontend | Vanilla JS, single HTML page served as a static asset |

---

## Getting started

### Prerequisites

- Python 3.11 (the `py` launcher on Windows or `python3.11` on macOS/Linux)
- No external database, Node.js, build step, or Microsoft account required

### Installation

```bash
# Clone the repository
git clone https://github.com/smharinee-coder/fpt-pmo-agent.git
cd fpt-pmo-agent

# Create a virtual environment
python3.11 -m venv .venv

# Activate it
# macOS / Linux:
source .venv/bin/activate
# Windows:
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Start the application

```bash
python -m app.dashboard
```

Open `http://127.0.0.1:8000` in Chrome or Edge. Stop the server with `Ctrl+C`.

The first request seeds a fresh SQLite database under `data/dashboard/`. Use **Reset demo** in the navigation bar to archive the current run and start again from the initial state.

### Environment variables

No environment variables are required for the standard demonstration. The optional Microsoft Work IQ adapter uses the following:

| Variable | Purpose |
|---|---|
| `PMO_TENANT_ID` | Entra Directory (tenant) GUID |
| `PMO_CLIENT_ID` | Registered desktop application GUID |
| `PMO_TEST_USER_OID` | Isolated test user Object ID |
| `PMO_SYNTHETIC_ISOLATION` | Must be set to `confirmed` before any live call |

See [`docs/MICROSOFT_COPILOT.md`](docs/MICROSOFT_COPILOT.md) for full setup requirements.

---

## Usage example

This example walks through the November 2026 margin workflow end to end.

**1. Open the portfolio.** The dashboard starts at **4/6 fields resolved**. Alpha has confirmed cost from a CSV source; Beta is missing confirmed actual cost; Gamma has conflicting revenue between Jira and Finance.

**2. Identify the Beta gap.** Select Project Beta, open **Ask PMO Assistant**, and ask "What is missing for Project Beta?" The assistant reports a stale October cost and a missing confirmed November actual cost. It names the Cost Controller as the responsible owner.

**3. Collect Beta's cost.** Under **Information Requests**, draft the request. Review the recipient, field, and message body, then approve the specific version. Confirm **Simulate delivery**. When the reply arrives in the Inbox, select **Confirmed cost** (USD 68,000). The partial reply (USD 70,000 estimate) demonstrates why unconfirmed values are excluded. The portfolio moves to **5/6**.

**4. Resolve the Gamma conflict.** Select Gamma and repeat the outreach steps. After Finance confirmation arrives with a CSV attachment, both the Jira value (USD 100,000) and the Finance value (USD 120,000) remain visible. Select USD 120,000 and enter the documented reason (change order CO-17). The portfolio reaches **6/6**.

**5. Draft and approve the report.** Select **All projects → Financial Information**. Ask the assistant "Generate a November portfolio margin report". Open **Management Reports**, record review, and confirm approval. The figures are USD 300,000 revenue, USD 252,000 cost, and **16.00%** weighted margin. Download as HTML or JSON. Release is a local simulation.

---

## Repository structure

```
fpt-pmo-agent/
├── app/
│   ├── dashboard.py        # FastAPI application, all HTTP routes
│   ├── workflow.py         # Workflow controller: state machine, evidence fingerprinting
│   ├── collection.py       # Request drafting, approval, delivery, reply validation
│   ├── reports.py          # Versioned report service: draft → review → approve → release
│   ├── report_output.py    # HTML and JSON rendering for PMO and senior audiences
│   ├── margin.py           # Evidence validation and margin calculations (Decimal)
│   ├── evm.py              # Earned value calculations: SPI, CPI, EAC, VAC, status
│   ├── planner.py          # Model interface, MockModel, interpret() grammar
│   ├── copilot.py          # Optional Microsoft Work IQ adapter (not active by default)
│   ├── workiq.py           # Entra sign-in and Work IQ REST transport
│   ├── orgchart.py         # Owner and delegate routing from org chart rules
│   ├── project_data.py     # Simulated Jira views: tickets, milestones, worklogs, etc.
│   ├── requirements.py     # Supplementary information item contracts
│   ├── supplementary.py    # Supplementary collection: create, draft, accept, decline
│   ├── management.py       # Comprehensive report builder
│   ├── periods.py          # Reporting calendar (Jan–Nov 2026, quarterly, FY)
│   ├── storage.py          # SQLite schema, seed, access control
│   ├── portfolio.py        # Portfolio orchestration across projects
│   ├── agent.py            # CLI entry point for the offline workflow runner
│   └── web/                # Static frontend: HTML, CSS, JS
├── fixtures/               # Synthetic Jira, message, CSV, org chart and routing data
├── templates/              # Calculation templates: margin_v1, evm_v1, comprehensive_v1
├── tests/                  # pytest suite (148 collected; browser tests require Playwright)
├── examples/               # Pre-generated sample reports; regenerate with examples/generate.py
├── docs/                   # Detailed setup, workflow and integration guides
└── requirements.txt
```

---

## Testing

Run the core suite (no browser required):

```bash
pytest -q --ignore=tests/test_browser.py
```

Run the full suite including browser automation (requires Chrome or Edge and Playwright):

```bash
pip install playwright
pytest -q
```

Save browser screenshots to `docs/screenshots/` during the browser run:

```bash
PMO_SCREENSHOTS=1 pytest -q tests/test_browser.py
```

**Verified results** (from `docs/EVALUATION.md`):

| Scenario | Result |
|---|---|
| Portfolio start: 3 projects, 4/6 resolved | Alpha has confirmed evidence; Beta lacks cost; Gamma has conflicting revenue |
| Invalid replies (wrong period, wrong sender, partial) | All excluded; readiness stays at 4/6 |
| Beta confirmed cost (USD 68,000) | 5/6 resolved; USD 70,000 estimate excluded |
| Gamma PMO conflict resolution (USD 120,000) | 6/6 resolved; Jira record retained as alternative |
| Approval and release | HTML and JSON export with **16.00%** weighted margin |
| Changed inputs (Beta USD 65,000, Gamma USD 110,000) | API returns **14.14%**; JSON preserves alternate references |
| Two consecutive browser demonstration cycles | Both reached approval; reset returned to 4/6 each time |
| EVM: 12/12 resolved | SPI 0.915, CPI 0.908, EAC USD 3,414,809.59, Amber overall; Beta hidden issue (PM Green / EVM Red) |

These results are specific to the packaged synthetic fixtures and the deterministic `MockModel`. They do not measure live AI model performance.

---

## Implementation status and boundaries

| Area | Status |
|---|---|
| Portfolio margin collection and reporting | Implemented |
| Earned value collection and reporting | Implemented |
| Comprehensive (financial + qualitative) reporting | Implemented |
| Owner and delegate routing (org chart rules) | Implemented |
| Human approval gates and audit trail | Implemented |
| Simulated Jira, Teams and Outlook | Simulated via fixtures — no network calls |
| Conversational assistant (intent router) | Implemented — deterministic rule-based, not a language model |
| Microsoft Work IQ adapter | Code present in `app/copilot.py` / `app/workiq.py`; **not tested against the live service** |
| Enterprise authentication | Not implemented — single synthetic PMO identity in fixtures |
| Screenshot / document analysis | Not implemented |
| Production deployment | Not applicable — loopback only |

All financial figures, project names, identities, and org chart entries are synthetic. The application does not connect to any Jira instance, send any message, or write outside the local `data/` directory. The SQLite audit log is not tamper-proof; it records decisions for demonstration purposes only.

---

## Documentation

| Document | Contents |
|---|---|
| [`docs/WORKSPACE_UI.md`](docs/WORKSPACE_UI.md) | Full browser walkthrough: margin, EVM, and comprehensive report flows |
| [`docs/AGENT_FEATURES.md`](docs/AGENT_FEATURES.md) | Information collection deep-dive: routing, delegation, bundled requests, API contract |
| [`docs/EVM.md`](docs/EVM.md) | EVM calculation definitions, data table, API contract, historical regression |
| [`docs/COMPREHENSIVE_REPORTING.md`](docs/COMPREHENSIVE_REPORTING.md) | Supplementary collection and comprehensive report API walkthrough |
| [`docs/EVALUATION.md`](docs/EVALUATION.md) | Acceptance figures, test scenario table, presentation fixes |
| [`docs/MICROSOFT_COPILOT.md`](docs/MICROSOFT_COPILOT.md) | Work IQ adapter: prerequisites, tenant setup, isolation requirements, known errors |
| [`docs/PROJECT_DATA.md`](docs/PROJECT_DATA.md) | Fixture schema, evidence rules, calculation assumptions |

---

## Contributors

Developed as part of the NTU ASEAN PEAK programme by [smharinee-coder](https://github.com/smharinee-coder).

No FPT approval of financial definitions, KPI formulas, ISMS compliance, or production readiness is implied by this repository.
