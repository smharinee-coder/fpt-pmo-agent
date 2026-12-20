# FPT PMO Workspace · Milestone 15

See the [v18 guide](V18.md) for current navigation, launch steps and screenshots. Earlier examples retain historical labels.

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

## Milestone 15 conversation walkthrough

Open **Ask PMO Assistant**. The navy bubble is your message. The pale response shows the provider and subject. A vertical rule marks a workspace event. The dashboard selection can differ from a question's scope. Look for **Follow-ups** above the transcript. Use **Return to scope** to work on an earlier card.

1. Ask **Show Beta's Q3 worklogs.** Expect [2,112 actual hours against 1,920 planned](screenshots/m15-summary.png).
2. Ask **How did you calculate that?** The [expanded calculation](screenshots/m15-details.png) shows 192 extra hours and 10%. Tab to any disclosure and press Enter or Space. Ask **Show supporting evidence** for monthly source identifiers.
3. Ask **Why?** The worklogs establish the variance. Its cause needs confirmation. Ask **Who should I ask?** to see the authorised delivery lead.
4. Ask **Draft a message.** This switches to the relevant selection if needed. It creates an optional clarification if the recommendation is new and prepares a [draft for review](screenshots/m15-request.png). Inspect routing and the full message. Edit, reject or approve. Approval alone leaves the message undelivered.
5. Confirm **Simulate delivery**, choose **Effort** in the synthetic inbox, then ask **Show the latest response**. The PMO must accept qualitative evidence. An instruction-like reply is excluded and the request stays open.
6. Choose **New conversation** to clear tab history while keeping business records. **Reset demo** starts a fresh run. The standalone file resets only its simulated session.

### Intent and data boundaries

The local planner classifies summary, details, calculation, meaning, sources, cause, owner, next action, availability, outstanding items, comparisons, draft, latest response and recap. For example, try **Compare with Alpha** or **Compare with the previous quarter**. A comparison shows each period's totals, with no duration adjustment. Recaps cover the current selection. Specify one subject per turn. Use the selectors when names or dates are unclear.

The full app posts the question alone to `/api/followup` with the task discriminator. The model adapter returns a validated intent. Standard questions still use the existing chat and interpretation routes. The offline build embeds the same intent patterns. Neither version runs an LLM by default. Optional Work IQ retains its separate gated interpretation path. The direct file has no OCR or Microsoft connection and uses simulated data, approvals and delivery.

`app/web/dialogue.js` tracks the selected origin, discussed scope, reporting period, topic, intent, references, pending requirement identifiers and relevant request or report context in tab session storage. Changes of selection clear the active pointer. Old messages remain snapshots. Follow-ups read fresh workspace and project views. Browser memory does not confer permissions. The Python controllers validate revisions, owner routing, decisions and release. The standalone simulation cannot enforce production security. Imported text is evidence only.

Run `.venv\Scripts\python.exe -m pytest -q tests\test_conversation.py` with Playwright and Chrome or Edge installed. Set `PMO_CHAT_CAPTURES=1` to regenerate the three screenshots.

### Milestone 15 file map

| Area | Files |
| --- | --- |
| Structured intent and HTTP endpoint | `app/planner.py`, `app/dashboard.py` |
| Conversation and display | `app/web/dialogue.js`, `app/web/assistant.js`, `app/web/app.js`, `app/web/index.html`, `app/web/app.css` |
| Review controls and custom requests | `app/web/collection.js`, `app/web/forms.js` |
| Standalone build and file list | `standalone.js`, `build_demo.py`, `demo/FPT_PMO_Final_Prototype.html`, `verify_final.py` |
| Browser journeys | `tests/test_conversation.py` |
| Guide and captures | `README.md`, `docs/WORKSPACE_UI.md`, `docs/screenshots/m15-summary.png`, `docs/screenshots/m15-details.png`, `docs/screenshots/m15-request.png` |

