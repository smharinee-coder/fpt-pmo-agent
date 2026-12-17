# FPT PMO Workspace · Milestone 11

## Launch and reset

In Windows Command Prompt, open the project folder. For a fresh checkout with Python 3.11, create the environment once.

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

For each demonstration run the following commands.

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
.venv\Scripts\python.exe -m app.dashboard
```

Open [the workspace](http://127.0.0.1:8000/) in Chrome or Edge. Stop with Ctrl+C. Keep the service on loopback. Choose **Reset demo** in the navigation and confirm before a rehearsal. This starts a fresh shared run across all periods and archives the previous local database. No manual database edits are needed. Use one tab for the presentation.

## Navigate the workspace

The top bar selects All projects or an authorised project. Search filters the portfolio. The bell lists local workflow items for the selection. The period list comes from `/api/periods`. It includes January through November, four quarters and the year. November 2026 is the default. Q4 is quarter-to-date and 2026 is year-to-date, both through 30 November. A change of period loads that period's data and history.

Use the menu to collapse the sidebar or open it on mobile. Wide tables scroll horizontally within the page. Select a project name for its overview, then **Portfolio** to return. Read PM status separately from evidence readiness and calculated EVM status.

- **Project workspace** covers overview, ticket and quality filters, delivery dates, daily and weekly updates, worklogs, financial evidence, recorded risks, document metadata and the organisation chart. Inspect Gamma's delegation there. Document metadata alone cannot establish what a file says.
- **PMO operations** covers collection history, report versions, audit events and agent diagnostics. Financial Information and Information Requests share the selected financial workflow. Choose Supplementary for qualitative collection.
- **Ask PMO Assistant** opens alongside the workspace on desktop. Drag its left edge or focus the separator and use arrow keys. Expand for a larger view. On mobile close or minimise the panel to access the workspace. Reopening retains the conversation. The plus button starts a new conversation in the current selection, leaving saved business records intact.

## Presentation walkthrough

### November margin

1. Show the [portfolio overview](screenshots/overview.png) at **4/6**. Select Beta. Open the assistant and choose **Identify missing information**. Inspect the stale cost evidence and recipient.
2. Draft the request. Edit if needed, approve the exact version, then separately confirm **Simulate delivery**. Choose **Partial reply** to show why the gap stays open. Choose **Confirmed cost** and inspect TEAMS-211. The portfolio now has **5/6**.
3. Select Gamma. Identify missing information, draft, approve and simulate delivery. Choose **Finance clarification** with CSV. Compare both alternatives. Select USD 120,000 and explain how MAIL-312 supports the change order. The PMO makes this decision.
4. Choose All projects and Financial Information. Show **6/6**, USD 300,000 revenue, USD 252,000 cost and **16.00%** weighted margin. Draft the report. Open Management Reports, record review and confirm final approval. Download HTML or JSON. Release is simulated.

### November earned value

Choose Financial Information → Earned Value Management. Start at **9/12**. Select Gamma and identify missing information. The [bundled request](screenshots/bundle.png) routes earned value and cumulative actual cost to gamma-deputy while the accountable lead is on leave. Approve and simulate delivery. Try the partial response, then the complete bundle. Compare the cost sources and record the justification for USD 520,000. Select Beta and request its missing earned value. Approve, simulate delivery and process the confirmation.

Return to All projects. The [EVM comparison](screenshots/evm.png) shows **12/12**, SPI **0.915** and CPI **0.908**. Expand BAC / PV / EV / AC for inputs. The chart's 1.0 lines indicate schedule and cost parity. Dot colours use the illustrative backend bands. Missing inputs withhold affected metrics. Beta's reported Green and calculated Red warrant review. The discrepancy does not establish intent. Draft, review and approve the EVM report.

### Beta Q3 management report

Select Q3 2026 and Beta, open Worklogs and Resources and choose **Explain effort variance** in the [assistant](screenshots/assistant.png). Planned effort was 1,920 hours and actual effort was 2,112 hours. The difference was +192 hours (+10%). The inspected records do not explain why.

Choose **Add as required**. Draft, approve and simulate delivery. Choose **Effort**. Inspect the [evidence for review](screenshots/review.png), sender and reference. Accept the information or request clarification or reject it with a reason. Acceptance preserves the original worklogs. Ask “Generate a comprehensive report”, open the draft, record review and approve the [management report](screenshots/management.png).

## Controls and data boundaries

- **Inspect current view** uses structured records and summaries. A conversation card identifies its interpreted scope. **Return to scope** restores a different project or period before actions. The browser retains conversation history in tab storage. Earlier cards can be condensed when newer decisions exist. Information Requests holds collection history.
- Recommendations stay optional until a PMO explicitly classifies them. **New requirement** accepts a title, description, purpose, evidence type, source categories, project, period and classification. Inspect available evidence and resolve owner ambiguity before outreach. Financial routing uses the authorised contact. There is no arbitrary recipient override. Owner choice is available where the backend supplies candidates.
- FastAPI assembles the selected workspace at `/api/workspace`. Project views use `/api/projects`, decisions use `/api/action` and supplementary collection uses `/api/requirements`. The browser uses the structured navigation descriptor and server records. SQLite stores decisions and snapshots. A stale revision requires renewed review. Refresh if another tab changes shared data.
- Editing request content requires fresh approval. Chat text cannot approve or send. Incomplete reports can be reviewed but cannot receive final approval. Compare current readiness with frozen report coverage. Select a version and audience before exporting. Generate another draft to incorporate subsequent evidence.
- **Local demonstration agent — deterministic** is the active provider. The intent router supports limited phrases. Use starters or clarify the scope when needed. Diagnostics show local configuration, available tools, recorded workflow events and session errors. Jira, Teams and Outlook are simulated. The separate preliminary Microsoft Copilot adapter has no configured or verified live connection here. There are no external model calls, screen interpretation, OCR, enterprise identity controls or production deployment. Use fictional data only.

## Verification

Run from the project directory with Chrome or Edge installed. Playwright is optional for normal use. Browser tests skip if prerequisites are missing.

```bat
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe -m pytest -q --tb=short
set PMO_SCREENSHOTS=1
.venv\Scripts\python.exe -m pytest -q tests\test_browser.py
set PMO_SCREENSHOTS=
```

Browser tests use temporary databases and local ports. Captures go to `docs/screenshots`. The earlier margin and recovery tests now open the launcher, use scoped buttons and confirmation dialogs, follow Information Requests and Financial Information, and select competing values directly. They retain checks for invalid replies, blocked approval, revision edits, release, downloads, persistence and two reset cycles. Additional cases cover EVM, comprehensive reporting, scope changes and all fourteen navigation entries at 1440, 1280 and 390 pixels.
