# PMO Information & Reporting Agent · v17

A functional, synthetic-data proof of concept for a proposed PMO Information & Reporting Agent architecture.

This student demonstration lets a PMO inspect project evidence, collect missing inputs, review conflicts and explore results before approving a formal report. All records and people are fictional. The default assistant is deterministic. No Microsoft account is required.

[Open the standalone source file](demo/FPT_PMO_Final_Prototype.html) · [Presentation](docs/FINAL_DEMO.md) · [Technical handover](docs/V17.md) · [Evidence rules](docs/EVIDENCE_REVIEW.md)

![Completed project margin comparison](docs/screenshots/v17-margins.png)

## Try it on Windows

For the browser-only demo download the HTML file and open the saved copy in Chrome or Edge. It works offline with simulated workflows and tab storage. It has no Python server, enterprise permissions, Microsoft login or OCR.

For the full application, install Python 3.11 with the Windows launcher. Extract `FPT-PMO-Prototype-v17.zip` into Downloads so the project directory is named `FPT PMO Agent`. From Command Prompt run

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m app.dashboard
```

Open [the local workspace](http://127.0.0.1:8000/). Stop with Ctrl+C. Use **Reset demo** and confirm for a fresh run. Keep the server on loopback. For another port use `set PMO_PORT=8017` before launch. For optional English Windows OCR install `requirements-ocr.txt` in the same environment and set `PMO_OCR=windows`. Use synthetic images only.

## Demonstrate the workflow

1. Open **Data Visualisation** and ask **Compare Alpha, Beta and Gamma's November margins**. Two unresolved inputs prevent a portfolio total.
2. Follow [the evidence walkthrough](docs/EVIDENCE_REVIEW.md). Approve simulated requests, check the replies and record the PMO decision. Compare 24%, 15% and 10% with the 16% weighted portfolio margin.
3. Ask **Visualise Beta's planned and actual working hours** and **Change the period to Q3**. Inspect source records. Download the exploratory HTML. Formal versions remain under **Report history** and **Financial Information**.
4. Try **Plot SPI against CPI**. The [technical guide](docs/V17.md) explains cutoffs, evidence and limitations. Completed November EVM gives SPI 0.915 and CPI 0.908.

## Implemented proof of concept

```mermaid
flowchart LR
  P[PMO in browser] --> I[Deterministic interpretation and chart planner]
  I -->|Validated proposals| C[FastAPI workflow controller]
  P -->|Explicit human decisions| C
  C --> B[Evidence checks, routing, financial calculations]
  B --> S[Synthetic Jira-like records and supplementary evidence]
  C --> M[Simulated Teams and Outlook]
  C --> D[(Local SQLite workflow, approvals and audit)]
  B --> V[Charts and formal versioned reports]
  V --> P
```

Python and FastAPI serve a local workspace. SQLite provides transactions, persistent evidence history and repeatable resets without a separate database service. The application validates inputs, drafts contextual requests, checks approval versions and delegates, and records human decisions. The deterministic recommendation engine can abstain. Local Windows OCR has been exercised on synthetic images where the optional dependencies are installed. Screenshots and messages are untrusted evidence.

The interchangeable model interface accepts a structured observation and returns a constrained proposal. The controller checks permissions, tools, evidence identifiers and formats. Values and authority come from application records. Optional Microsoft Work IQ adapter and authentication paths exist in code. They are unconfigured in this release and live inference remains unverified. See [provider boundaries](docs/AI_INTEGRATION.md).

## Proposed enterprise architecture

```mermaid
flowchart LR
  P[PMO and human approvers] --> A[Enterprise identity and permissions]
  A --> C[Authorised workflow controller]
  C <--> I[Approved Microsoft agent, Copilot or Work IQ interpretation]
  C --> B[Validated business rules and reporting services]
  B --> J[Authorised read-only Jira and evidence connectors]
  C -->|After approval| M[Enterprise messaging connectors]
  C --> D[(Managed database, audit and retention)]
  B --> V[Governed visualisation and report delivery]
  V --> P
```

This proposal requires approved hosting within FPT security boundaries, tenant permission review, role-based access, retention policies, monitoring and operational ownership. A managed database would support multi-user access, backup and recovery. No live enterprise integration, FPT ISMS certification, production readiness, productivity improvement or AI performance advantage is claimed.

## Test and package

Use Chrome or Edge and the same Python environment. Installation and fresh verification require package-index access. Running the installed default demo requires no external connection.

```bat
.venv\Scripts\python.exe -m pip install playwright==1.66.0
.venv\Scripts\python.exe -m pytest -q --tb=short
.venv\Scripts\python.exe -B build_demo.py
.venv\Scripts\python.exe -B verify_final.py build
.venv\Scripts\python.exe -B verify_final.py fresh
```

The allowlisted source archive is `FPT-PMO-Prototype-v17.zip`. The original Milestone 13 release is separate. The new archive is ignored by Git. Rebuild it locally or share it separately after review. See [handover](docs/HANDOVER.md), [financial periods](docs/PROJECT_DATA.md), [EVM](docs/EVM.md) and [management reporting](docs/COMPREHENSIVE_REPORTING.md).

## Suggested Git review

Review existing staged changes first. The following commands leave publishing as a separate decision.

```bat
git status --short
git diff --cached --stat
git add -p
git add app/charts.py app/web/charts.js tests/test_charts.py docs/V17.md docs/screenshots/v17-*.png
git diff --cached --check
git diff --cached --stat
git commit -m "Add evidence-backed PMO visualisations and document the v17 prototype"
```

Include the rebuilt standalone HTML in the review. Verify the intended remote and branch with `git remote -v` and `git branch --show-current`. Only after authorisation, use `git push -u origin HEAD` for the reviewed branch. Never include runtime data or approval manifests.
