# FPT PMO Agent

A local PMO workspace that closes information gaps around Jira and consolidates evidence into versioned management reports for a synthetic IT services portfolio.

The prototype models the PMO's work when Jira lacks information needed for management reporting. It retrieves Jira, CSV and message evidence, identifies missing or unresolved information, routes requests to the appropriate owner or acting delegate, and consolidates evidence for reporting. The PMO retains approval authority. The application does not establish whether real Jira data is true or standardise organisation-wide KPIs.

The default backend and conversational assistant are deterministic. All Jira, Teams and Outlook interactions use packaged synthetic fixtures. No external service, Microsoft account, or AI model is required for the local demonstration.

---

## Version 18

This functional, synthetic-data proof of concept demonstrates a proposed enterprise architecture. The local demo uses a deterministic assistant. Live Microsoft inference and enterprise connectivity remain unverified.

[Current walkthrough and setup](docs/V18.md) · [Standalone demonstration](demo/FPT_PMO_Final_Prototype.html) · [Project Beta](docs/screenshots/v18-beta.png) · [Project Gamma](docs/screenshots/v18-gamma.png)

Use **Organisation Chart** and the header selector to inspect one authorised project. **Information register** combines requests, financial evidence, decisions and reporting. **Data Visualisation** includes charts and the audience-specific **Performance Statement**. Ask the assistant for quality records and supporting documents. **Issues** separates outstanding tickets from the risk register.

## Application preview

**Project overview with separate reported status, calculated health and PMO review**

![Portfolio overview](docs/screenshots/v18-after.png)

The remaining screenshots illustrate earlier versions of the workflows.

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
| **Simulated delivery** | A separate PMO send action follows approval; no message leaves the application |
| **Conflict resolution** | Competing eligible values (e.g. Jira vs Finance revenue) are held open until the PMO selects one with a documented reason |
| **Evidence fingerprinting** | Each workflow step records a SHA-256 snapshot of the source evidence; a changed snapshot blocks further progress and requires reassessment |
| **Versioned reports** | Reports follow draft → review → approve → release; each version is immutable; approval requires a complete, reviewed, current snapshot |
| **Three report types** | Margin (revenue, actual cost, profit, weighted margin), EVM (BAC, PV, EV, AC, SPI, CPI, EAC, VAC, hidden issues), Comprehensive (financial + qualitative context) |
| **Supplementary collection** | PMO can raise required or optional information items (effort variance, customer acceptance, recovery plans, custom topics) and collect evidence through the same request workflow |
| **Assistant and proposals** | Default local rules answer gap, metric and report questions; optional Work IQ interpretation returns bounded proposals, not decisions |
| **Screenshot inspection** | Synthetic PNG/JPEG inspection and optional Windows OCR return candidate text only, not accepted evidence |
| **Audit trail** | Every workflow step, request decision, reply, resolution and report event is recorded in SQLite with UTC timestamps and content digests |

---

## System architecture

The FastAPI backend retrieves evidence, validates proposed actions, manages human decisions and calculates reports. The assistant supports the PMO; it cannot approve requests or release reports.

```mermaid
flowchart TD
    PMO["PMO user"] --> UI["Web workspace and assistant"]
    UI <-->|"Local REST API"| API["FastAPI — dashboard.py"]

    subgraph Core["Python backend"]
        API --> Assistant["Local chat and proposal interpretation"]
        API --> Workflow["Evidence collection and workflow engine"]
        API --> Reporting["Report snapshots and calculations"]
        Workflow --> Data["Evidence retrieval and validation"]
        Reporting --> Data
    end

    Assistant -.->|"Optional proposal inference"| WorkIQ["Microsoft Work IQ REST<br/>Approval-gated · live unverified"]
    API -.->|"Synthetic image inspection"| OCR["Screenshot inspection<br/>Optional Windows OCR"]
    Data --> Fixtures[("Synthetic Jira, CSV, messages<br/>and routing fixtures")]
    Data <--> DB[("SQLite<br/>Evidence, requests, decisions and reports")]
    Workflow --> DB
    Reporting --> DB
    API --> Export["HTML / JSON report output"]
```