For a separate local preview in the existing environment, run this in Command Prompt when port 8015 is free. It uses its own demo folder and leaves the normal dashboard run untouched.

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
.venv\Scripts\python.exe -c "from app.dashboard import create_app,ROOT; import uvicorn; uvicorn.run(create_app(ROOT/'data'/'milestone15'),host='127.0.0.1',port=8015)"
```

Visit [the isolated preview](http://127.0.0.1:8015/). Optional Windows OCR needs the extra dependencies and `set PMO_OCR=windows` before launching.

## Milestone 14 review guide

The [previous overview](screenshots/m14-before.png) showed completeness and additional context. The [revised overview](screenshots/m14-after.png) separates reported and calculated health from PMO Review Status. Green can still mean follow-up is needed. A calculated Red result can have fully reviewed information.

- **Needs PMO review** covers outstanding evidence, requests, unverified inputs, supplementary decisions and current project reports awaiting review or approval. **No PMO review required** means no open item was found and inputs were verified. Portfolio decisions appear in PMO actions separately.
- A sent request stays unresolved. **Awaiting response** separates it from immediate decisions. An optional suggestion alone does not trigger review. Once the PMO creates a requirement, open collection work is tracked.
- Expand a financial action to distinguish missing evidence from an older source. The combined filter is **Missing / outdated**. Conflicting figures retain a separate category.
- Hover, focus or select an [information icon](screenshots/m14-help.png) for definitions. Escape dismisses it. [Request cards](screenshots/m14-request.png) show category, period and channel with the recipient on a separate line.
- Readiness is available in Information register and reports. Supplementary collection remains under Information register. In the full app use Tools & image for screenshots and Agent Connections and Diagnostics for provider selection.

## Navigate the workspace

The top bar selects All projects or an authorised project. Search filters the portfolio. The bell lists local workflow items for the selection. The period list comes from `/api/periods`. It includes January through November, four quarters and the year. November 2026 is the default. Q4 is quarter-to-date and 2026 is year-to-date, both through 30 November. A change of period loads that period's data and history.

Use the menu to collapse the sidebar or open it on mobile. Wide tables scroll horizontally within the page. Select a project name for its overview, then **Portfolio** to return. Read PM status separately from evidence readiness and calculated EVM status.

- **Project workspace** covers overview, ticket and quality filters, delivery dates, daily and weekly updates, worklogs, financial evidence, recorded risks, document metadata and the organisation chart. Inspect Gamma's delegation there. Document metadata alone cannot establish what a file says.
- **PMO operations** covers collection history, report versions, audit events and agent diagnostics. Information register and Information register share the selected financial workflow. Choose Supplementary for qualitative collection.
- **Ask PMO Assistant** opens alongside the workspace on desktop. Drag its left edge or focus the separator and use arrow keys. Expand for a larger view. On mobile close or minimise the panel to access the workspace. Reopening retains the conversation. The plus button starts a new conversation in the current selection, leaving saved business records intact.

## Presentation walkthrough

### November margin

1. Show the [portfolio overview](screenshots/m14-after.png), then open Information register → Margin to verify **4/6**. Select Beta. Open the assistant and choose **Identify missing information**. Inspect the stale cost evidence and recipient.
2. Draft the request. Edit if needed, approve the exact version, then separately confirm **Simulate delivery**. Choose **Partial reply** to show why the gap stays open. Choose **Confirmed cost** and inspect TEAMS-211. The portfolio now has **5/6**.
3. Select Gamma. Identify missing information, draft, approve and simulate delivery. Choose **Finance clarification** with CSV. Compare both alternatives. Select USD 120,000 and explain how MAIL-312 supports the change order. The PMO makes this decision.
4. Choose All projects and Information register. Show **6/6**, USD 300,000 revenue, USD 252,000 cost and **16.00%** weighted margin. Draft the report. Open Management Reports, record review and confirm final approval. Download HTML or JSON. Release is simulated.

### November earned value

Choose Information register → Earned Value Management. Start at **9/12**. Select Gamma and identify missing information. The [bundled request](screenshots/bundle.png) routes earned value and cumulative actual cost to gamma-deputy while the accountable lead is on leave. Approve and simulate delivery. Try the partial response, then the complete bundle. Compare the cost sources and record the justification for USD 520,000. Select Beta and request its missing earned value. Approve, simulate delivery and process the confirmation.

Return to All projects. The [EVM comparison](screenshots/evm.png) shows **12/12**, SPI **0.915** and CPI **0.908**. Expand BAC / PV / EV / AC for inputs. The chart's 1.0 lines indicate schedule and cost parity. Dot colours use the illustrative backend bands. Missing inputs withhold affected metrics. Beta's reported Green and calculated Red warrant review. The discrepancy does not establish intent. Draft, review and approve the EVM report.

### Beta Q3 management report

Select Q3 2026 and Beta, open Worklogs and Resources and choose **Explain effort variance** in the [assistant](screenshots/assistant.png). Planned effort was 1,920 hours and actual effort was 2,112 hours. The difference was +192 hours (+10%). The inspected records do not explain why.

Choose **Add as required**. Draft, approve and simulate delivery. Choose **Effort**. Inspect the [evidence for review](screenshots/review.png), sender and reference. Accept the information or request clarification or reject it with a reason. Acceptance preserves the original worklogs. Ask “Generate a comprehensive report”, open the draft, record review and approve the [management report](screenshots/management.png).

## Controls and data boundaries

- **Inspect current view** uses structured records and summaries. A conversation card identifies its interpreted scope. **Return to scope** restores a different project or period before actions. The browser retains conversation history in tab storage. Earlier cards can be condensed when newer decisions exist. Information register holds collection history.
- Recommendations stay optional until a PMO explicitly classifies them. **New requirement** accepts a title, description, purpose, evidence type, source categories, project, period and classification. Inspect available evidence and resolve owner ambiguity before outreach. Financial routing uses the authorised contact. There is no arbitrary recipient override. Owner choice is available where the backend supplies candidates.
- FastAPI assembles the selected workspace at `/api/workspace`. Project views use `/api/projects`, decisions use `/api/action` and supplementary collection uses `/api/requirements`. The browser uses the structured navigation descriptor and server records. SQLite stores decisions and snapshots. A stale revision requires renewed review. Refresh if another tab changes shared data.
- Editing request content requires fresh approval. Chat text cannot approve or send. Incomplete reports can be reviewed but cannot receive final approval. Compare current readiness with frozen report coverage. Select a version and audience before exporting. Generate another draft to incorporate subsequent evidence.
- **Local demonstration agent — deterministic** is the active provider. The intent router supports limited phrases. Use starters or clarify the scope when needed. Diagnostics show local configuration, available tools, recorded workflow events and session errors. Jira, Teams and Outlook are simulated. Milestone 12 adds [optional Windows OCR and a gated Work IQ path](AI_INTEGRATION.md). No Microsoft inference was verified. Enterprise deployment and production identity controls remain out of scope. Use fictional data only.

## Verification

Run from the project directory with Chrome or Edge installed. Playwright is optional for normal use. Browser tests skip if prerequisites are missing.

```bat
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe -m pytest -q --tb=short
set PMO_SCREENSHOTS=1
.venv\Scripts\python.exe -m pytest -q tests\test_browser.py
set PMO_SCREENSHOTS=
```

Browser tests use temporary databases and local ports. Captures go to `docs/screenshots`. The earlier margin and recovery tests now open the launcher, use scoped buttons and confirmation dialogs, follow Information register and Information register, and select competing values directly. They retain checks for invalid replies, blocked approval, revision edits, release, downloads, persistence and two reset cycles. Additional cases cover EVM, comprehensive reporting, scope changes and all fourteen navigation entries at 1440, 1280 and 390 pixels.
