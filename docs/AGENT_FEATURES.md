# Milestone 8 · Intelligent information collection

The synthetic November 2026 portfolio uses a fixed routing date of **17 December 2026**. All names, reporting lines, thresholds, leave arrangements and financial records are fictional student assumptions. FPT has not confirmed these rules.

## Start and verify

Use PowerShell from the repository. For a fresh installation use Python 3.11, then run `py -3.11 -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Browser tests require Chrome or Edge and `.\.venv\Scripts\python.exe -m pip install playwright`.

```powershell
Set-Location "$env:USERPROFILE\Downloads\FPT PMO Agent"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest -q -s tests\test_collection.py::test_active_demo
.\.venv\Scripts\python.exe -m app.dashboard
```

Open [the local dashboard](http://127.0.0.1:8000/). For an older workspace or a repeat demonstration, select **Reset demo** and confirm. This starts a fresh shared run with no approvals. Earlier databases stay on disk. The original browser view covers margin. Use a second PowerShell window for EVM. Close the server with Ctrl+C.

## Demonstrate collection in five steps

Use a fresh run for the version numbers below. Stop after each block to inspect the results. API actions advance the revision for both reports. Refresh the browser before switching back to margin.

**1. Inspect the evidence and proposed routes.** Beta's monthly actual cost has a confirmed October source and only an estimate for November. Margin starts at 4/6. EVM starts at 9/12. Gamma EV is stale, Gamma cumulative AC conflicts and Beta EV needs confirmation.

```powershell
$api = 'http://127.0.0.1:8000/api'
$margin = Invoke-RestMethod "$api/state"
$margin.summary.projects.P002.stale
$s = Invoke-RestMethod "$api/state?report_type=evm&period=2026-11"
function Invoke-CollectionStep([hashtable]$Command) {
    $Command.report_type = 'evm'
    $Command.period = '2026-11'
    $Command.revision = $s.revision
    $response = Invoke-RestMethod "$api/action" -Method Post -Headers @{'X-PMO'='local'} -ContentType 'application/json' -Body ($Command | ConvertTo-Json) -ErrorAction Stop
    return $response.data
}
$s.summary.projects.P003.routing.earned_value
$s.summary.projects.P003.proposed_requests
$s = Invoke-CollectionStep @{action='draft'; scope='P003'; field='earned_value'}
$s.requests | Format-List recipient,fields,item_count,body,version
```

**2. Inspect the two items and deputy before approving.** The first reply confirms only EV. Read the Inbox explanation. Neither field is inserted. The request remains sent and readiness stays at 9/12.

```powershell
$s = Invoke-CollectionStep @{action='approve'; scope='P003'; version=1}
$s = Invoke-CollectionStep @{action='send'; scope='P003'; version=1}
$s = Invoke-CollectionStep @{action='reply'; scope='P003'; version=1; ref='gamma-partial'}
$s.inbox | Format-List ref,text,outcome
$s.summary.resolved
```

**3. Receive the complete reply and inspect both AC values.** EV now counts and readiness reaches 10/12. The request is answered. AC requires a separate human decision.

```powershell
$s = Invoke-CollectionStep @{action='reply'; scope='P003'; version=1; ref='gamma-complete'}
$s.summary.resolved
$s.summary.projects.P003.references | ConvertTo-Json -Depth 5
```

**4. Select USD 520,000 with a documented reason.** The USD 455,000 alternative remains on file. Readiness reaches 11/12. Inspect the remaining Beta request.

```powershell
$s = Invoke-CollectionStep @{action='resolve'; scope='P003'; field='actual_cost_to_date'; ref='TEAMS-612#2'; text='The deputy confirms the USD 520,000 cumulative amount in evm_close.csv!E13.'}
$s.summary.resolved
$s = Invoke-CollectionStep @{action='draft'; scope='P002'; field='earned_value'}
$s.requests | Where-Object project -eq P002 | Format-List recipient,body,version
```

**5. Approve Beta's request and confirm EV.** The authorised November reply supplies USD 360,000. Check 12/12, the totals and the hidden issue.

```powershell
$s = Invoke-CollectionStep @{action='approve'; scope='P002'; version=1}
$s = Invoke-CollectionStep @{action='send'; scope='P002'; version=1}
$s = Invoke-CollectionStep @{action='reply'; scope='P002'; version=1; ref='evm-beta'}
$s.summary.resolved
$s.summary.totals
$s.summary.hidden_issues
$s = Invoke-CollectionStep @{action='report'; decision='draft'}
$preview = "$api/report/evm:portfolio/1?run=$($s.token)&format=json"
(Invoke-RestMethod $preview).facts
```

After reviewing the sources, send two separate commands with action `report`, version 1 and decisions `review` then `approve`. Optional release is simulated. For margin refresh the dashboard, follow [the browser script](DEMO.md) **without resetting**, and confirm 6/6 and 16.00%. The two report histories are independent.

## API contract

GET `/api/state` defaults to margin. GET `/api/state?report_type=evm` selects EVM. POST `/api/action` requires the local header and latest revision shown above. Example draft body follows.

```json
{"revision":"<latest revision>","report_type":"evm","period":"2026-11","scope":"P003","action":"draft","field":"actual_cost_to_date"}
```

Either Gamma gap selects the same group. The server chooses the fields and recipient. A successful action returns data and navigation. Example request excerpt follows.

```json
{"recipient":"gamma-deputy","fields":["earned_value","actual_cost_to_date"],"item_count":2,"version":1,"status":"draft"}
```

The compatibility field `field` is the first item. Read `summary.projects.P003.routing` for per-field accountable_owner, acting_contact, role, status, reason and assessment_date. Read `gaps` for unresolved causes, `field_status` for current collection status, `stale` for earlier references and `proposed_requests` for groups by contact. Inspect `requests`, `available`, `inbox`, `evidence`, `audit` and `reports`. A validation rejection can return HTTP 200 with an excluded Inbox outcome because the attempted reply was recorded. An unavailable fixture key or invalid transition returns 409. The raw reply and matched request ID and version remain available.

## Routing and authority

- fixtures/org_chart.csv uses pipe-separated project IDs. fixtures/routing.json specifies the assessment date, field precedence and escalation role. app/orgchart.py filters by project first. Finance owns revenue and BAC. A unique Cost Controller precedes a Delivery Lead for the remaining cost and delivery fields. Beta therefore routes to beta-cost despite having a Delivery Lead.
- Ambiguity at the highest occupied role stops the search for lower roles. Missing or ambiguous ownership requires one active project Delivery Manager. An unavailable owner can be covered by their named active, in-scope delegate, then their active, in-scope Delivery Manager. Otherwise the workflow pauses for PMO clarification. A correction to synthetic routing requires a fresh run.
- gamma-cost remains accountable during leave through 28 December inclusive. gamma-deputy is the authorised acting contact. app/storage.py stores the role decision separately from owners and access. Historical owner confirmations stay eligible. Acting authority is recorded for the exact accepted evidence payload, request and version. Delegation grants no project viewing permission.
- The chart is loaded at seed time. Static-owner fixtures still work. The workflow controller limits proposals to permitted tools. MockModel chooses deterministically. The optional model interface remains unchanged. No LLM, enterprise directory, Teams, Jira or Copilot service is called.

## Evidence and request safeguards

Only a prior record that would otherwise qualify makes a gap stale. A future period, wrong currency, unauthorised source or estimate cannot establish stale confirmation. Missing denotes no eligible confirmation. An estimate alone is shown as awaiting_confirmation in field_status. During delivery that status overlays the underlying gap. Conflicting eligible amounts require PMO selection. Resolved values alone count. Earlier amounts never enter the new period.

app/collection.py groups gaps within one workflow, project, month and contact. A write transaction checks every pending field. Edits clear approval and advance the version. The approval digest covers the exact fields, routing, body, recipient, version, channel and scope. Recipients and fields are server-selected. An unauthorised change blocks delivery. Reject and redraft when the scope needs correction. A sent request cannot be sent again.

TEAMS-611 is retained with a missing AC explanation. TEAMS-612 confirms EV and AC and explains that Jira logged effort without sufficient confirmed financial detail. Both explicit confirmations must pass sender, scope, channel, currency and request checks. The extractor uses constrained English sentences and rejects bundled attachments. Response text cannot invoke actions. A single transaction records acceptance, inserts TEAMS-612#1 and TEAMS-612#2, records acting authority and closes the request. Revalidation retains GAM-AC-455 and evm_close.csv!E13. No record wins by recency.

## Verification and boundaries

The pre-edit suite passed 116 tests in 11.93 seconds. The combined suite passed 138 in 13.81 seconds with zero failures and skips. The original portfolio assertion for Beta changed from missing to stale because close.csv!E4 qualifies. The original 10/12 test still exercises the earlier static-owner CSV and TEAMS-412 through a test fixture. That reply is unavailable in the active scenario. The new tests include an injected second-insert failure, scope and approval checks, revalidation and snapshot isolation in both directions.

Observed EVM totals were SPI 0.915, CPI 0.908, EAC USD 3,414,809.59 and VAC −USD 314,809.59, Amber. EAC assumes current cost efficiency continues. Beta's PM Green and EVM Red flag a discrepancy for review. This establishes no cause, misconduct or failure prediction.

This single-process loopback demonstration trusts synthetic identities. The local digest cannot protect against an administrator rewriting SQLite. Simulated reply keys select packaged examples. There is no enterprise authentication, autonomous delivery, general document understanding or independent verification of reported facts.
