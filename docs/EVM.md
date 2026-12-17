# Earned value management · Milestone 7

**Historical regression scenario.** For the active 9/12 demonstration follow [Milestone 8](AGENT_FEATURES.md). The 10/12 walkthrough and individual Gamma reply below describe the frozen static-owner case only. The calculation definitions still apply.

The November 2026 demonstration compares a synthetic PM status with cumulative earned value indicators. A difference prompts review. It cannot establish factual truth, predict project failure or prove misreporting. All thresholds are student assumptions without FPT approval.

## Run locally

From PowerShell in the repository, use the existing environment. For a fresh checkout first run `py -3.11 -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. The two browser tests also require installed Chrome or Edge and `.\.venv\Scripts\python.exe -m pip install playwright`.

```powershell
Set-Location "$env:USERPROFILE\Downloads\FPT PMO Agent"
.\.venv\Scripts\python.exe -m app.dashboard
```

Keep the server running on loopback. The browser still presents margin. Use a second PowerShell window for EVM. Start on a fresh run for the version numbers below. If needed, **Reset demo** in the dashboard archives the active local database and restarts **both** workflows. Refresh any open tab after API actions.

## Walkthrough

The helper submits one decision at a time and refreshes the shared revision. Inspect the draft before each approval. Run each block separately.

```powershell
$api = 'http://127.0.0.1:8000/api'
$s = Invoke-RestMethod "$api/state?report_type=evm&period=2026-11"
function Invoke-EvmStep([hashtable]$Command) {
    $Command.report_type = 'evm'
    $Command.period = '2026-11'
    $Command.revision = $s.revision
    $response = Invoke-RestMethod "$api/action" -Method Post -Headers @{'X-PMO'='local'} -ContentType 'application/json' -Body ($Command | ConvertTo-Json) -ErrorAction Stop
    return $response.data
}
$s.summary
$s = Invoke-EvmStep @{action='draft'; scope='P002'; field='earned_value'}
$s.requests
```

At 10/12, check Beta's recipient and version. The initial estimate and Gamma's October value are excluded. The October reply below also leaves readiness at 10/12.

```powershell
$s = Invoke-EvmStep @{action='approve'; scope='P002'; version=1}
$s = Invoke-EvmStep @{action='send'; scope='P002'; version=1}
$s = Invoke-EvmStep @{action='reply'; scope='P002'; ref='evm-wrong-month'}
$s.inbox
$s = Invoke-EvmStep @{action='reply'; scope='P002'; ref='evm-beta'}
$s.summary.resolved
$s = Invoke-EvmStep @{action='draft'; scope='P003'; field='earned_value'}
$s.requests
```

At 11/12, inspect Gamma's request. After the second confirmation, inspect the calculated status, chat answer and report before recording review.

```powershell
$s = Invoke-EvmStep @{action='approve'; scope='P003'; version=1}
$s = Invoke-EvmStep @{action='send'; scope='P003'; version=1}
$s = Invoke-EvmStep @{action='reply'; scope='P003'; ref='evm-gamma'}
$s.summary.totals
$s = Invoke-EvmStep @{action='chat'; text='Which projects have hidden issues or are behind schedule?'}
$s.chat
$s = Invoke-EvmStep @{action='report'; decision='draft'}
$preview = "$api/report/evm:portfolio/1?run=$($s.token)"
(Invoke-RestMethod "$preview&format=json").facts
```

After checking the sources and figures, record each human decision explicitly.

```powershell
$s = Invoke-EvmStep @{action='report'; decision='review'; version=1}
$s = Invoke-EvmStep @{action='report'; decision='approve'; version=1}
(Invoke-RestMethod "$preview&format=json").status
"$preview&format=html"
```

Open the printed URL for the approved HTML response. Optional simulated release uses decision `release` with the approved version. Ctrl+C stops the server.

## API contract

GET `/api/state` defaults to margin. GET `/api/state?report_type=evm` returns a separate view. Example initial response excerpt follows.

```json
{"report_type":"evm","period":"2026-11","summary":{"resolved":10,"required":12,"totals":null,"calculated_status":"Unknown","cutoff":"2026-11-30"}}
```

POST `/api/action` requires the local header shown above and the latest revision. A request example follows.

```json
{"report_type":"evm","period":"2026-11","revision":"<latest revision>","action":"draft","scope":"P002","field":"earned_value"}
```

Commands use unprefixed scope P001, P002, P003 or portfolio. Specify report_type on each EVM command. Responses contain data and navigation. Read data.required_fields, summary.projects, evidence, requests, available, inbox, audit, reports and chat. Reply ref selects a packaged fixture key. Source IDs in the history identify the actual evidence. A stale revision, wrong report reply key, unsupported month or disallowed transition returns 409. An invalid type fails schema validation. An excluded wrong-period reply returns updated state and keeps the request open.

GET `/api/report/evm:P002/1?run=<token>&format=json` reads Beta's first EVM version after a project draft. Use evm:portfolio for all projects. Margin retains P002 and portfolio. Optional audience is pmo or senior. The run token comes from state. Example final portfolio totals follow. Monetary and index values are decimal strings.

```json
{"budget_at_completion":"3100000.00","planned_value":"1550000.00","earned_value":"1418000.00","actual_cost_to_date":"1562000.00","spi":"0.915","cpi":"0.908","sv":"-132000.00","cv":"-144000.00","eac":"3414809.59","vac":"-314809.59","status":"Amber"}
```

## Data and calculations

BAC is the approved total budget. PV is the budgeted work planned through cutoff. EV is the budgeted work completed through cutoff. AC is the cost incurred through cutoff. All are USD. The cutoff is 30 November 2026. Monthly margin revenue and actual cost stay separate.

| Project | BAC | PV | EV evidence | AC | PM | Calculated after collection |
|---|---:|---:|---|---:|---|---|
| Alpha | 1,200,000 | 600,000 | 588,000 confirmed | 612,000 | Green | Green |
| Beta | 900,000 | 450,000 | 400,000 estimate, then 360,000 from TEAMS-411 | 430,000 | Green | Red |
| Gamma | 1,000,000 | 500,000 | 430,000 October, then 470,000 from TEAMS-412 | 520,000 | Amber | Amber |

Individual budgets and Alpha/Gamma PM colours are illustrative. Finance owns BAC. The existing project cost or delivery owner owns PV, EV and AC. TEAMS-409 uses an illustrative October amount of 340,000. Gamma's temporary separate confirmation comes from gamma-cost. PM colours come from fixtures/evm.json. The CSV adapter identifies each document value by file and cell.

- SPI = EV / PV. CPI = EV / AC. SV = EV − PV. CV = EV − AC.
- EAC = BAC / CPI, evaluated as BAC × AC / EV to avoid rounding CPI. This projects total cost if current cost efficiency continues. VAC = BAC − unrounded EAC.
- Decimal half-up rounds indices to three places and monetary results to two. Portfolio calculations start from sums of compatible validated amounts.
- In templates/evm.json the lower unrounded index determines Green at 0.95 or above, Amber from 0.85 to below 0.95 and Red below 0.85. Unresolved evidence, invalid amounts and undefined calculations give Unknown. Zero EV makes EAC undefined. Zero PV or AC prevents the corresponding index. Totals and approval wait for complete, calculable projects.
- Only PM Green paired with EVM Red flags a hidden issue. Beta's SPI 0.800 and CPI 0.837 warrant review. No cause is inferred.

## Implementation and limits

The first EVM view adds owners and evm_close.csv once to the shared SQLite database. Existing workflows without a report type default to margin. app/portfolio.py and app/workflow.py select by viewer, project, report type and period. Template fields filter evidence and owners before fingerprinting. Both workflows use the same planner, MockModel, controller, access checks and collection transitions. app/evm.py owns the arithmetic. app/reports.py stores typed snapshots and review events. app/report_output.py renders HTML and JSON. app/dashboard.py selects the API view. Chat recognises EVM, earned value, SPI, CPI, schedule and hidden issues. Explicit EVM questions in the margin chat return text while the browser remains on margin.

This is a single-process local demonstration. Sender identities, approvals and channels are simulated or locally recorded. The model interface remains interchangeable. There is no live Copilot or LLM inference. Only November is available. Stale evidence remains excluded with a missing gap. Dedicated stale gaps, delegation, bundled outreach, quarterly inputs and EVM frontend controls remain future work.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q -s tests\test_evm.py --tb=short
.\.venv\Scripts\python.exe -m pytest -q
```

Before edits, 102 passed in 12.23 seconds. The final suite passed 116 tests in 12.19 seconds with zero skips or failures. Isolated API tests exercised 10/12 → 11/12 → 12/12, restricted approvals, simulated release, export and reset. The same run reached 4/6 → 6/6 and 16.00% margin. Tests checked snapshot isolation in both directions and blocked release after a relevant evidence change.
