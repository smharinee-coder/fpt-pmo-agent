# Milestone 9 · Project data and reporting periods

This offline demonstration retrieves fictional Jira-style records, local financial evidence and a document register. It uses the existing deterministic MockModel and human approval gates. No external Jira or Microsoft system is connected.

## Start and demonstrate

From the existing Windows PowerShell environment run the following commands. For a new checkout first follow the Python 3.11 setup in README.

```powershell
Set-Location "$env:USERPROFILE\Downloads\FPT PMO Agent"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m app.dashboard
```

Leave the server running. In another PowerShell window try these requests.

```powershell
$api = 'http://127.0.0.1:8000/api'
(Invoke-RestMethod "$api/periods").periods
Invoke-RestMethod "$api/projects"
(Invoke-RestMethod "$api/projects/P001?period=2026-Q1").records
(Invoke-RestMethod "$api/projects/P002/worklogs?period=2026-Q3").summary
(Invoke-RestMethod "$api/projects/P002/documents?period=2026-Q4&field=customer_acceptance").availability
(Invoke-RestMethod "$api/projects/P003/tickets?period=2026-11").summary
```

1. Start with Alpha's Q1 overview. Show PM status, progress and the evidence cutoff.
2. Open Beta's Q3 worklogs. Compare 2,112 actual hours with 1,920 planned hours. The excess is 192 hours. The cause is unknown.
3. Check Beta's Q4 customer acceptance entry. Its absence describes the inspected sources. It does not establish customer rejection.
4. Show Gamma's November tickets. Both are open, one is blocked and one is overdue. Zero completed is a valid count.
5. In the [browser](http://127.0.0.1:8000/) ask “Prepare the Q1 portfolio margin report.” Review the resulting draft through the Q1 API below. For the November collection walkthrough see [Milestone 8](AGENT_FEATURES.md).

```powershell
$s = Invoke-RestMethod "$api/state?period=2026-Q1&report_type=margin"
$s.reports
$v = ($s.reports | Where-Object scope -eq portfolio | Select-Object -First 1).version
$r = Invoke-RestMethod "$api/report/portfolio/$($v)?period=2026-Q1&run=$($s.token)&format=json"
$r.facts.context
$r.facts.totals
```

A verified Q1 response excerpt follows.

```json
{"revenue":"510000.00","actual_cost":"383400.00","profit":"126600.00","margin_pct":"24.82"}
```

Ctrl+C stops the server. Reset demo rotates the run identifier across all periods, retaining old local files. Use synthetic data only.

## Calendar and isolation

The assessment date is 17 December 2026. The latest closed financial cutoff is 30 November 2026. app/periods.py validates the ID, label, start, nominal end, actual cutoff, closed flag and coverage together.

| ID | Covered dates | Interpretation |
|---|---|---|
| 2026-01 through 2026-11 | Selected calendar month | Closed month, November by default |
| 2026-Q1 | January–March | Closed quarter |
| 2026-Q2 | April–June | Closed quarter |
| 2026-Q3 | July–September | Closed quarter |
| 2026-Q4 | October–November | Quarter-to-date, nominal end 31 December |
| 2026-FY | January–November | Year-to-date, nominal end 31 December |

Only canonical IDs are accepted through the API. No December close exists. Approved to-date reports remain labelled through 30 November. JSON complete means the selected scope has calculable totals. period_closed reports whether its full calendar period has closed. A complete Q4 response therefore has complete true and period_closed false.

Each period has its own SQLite database under the same local run. November keeps its original file. Other periods open lazily. Each has its own workflow IDs, evidence records, revisions, request history, report versions, approval digests and chat. The viewer comes from the server fixture. Project access is checked before retrieval. Every action needs the revision of its selected period. The export run token identifies that period. A mismatched period and token are refused. Changing a November decision does not rewrite Q4 or year-to-date evidence. Each is a separate synthetic exercise seeded from the same sources. There is no automatic reconciliation between runs.

## Source files and views

- fixtures/portfolio.json supplies IDs, project names, currency, November Jira revenue and viewer permissions. fixtures/projects.json supplies fictional units, project managers, delivery manager IDs, contract types, dates, teams and release descriptions. See fixtures/org_chart.csv for the delivery managers. PM colours use fixtures/evm.json and are assumed constant across the demonstration.
- fixtures/monitoring.csv contains one monthly row per project. app/project_data.py expands it into reproducible Jira-style records, each identified by project, month and record suffix. These are synthetic templates. They do not represent an exhaustive issue history. Daily and weekly views contain one illustrative month-end entry of each type.
- GET /api/projects lists accessible projects. GET /api/projects/{project} returns an overview. GET /api/projects/{project}/{category} takes period, optional field and report_type (margin or evm). The response contains project, category, source, context, records, references, availability, notes and summary. Field projection supports existing keys, financial figure names and document identifiers. Arbitrary requirements are outside this interface.

| Category | Meaning |
|---|---|
| overview | Last monthly update, PM status, progress, project metadata, available views, document observations and financial gaps for the selected report |
| tickets | Tickets created in the period. Completed and open are disjoint. Overdue means open and due strictly before cutoff. Blocked is a subset of open. |
| milestones | Monthly delivery planned on day 24. Completion on day 23 or outstanding dependency. Delay is nonnegative calendar days through completion or cutoff. |
| daily, weekly | Authored health, commentary, blockers and next steps as reported |
| worklogs | Team hours. Actual minus planned. No unit conversion, cause attribution or estimated financial cost. |
| quality | Defect dates and reported test counts. Open defects are counted. Missing test counts remain null, including Gamma in January. |
| financial | Existing validated project figures, gaps, source checks, readiness and scoped report history |
| risks | Reported severity, owner, mitigation, deadline and current status. No predictive scoring. |
| documents | Register metadata for customer_acceptance, delivery_signoff, financial_reconciliation and recovery_plan. Available, absent_from_inspected_sources and not_yet_reviewed are distinct. content_parsed is false. Recovery plans are optional. |

## Financial derivation

app/financial_history.py reads fixtures/financial_history.csv for January through October. Each row represents one project and month in USD. References include the contributing months or the existing source cell. Historical monthly values below are illustrative.

| Project | Monthly revenue | Monthly cost | BAC | Monthly PV increment | Monthly EV increment |
|---|---:|---:|---:|---:|---:|
| Alpha | 70,000 | 53,600 | 1,200,000 | 54,000 | 53,000 |
| Beta | 45,000 | 33,000 Jan–Aug, 33,800 Sep, 64,200 Oct | 900,000 | 40,000 | 32,000 |
| Gamma | 55,000 | 41,200 | 1,000,000 | 45,000 | 43,000 |

The October Beta cost points to close.csv!E4. Gamma's October EV points to evm_close.csv!E12. PV and EV historical snapshots equal the listed increment times month number. Historical cumulative AC equals the running sum of the synthetic monthly costs. November has its own approved budget and evidence from the existing portfolio, close, EVM and reply fixtures. No worklog feeds these figures.

**Margin** uses exactly one row per covered month, with no quarterly rows added. Duplicate months and incompatible currencies are rejected. Missing coverage withholds affected inputs. Where November is included, each candidate is combined separately with the earlier monthly subtotal. Estimates remain estimates. Conflicting candidates require a PMO decision. Scoped confirmations name the full period label and cutoff. The existing engine divides combined profit by combined revenue.

**EVM** reads one cumulative snapshot per project at the exact cutoff. BAC is counted once. Missing cutoff values remain unresolved. Portfolio indices use combined inputs. Q3 uses September only, with BAC 3,100,000, PV 1,251,000, EV 1,152,000 and AC 1,151,000. SPI is 0.921 and CPI is 1.001. The November, Q4 and year-to-date EVM scenarios share the same cutoff assumptions and require independent validation.

| Margin scope | Revenue USD | Cost USD | Profit USD | Weighted margin |
|---|---:|---:|---:|---:|
| Q1 | 510,000 | 383,400 | 126,600 | 24.82% |
| November after collection | 300,000 | 252,000 | 48,000 | 16.00% |
| Q4 through November after collection | 470,000 | 411,000 | 59,000 | 12.55% |
| Year through November after collection | 2,000,000 | 1,562,000 | 438,000 | 21.90% |

## Requests, reports and chat

GET /api/state?period=2026-Q4&report_type=margin returns scoped readiness, outstanding fields, request versions, audit, reports and available simulated reply keys. POST /api/action needs X-PMO set to local, JSON content type and the current revision. Example body follows.

```json
{"period":"2026-Q4","report_type":"margin","revision":"<revision from Q4 state>","action":"draft","scope":"P002","field":"actual_cost"}
```

Use the returned data.revision after each command. Inspect the draft before approve and send with the exact version. Read available for keys such as 2026-Q4:beta. For Gamma margin select 2026-Q4:gamma and record the decision using 2026-Q4:MAIL-312. For EVM use report_type evm, the same period prefix and Gamma's bundled workflow. Reports use action report and separate draft, review, approve and release decisions. Use scope portfolio or the project ID. Exports use /api/report/{scope}/{version} with run, period and format. Prefix EVM export scopes with evm:.

Chat recognises limited English patterns. Try “Retrieve Q3 data for Project Alpha”, “Show Project Beta's worklogs”, “What information is missing for Project Beta in Q4?”, “Show overdue tickets for Project Gamma”, “Prepare the Q1 portfolio margin report” and “Show the latest EVM position”. A selected 2026 workspace provides the year. Explicit API selections take precedence over remembered chat context. Omit scope and period on follow-ups from the default workspace to reuse its chat_context. Unsupported periods and ambiguous projects prompt clarification. The November browser controls stay on November when a question targets another period. Use the selected period's API to review the resulting report.

These are local, single-process demonstrations with simulated identities and delivery. There is no general language understanding, enterprise authentication, OCR, document interpretation, live integration, cross-domain management report or forecasting service.

## Verification

Before editing, 138 tests passed in 13.51 seconds. The final regression run passed 159 in 23.25 seconds, with no failures or skips. The 21 added cases are in tests/test_periods.py, tests/test_views.py, tests/test_period_reports.py and tests/test_period_chat.py. The earlier November assertions remain unchanged.