- **Assistant:** the default chat router is deterministic (`/api/action`). A separate interpretation endpoint (`/api/interpret`) returns validated proposals using local rules or optional Microsoft Work IQ. Proposals cannot themselves approve, send or release anything.
- **Workflow:** the Python state machine constrains actions, checks evidence fingerprints, resolves routing and records approval decisions. The deterministic `MockModel` selects allowed workflow actions; calculations are performed in Python.
- **Data:** fixtures simulate the source systems; SQLite stores evidence and decisions per reporting period. Jira records are not edited.
- **Boundaries:** the server binds to loopback, checks local request headers and rejects mismatched origins. Teams/Outlook delivery and report release are local simulations. The optional dashboard Work IQ provider requires signed administrator approval, isolated synthetic data, delegated Entra access and available capacity. It is not a deployed Copilot Studio agent.

The diagram describes the server-backed prototype. The separate standalone HTML demonstration simulates the backend in the browser and does not provide the same server-side enforcement.

---

## Workflow

### Downstream — information collection

The PMO can collect missing financial fields and additional information required for a report, including context that is not represented by a blank Jira field.

```mermaid
flowchart TD
    Start["Select project, period and information needs"] --> Inspect["Inspect Jira views and other available evidence"]
    Inspect --> Gap{"Information need unresolved?"}
    Gap -->|"No"| Ready[("Resolved evidence and source references")]
    Gap -->|"Yes"| Action{"Next action?"}

    Action -->|"Resolve financial conflict"| Choice["PMO selects source and records reason"]
    Choice --> Inspect
    Action -->|"Review existing context"| Accept{"PMO accepts evidence?"}
    Action -->|"Request missing evidence"| Route["Identify owner or authorised delegate<br/>Clarify uncertain ownership"]
    Route --> Draft["Draft request · bundle compatible items"]
    Draft --> Approve{"PMO approves this version?"}
    Approve -->|"Edit"| Draft
    Approve -->|"Decline"| Pending["Keep gap open · no delivery"]
    Approve -->|"Approve"| Send["PMO confirms simulated delivery"]
    Send --> Reply["Receive simulated response"]
    Reply --> Valid{"Response passes validation?"}
    Valid -->|"No"| Reply
    Valid -->|"Yes · financial"| Store["Record candidate evidence"]
    Valid -->|"Yes · supplementary"| Accept
    Accept -->|"Decline / clarify"| Draft
    Accept -->|"Accept"| Store
    Store --> Inspect
```

**Outcome:** evidence and source references are collected, with outstanding gaps and PMO decisions visible. Invalid responses leave requests awaiting valid replies. Valid financial replies enter revalidation; supplementary evidence requires explicit PMO acceptance, including candidates already found in local sources. Grouped financial clarification can be required before a conflict is eligible for resolution. Declined requests remain unsent unless the PMO chooses to redraft.

### Upstream — management reporting

Reporting uses the evidence collected downstream. PMOs can prepare an incomplete draft, but unresolved required information prevents approval and release.

```mermaid
flowchart TD
    Start["Select report type, scope and period"] --> Read[("Current evidence and accepted context")]
    Read --> Calc["Build snapshot and calculate metrics<br/>Margin, EVM or comprehensive"]
    Calc --> Draft[("Save immutable report draft")]
    Draft --> Review["PMO reviews figures, sources and commentary"]
    Review --> Gate{"Complete, current and reviewed?"}

    Gate -->|"Missing required evidence"| Collect["Return to downstream collection"]
    Collect --> Read
    Gate -->|"Stale or needs revision"| Read
    Gate -->|"Yes"| Approve{"PMO approves version?"}
    Approve -->|"Reject / edit"| Read
    Approve -->|"Approve"| Release["PMO confirms release · local simulation"]
    Release --> Outcome["Outcome · approved management report"]

    Draft -.->|"Download saved version"| Export["HTML / JSON export"]
```

**Outcome:** a versioned management report with calculations, source evidence, limitations and approval records. Portfolio totals are withheld when required inputs are unresolved. Approval requires a complete, current, reviewed version; release requires that version to be approved and still current. Evidence changes or commentary edits require a new draft. HTML/JSON export is independent of release and can include an unapproved draft.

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
| Image processing | Pillow 13.0; optional Windows OCR |
| Cryptography | cryptography 51.0 (signed Work IQ approval validation) |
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

