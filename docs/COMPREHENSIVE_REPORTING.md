# Milestone 10 · Supplementary information and comprehensive reports

This synthetic backend adds project context to the existing financial assessments. The deterministic planner recognises a few English phrases. Python retrieves records, selects authorised contacts and calculates figures. The PMO reviews requests, decides whether to accept evidence and separately approves a report version. No message leaves the local application.

## Launch and reproduce

Use PowerShell with the environment described in README. The full suite includes the browser checks and requires Playwright and Chrome or Edge.

```powershell
Set-Location "$env:USERPROFILE\Downloads\FPT PMO Agent"
.\.venv\Scripts\python.exe -m pytest -q --tb=short
.\.venv\Scripts\python.exe -m pytest -q -s tests\test_management.py::test_beta_demo tests\test_supplementary.py::test_acceptance_q4 tests\test_supplementary.py::test_local_evidence
.\.venv\Scripts\python.exe -m app.dashboard
```

The targeted tests demonstrate the approval sequence, a custom customer acceptance title and two local answers without outreach. They use temporary databases. The last command starts [the dashboard](http://127.0.0.1:8000/). Stop with Ctrl+C. The November browser controls remain in place. Use the API for the new flows.

## Walkthrough · Beta Q3

For the example version numbers start with a fresh demonstration. If needed, **Reset demo** archives the active run across all periods. Use a second PowerShell window. Run the following blocks one at a time. Read the displayed evidence and make each decision yourself.

**1. Inspect, then create a mandatory requirement.** The worklogs show 1,920 planned and 2,112 actual hours. The arithmetic is 192 / 1,920 × 100 = 10%. Worklogs, daily reports and weekly reports do not establish a cause.

```powershell
$api = 'http://127.0.0.1:8000/api'
$period = '2026-Q3'
$project = 'P002'
function Get-ContextView {
    Invoke-RestMethod "$api/requirements?project=$project&period=$period"
}
function Invoke-ContextStep([hashtable]$Body) {
    $Body.project = $project
    $Body.period = $period
    $Body.revision = $s.revision
    Invoke-RestMethod "$api/requirements" -Method Post -Headers @{'X-PMO'='local'} -ContentType 'application/json' -Body ($Body | ConvertTo-Json -Depth 10) -ErrorAction Stop
}
function Invoke-ManagementStep([string]$Decision, [int]$Version) {
    $state = Invoke-RestMethod "$api/state?report_type=comprehensive&period=$period"
    $body = @{revision=$state.revision; action='report'; report_type='comprehensive'; period=$period; scope=$project; decision=$Decision; version=$Version}
    $result = Invoke-RestMethod "$api/action" -Method Post -Headers @{'X-PMO'='local'} -ContentType 'application/json' -Body ($body | ConvertTo-Json) -ErrorAction Stop
    return $result.data
}
$s = Get-ContextView
$s.recommendations
$s = Invoke-ContextStep @{action='create'; topic='effort'; classification='required'; title='Explain why Project Beta exceeded its planned effort by 192 hours in Q3.'}
$id = $s.requirements[-1].id
$s.requirements[-1].finding
$m = Invoke-ManagementStep draft 1
$m.reports
```

The first comprehensive draft is incomplete. The financial denominators stay at 6/6 and 12/12 for this Q3 portfolio. The required supplementary count for Beta is 0/1.

**2. Inspect the draft before approval.** Refresh after a report decision because actions in the same period share a revision.

```powershell
$s = Get-ContextView
$s = Invoke-ContextStep @{action='draft'; ids=@($id)}
$request = $s.requests[-1]
$request | Format-List recipient,body,version,fields
```

**3. Simulate delivery and inspect the reply.** The synthetic lead attributes the excess to repeat integration testing and handover work. This is an account from a source. Its factual cause has not been independently verified.

```powershell
$s = Invoke-ContextStep @{action='approve'; request_id=$request.id; version=$request.version}
$s = Invoke-ContextStep @{action='send'; request_id=$request.id; version=$request.version}
$s = Invoke-ContextStep @{action='reply'; request_id=$request.id; version=$request.version; fixture='effort'}
$s.responses[-1] | ConvertTo-Json -Depth 10
$s.requirements[-1].evidence
$s.readiness
```

**4. Accept the evidence and review a fresh draft.** Only accept if the explanation satisfies the reporting objective.

```powershell
$s = Invoke-ContextStep @{action='accept'; ids=@($id); text='Include as attributed context.'}
$m = Invoke-ManagementStep draft 2
$report = "$api/report/comprehensive:$project/2?period=$period&run=$($m.token)"
(Invoke-RestMethod "$report&format=json").facts
"$report&format=html"
```

Open the printed URL. Check the accepted source, PMO decision, outstanding optional recommendation, financial totals and limitations.

**5. Review and approve the exact version.**

```powershell
$m = Invoke-ManagementStep review 2
$m = Invoke-ManagementStep approve 2
$m.reports
(Invoke-RestMethod "$report&format=json").status
```

The test_beta_demo regression additionally creates an intermediate draft before evidence acceptance to confirm the proposed explanation is excluded. Its approved version is therefore v3. A stale version remains readable. A fresh draft and review are required after a relevant change.

## More demonstrations

**Beta Q4 · user-defined title.** Continue in the second window. The text classifier recognises customer sign-off. The register entry is absent from inspected sources. This cannot establish dissatisfaction, rejection or absence elsewhere.

```powershell
$period = '2026-Q4'
$s = Get-ContextView
$s = Invoke-ContextStep @{action='create'; title='Obtain a customer sign-off reference for the Q4 handover'; reason='Document the reporting cutoff'; classification='required'}
$id = $s.requirements[-1].id
$s = Invoke-ContextStep @{action='draft'; ids=@($id)}
$request = $s.requests[-1]
$request.body
```

After review repeat step 3 using fixture **acceptance**. The fictional reference is SYN-ACCEPT-BETA-2026-Q4-1130. Use step 4's accept command only after inspecting it. This resolves the contextual requirement. The Q4 financial gaps remain separate. Q4 is quarter-to-date through 30 November 2026.

**Alpha Q3 · avoid outreach.**

```powershell
$period = '2026-Q3'
$project = 'P001'
$s = Get-ContextView
$s = Invoke-ContextStep @{action='create'; topic='actual_hours'; classification='required'}
$s.requirements[-1] | Format-List status,source,evidence
$s.requests.Count
```

The recorded total is 2,400 hours. The candidate awaits PMO acceptance and no request is created. The acceptance topic for Alpha likewise presents available references. Only metadata was read.

**Gamma November · recovery context.** GET /api/requirements?project=P003&period=2026-11 shows a recommendation linked to an outstanding milestone six days overdue and an open reported risk. A recovery plan register entry is unreviewed. Its current suitability remains unknown. Only the PMO may make the recommendation mandatory. The accountable Delivery Lead is on leave and gamma-deputy is the acting contact.

## API and storage

GET /api/requirements requires project and accepts period, defaulting to 2026-11. The typed workspace includes requirements, recommendations, readiness, requests, responses and audit. All POST /api/requirements commands require project, period, current revision and X-PMO set to local. The server supplies viewer identity. A stale revision or invalid transition returns 409. Missing project access returns 403. Inspect responses even after HTTP 200 because an excluded message is retained for audit.

| Action | Additional fields and effect |
|---|---|
| create | topic effort, acceptance, recovery, actual_hours or custom. Supply a title for custom. Optional description, reason, purpose, categories, kind, unit and classification. Defaults to optional. |
| question, dismiss | topic and optional text. Record the PMO decision about an unadopted recommendation. |
| classify | ids and classification required or optional. An earlier report stays frozen. |
| assign | ids and text containing the listed candidate ID. Use only after clarifying that the custom question belongs to the delivery role. |
| draft | ids from one project, period, purpose and acting recipient. Each becomes an item in a single request. |
| edit, approve, reject, send | request_id and version. Edit requires text and invalidates approval. Only send simulates delivery. |
| reply | request_id, version and either fixture or response. |
| accept, decline, clarify | ids. A rejection or clarification requires text. Decline rejects evidence. Reject applies to an outbound request. Clarification requires a fresh draft, approval and simulated delivery. |

For explicit synthetic responses supply a response object in place of fixture. Substitute actual IDs from the current request. The original is retained with its validation outcome. Each answer key must match a requested ID.

```json
{
  "request_id": 1, "version": 1, "project": "P002", "period": "2026-Q3",
  "sender": "beta-lead", "ref": "LOCAL-DEMO-17",
  "answers": {
    "<requirement ID>": {"kind":"text","value":"The fictional delivery lead reports extra testing during handover."}
  }
}
```

Allowed answers are text, reference or number. Numeric values use a finite decimal string with the exact requested unit. References are local identifiers. Combined answers pass or fail as a unit before PMO review. Single-item fixtures are effort, ambiguous, wrong-period, wrong-project, wrong-sender, adversarial and acceptance. The simulator attaches the selected fixture to the submitted request ID and version. It never creates a response on its own.

app/requirements.py defines typed contracts and performs bounded searches through app/project_data.py. app/supplementary.py records decisions using SQLite requirements, recommendation_decisions and activity alongside the shared workflows, requests, replies and steps. IDs distinguish supplementary items from financial fields. app/collection.py shares request creation, version checks, approval digest and delivery transitions. The configured Delivery Lead handles the fictional scenarios. The chart's scope, escalation and delegation rules apply. Unknown questions pause for clarification. The model cannot choose arbitrary recipients.

## Comprehensive reports

GET /api/state?report_type=comprehensive&period=2026-Q3 exposes independent margin, EVM and per-project supplementary counts. POST /api/action with report_type comprehensive and action report supports the existing draft, edit, review, approve, reject and release decisions. Scope is a project ID or portfolio. Use /api/report/comprehensive:portfolio/1 with run, period, format html or json and audience pmo or senior. Release is local simulation only.

templates/comprehensive.json defines comprehensive_v1. Each project needs overview, milestones, tickets, effort, calculable margin and calculable EVM plus every required contextual item. Quality, reported risks and optional context are disclosed without automatically blocking approval. The overall count measures section checks and required contextual items. Financial readiness counts continue to measure individual fields. Requirements apply to the project and to portfolio reports containing that project in the selected period.

app/management.py reuses the existing financial snapshots, summed inputs and decimal calculations. It includes coverage, gaps, reported health, calculated indicators, source references, attributed accepted evidence and optional recommendations. The reports service preserves version bodies, digests, history and approval restrictions. Q4 and the year retain the cutoff and period-to-date labels.

## Limits and verification

The mock router supports “Explain the Q3 effort variance for Project Beta”, “Find Project Beta's Q4 customer acceptance confirmation”, “Add customer acceptance confirmation as a report requirement”, “Show my outstanding information requirements”, “Generate a comprehensive Project Alpha Q3 report” and “Prepare the Q4 portfolio management report”. Use a selected project for follow-ups. The API also accepts “Add requirement: …” with a selected project. Other free-form questions may need clarification.

The simulator trusts fictional identities. It checks a narrow grammar, source authority and completeness. It cannot authenticate real senders, establish truth, interpret document contents or reliably understand unrestricted language. Text screening is heuristic. Source data is never executed. A PMO can review and approve locally. SQLite files are accessible to a local administrator. No external delivery, independent risk scoring or live model is enabled.

Baseline verification passed 159 tests in 24.75 seconds. The full run passed 171 in 31.82 seconds with no failures or skips. New tests cover local evidence, recommendations, routing, atomic replies, stale and adversarial responses, clarification, source attribution, project and portfolio snapshots, scoped approval, HTML and JSON exports, and bounded chat.
