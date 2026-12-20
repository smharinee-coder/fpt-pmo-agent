# Technical handover · final student prototype

See the [v18 guide](V18.md) for current navigation, launch steps and screenshots. Earlier examples retain historical labels.

For version 17, start with [the visualisation handover](V17.md). Data Visualisation replaces the primary report entry. Open Report history for formal versions. Earlier release results below describe their original builds.

## Which copy to use

Send `demo/FPT_PMO_Final_Prototype.html` for a browser-only walkthrough. Download the file before opening it in Chrome or Edge. A mail attachment preview may disable JavaScript. The gold notice identifies the simulation. The source archive `FPT-PMO-Prototype-v18.zip` contains the full implementation and this HTML. Extract it to a writable folder. Use the full application for authoritative results, evidence validation, SQLite persistence and OCR.

## Windows setup

Use Python 3.11 with the Windows launcher. In Command Prompt, open the extracted **FPT PMO Agent** folder containing README.md. Change the first line if using a different location. Installation needs an approved package index or cached wheels.

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
set PMO_PORT=8013
.venv\Scripts\python.exe -m app.dashboard
```

Open [127.0.0.1 on port 8013](http://127.0.0.1:8013/). The default is 8000 if PMO_PORT is unset. Use a free port and keep the listener on loopback. Leave the terminal open. Stop with Ctrl+C. For subsequent runs use only the last two lines. No Node build, database server, credentials or Microsoft licence is needed for offline use.

Optional local English OCR requires Windows, the English OCR language feature and permitted Windows Runtime bindings. With the server stopped, run the following in the same folder.

```bat
.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt
set PMO_OCR=windows
set PMO_PORT=8013
.venv\Scripts\python.exe -m app.dashboard
```

Check Agent Connections and Diagnostics. Clear the OCR setting with `set PMO_OCR=` and restart to disable it. Never disable system protection to load an optional library. Use fictional data exclusively.

## Operation and recovery

- Select **Reset demo** in the sidebar and confirm. Expect November 2026 and All projects. Open Information register for margin 4/6 and EVM 9/12. Reset starts a fresh run across all periods. Old Python databases remain under data/dashboard. CLI histories are separate. No database editing is needed.
- Use one presenting tab. A refresh reads current backend records. If another tab changes a record, reload and review its current version before deciding. **New conversation** clears the visible conversation while preserving business records. Reload returns provider selection to local mode.
- On a phone, close the assistant before navigating, use the menu and scroll wide tables horizontally. Check selected project, period, report type and version when an expected action is absent.
- The single file keeps state in sessionStorage for that tab, with an in-memory fallback when unavailable. Reset clears the simulated run. Close the tab to discard its ordinary session. Refresh persistence depends on browser storage policy and capacity. Browser storage, downloads and archived databases are local. They must contain only synthetic information.

## Architecture and ownership

This is a modular monolith. One Uvicorn process serves the static HTML, CSS and JavaScript and the FastAPI routes. The source of truth is Python and SQLite. The HTML simulation is separately built.

| Responsibility | Implementation and boundary |
| --- | --- |
| UI | app/web/index.html and app.css define the shell. base.js and app.js handle shared state, selectors, safe text rendering and dispatch. views.js, finance.js, collection.js, forms.js and assistant.js render records, cards and decision dialogs. |
| HTTP and persistence | app/dashboard.py owns /api/workspace, /api/projects, /api/periods, /api/action, /api/requirements, /api/report, /api/interpret and /api/screen. app/storage.py defines tables. Initialisation seeds SQLite from fixtures on first use. The active run and period select the database. Revision checks guard state changes. |
| Workflow | app/workflow.py and portfolio.py orchestrate bounded steps, observations and project access. Pydantic validates action, evidence, requirement and report schemas. Collection, routing and qualitative review live in collection.py, orgchart.py, requirements.py and supplementary.py. |
| Project data | project_data.py, financial_history.py and periods.py expose ten category views across 16 contexts. Scope uses synthetic project IDs, a server-selected viewer, reporting period and cutoff. Each reference links to a synthetic source. Read-only project records stay separate from supplementary evidence. |
| Finance | margin.py uses summed profit divided by summed revenue. evm.py uses cumulative inputs, Decimal arithmetic, unrounded ratios and half-up display rounding. SPI is EV/PV, CPI is EV/AC, EAC is BAC × AC/EV, VAC is BAC minus unrounded EAC. The template defines illustrative status bands. Unresolved inputs withhold affected metrics. |
| Reports | reports.py, management.py and report_output.py manage snapshots, audience, version, digest, commentary, decisions and HTML/JSON. Historical versions retain their original evidence. Generate a fresh draft to include later changes. |
| Assistant | planner.py defines Model, MockModel and StructuredAdapter. The local router and interpretation.py apply deterministic rules. provider.py, copilot.py and workiq.py implement the gated Work IQ route. The provider can suggest bounded reads, source-linked candidates and draft wording. Its tools cannot approve, send, release or overwrite original records. |
| Images | screen.py validates single PNG/JPEG files, re-encodes pixels and optionally invokes Windows OCR locally. Numeric lines remain candidates. No cloud vision or automatic posting. |
| Simulation | build_demo.py seeds a temporary workspace and exports views, templates, delegated recipients, fixture messages and candidate mappings. standalone.js applies local transitions to a copy and commits after validation. Integer cents and BigInt ratios avoid binary rounding of official display values. Exports use browser Blob URLs. |

### Data and trust boundaries

The project/period pair scopes retrieval. Requests carry a workflow, field list, original recipient, acting contact, version, message, state and approval record. Editing clears the previous approval. An approved request still requires a separate simulated send. A reply must match its route, period and requested fields. Incomplete financial bundles leave the whole input set unchanged. Conflicts require explicit selection of a source and a recorded reason. Qualitative candidates require PMO acceptance. Required gaps prevent final approval. Audit records preserve references and decisions.

The controls demonstrate process logic with a single fictional PMO. There is no production identity service. Jira-like records, Teams and Outlook delivery and report distribution are simulated. The file edition uses guided prompts, exported synthetic validation cases, simplified owner selection and simplified report layouts. It cannot enforce security against a person editing local JavaScript. Use the Python application for unrestricted project-filter combinations, the complete workflow and authoritative audit, snapshot and source rules.

### Future enterprise work

Work IQ is prepared and unverified. Follow [the administrator checklist](AI_INTEGRATION.md). Independently confirm synthetic tenant isolation, approved identity, delegated permission, credits, signed approval and allowable objectives before live inference. Do not ship any permit or signing material. Real connectors would require separate data-owner agreements, least-privilege identity, data classification, DLP, retention, environment isolation, reviewable logging, operational monitoring, incident procedures, accessibility testing and security review. Finance and delivery owners must ratify definitions, cutoffs, delegated authority and thresholds. No FPT ISMS compliance or production suitability has been established.

## Test and rebuild

Use Chrome or Edge installed on the machine. Playwright is a test-only dependency. The full suite includes served browser checks, direct-file checks and Python comparison runs. Tests use temporary databases. Genuine OCR runs only when enabled and available.

```bat
.venv\Scripts\python.exe -m pip install playwright==1.66.0
.venv\Scripts\python.exe -B -m app.evaluate_ai
.venv\Scripts\python.exe -B build_demo.py
.venv\Scripts\python.exe -m pytest -q tests\test_standalone.py tests\test_parity.py
.venv\Scripts\python.exe -m pytest -q --tb=short
.venv\Scripts\python.exe -B verify_final.py build
.venv\Scripts\python.exe -B verify_final.py
.venv\Scripts\python.exe -B verify_final.py fresh
```

The HTML builder reads local files and fresh fixture databases only. It inlines the existing ordered frontend, CSS, mark, exported dataset, templates and simulation into demo/FPT_PMO_Final_Prototype.html. Regenerate it after changing fixtures or frontend code. The ZIP verifier uses an explicit relative file allowlist, scans patterns, checks CRC and compares every archived byte with the source. It prints SHA-256. The fresh option extracts the ZIP, creates a new venv, installs core requirements, launches the dashboard on an available loopback port, checks a draft and reset, then installs browser and optional Windows OCR dependencies and runs pytest. It does not alter the Milestone 6 archive. Run build first when working from an extracted folder without an adjacent ZIP.

See [final evaluation](FINAL_EVALUATION.md) and [presenter guide](FINAL_DEMO.md).