### Standalone demonstration

To build the browser-only synthetic demo from the repository root:

```bash
python build_demo.py
```

Open `demo/FPT_PMO_Final_Prototype.html` in a browser. This simulates the backend and is distinct from the server-backed application.

### Environment variables

No environment variables are required for the standard demonstration. Optional integration settings:

| Variable | Purpose |
|---|---|
| `PMO_TENANT_ID` | Entra Directory (tenant) GUID |
| `PMO_CLIENT_ID` | Registered desktop application GUID |
| `PMO_TEST_USER_OID` | Isolated test user Object ID |
| `PMO_SYNTHETIC_ISOLATION` | Must be set to `confirmed` before any live call |
| `PMO_APPROVAL` | Path to signed administrator approval manifest for dashboard Work IQ proposals |
| `PMO_OCR` | Set to `windows` on a supported Windows system to opt into local OCR for synthetic screenshots |

See [`docs/MICROSOFT_COPILOT.md`](docs/MICROSOFT_COPILOT.md) for Work IQ pilot prerequisites. The dashboard provider additionally enforces signed approval in `app/provider.py`. Copilot Studio access or a Microsoft 365 Copilot licence alone does not establish these prerequisites.

---

## Usage example

This example walks through the November 2026 margin workflow end to end.

**1. Open the portfolio.** The dashboard starts at **4/6 fields resolved**. Alpha has confirmed cost from a CSV source; Beta is missing confirmed actual cost; Gamma has conflicting revenue between Jira and Finance.

**2. Identify the Beta gap.** Select Project Beta, open **Ask PMO Assistant**, and ask "What is missing for Project Beta?" The assistant reports a stale October cost and a missing confirmed November actual cost. It names the Cost Controller as the responsible owner.

**3. Collect Beta's cost.** Under **Information register**, draft the request. Review the recipient, field, and message body, then approve the specific version. Confirm **Simulate delivery**. When the reply arrives in the Inbox, select **Confirmed cost** (USD 68,000). The partial reply (USD 70,000 estimate) demonstrates why unconfirmed values are excluded. The portfolio moves to **5/6**.

**4. Resolve the Gamma conflict.** Select Gamma and repeat the outreach steps. After Finance confirmation arrives with a CSV attachment, both the Jira value (USD 110,000) and the Finance value (USD 120,000) remain visible. Select USD 120,000 and enter the documented reason (change order CO-17). The portfolio reaches **6/6**.

**5. Draft and approve the report.** Select **All projects → Information register**. Ask the assistant "Generate a November portfolio margin report". Open **Management Reports**, record review, and confirm approval. The figures are USD 300,000 revenue, USD 252,000 cost, and **16.00%** weighted margin. Download as HTML or JSON. Release is a local simulation.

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
│   ├── planner.py          # Constrained model interface and deterministic MockModel
│   ├── interpretation.py   # Bounded, validated read-only proposals
│   ├── provider.py         # Approval-gated Work IQ proposal provider
│   ├── screen.py           # Synthetic screenshot inspection and optional OCR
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
├── tests/                  # pytest suite; browser tests require Playwright
├── examples/               # Pre-generated sample reports; regenerate with examples/generate.py
├── docs/                   # Detailed setup, workflow and integration guides
├── build_demo.py           # Build self-contained browser demonstration
├── standalone.js           # Simulated browser-only backend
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

**Documented demo results** (from `docs/EVALUATION.md`):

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
| Microsoft Work IQ adapter | Optional REST adapter and approval-gated proposal provider; **live service unverified** |
| Copilot Studio integration | Not implemented as a deployed Copilot Studio agent |
| Enterprise authentication | Not implemented — single synthetic PMO identity in fixtures |
| Screenshot inspection | Synthetic image validation and optional Windows OCR; candidate text only |
| Document analysis | Structured CSV evidence supported; general PDF/document understanding not implemented |
| Production deployment | Not applicable — loopback only |

All financial figures, project names, identities, and org chart entries are synthetic. The default server demonstration does not connect to any Jira instance or send any message; workspace state is stored locally under `data/`. The separately enabled Work IQ provider is an external inference path subject to its own approval and isolation requirements. The SQLite audit log is not tamper-proof; it records decisions for demonstration purposes only.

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
