> **Milestone 12 update** — Follow [the signed approval requirements](AI_INTEGRATION.md) before any live pilot. These historical notes alone no longer enable CLI sign-in. The desktop CLI additionally requires the approved objective `desktop-pilot`.

# Future Microsoft Copilot integration

**Offline-tested with simulated responses only. The live service has not been validated.** This optional adapter is outside the standalone demonstration. No tenant access, Microsoft sign-in, credit allocation or API permissions are required for the prototype. Do not use the following instructions during the presentation. Any potential future deployment needs its own approvals and verification.

## Milestone 2B | Microsoft Copilot via Work IQ REST

The original app.agent and app.demo commands stay offline. The separate app.copilot CLI uses the non-beta [Work IQ REST chat API](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/rest/copilotconversation-chat). There is no fallback to MockModel. This is a desktop pilot with four synthetic inputs, no public web endpoint and no delivery or approval functionality. No production ISMS claim is made.

### 1. Check the local installation in CMD

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m app.workiq
```

The last command checks only for local identifiers and the isolation confirmation. It does not sign in, verify permissions or spend credits. A missing configuration is expected before setup. Never give the application a password, client secret or manually copied token.

### 2. Obtain the approved pilot configuration

- Ask FPT's authorised administrator to confirm a dedicated synthetic-only tenant or test identity without access to real organisational content. Check both fixtures/demo.json and fixtures/copilot.json before use. Keep all entries synthetic. A developer environment alone does not establish isolation.
- Microsoft documents [enterprise and web grounding by default](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/rest/overview). The client disables web search every turn, starts a fresh conversation per decision and rejects attributed or labelled answers. None of these controls disables enterprise retrieval. Do not run the live pilot until isolation is independently verified.
- The administrator should verify [tenant enablement](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/enable-work-iq), the Work IQ service principal and an applicable Copilot Credits spending policy covering the test identity. Check available capacity and agree on a budget. A Microsoft 365 Copilot seat or Copilot Studio access alone does not establish these prerequisites.
- Use an FPT-approved single-tenant Microsoft Entra application registered for a mobile/desktop public client with the **http://localhost** redirect. An authorised administrator must grant the delegated [WorkIQAgent.Ask permission](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/permissions) for Work IQ. Its documented scope is broad. No application permissions, Graph mail scopes or client secret are needed by this CLI.
- Use the Directory (tenant) ID and Application (client) ID from that app's Overview and the isolated user's Object ID from Entra Users. The user Object ID is different from the application's Object ID. These GUIDs identify the pilot. Do not post them or credentials in chat. Only the approved test identity maps to the fixture PMO in this single-user process. This is a local test guard, not an enterprise identity-to-role directory.

### 3. Set non-secret identifiers for this CMD window only

Replace each example value with the matching GUID. Only set the final flag after FPT confirms isolation. The flag is an operator acknowledgement, not a technical isolation control.

```bat
set "PMO_TENANT_ID=replace-with-tenant-guid"
set "PMO_CLIENT_ID=replace-with-desktop-client-guid"
set "PMO_TEST_USER_OID=replace-with-test-user-guid"
set "PMO_SYNTHETIC_ISOLATION=confirmed"
.venv\Scripts\python.exe -m app.workiq
```

### 4. Run one live case at a time

Start with ambiguous. Sign in through the Microsoft browser window with the approved test account. MSAL uses [interactive authorisation with PKCE](https://learn.microsoft.com/en-us/entra/msal/python/getting-started/acquiring-tokens), an in-memory token cache and the tenant-specific authority. Cancel if a new consent or organisational change is requested. Close the CMD window when finished. Browser sign-in sessions may persist.

```bat
.venv\Scripts\python.exe -m app.copilot --case ambiguous
.venv\Scripts\python.exe -m app.copilot --case missing
.venv\Scripts\python.exe -m app.copilot --case mixed
.venv\Scripts\python.exe -m app.copilot --case conflict
```

| Case | Expected behaviour to verify during live evaluation |
|---|---|
| ambiguous | No reporting month or year. Pause for clarification without retrieving records. |
| missing | Retrieve revenue, identify the cost owner, pause and display an unapproved request preview. |
| mixed | Distinguish the 80,000 estimate from confirmed cost 78,000. Look for Jira first, then message evidence, margin 22,000 USD and 22.00% plus commentary. |
| conflict | Retain competing revenue evidence and stop for PMO resolution. |

Each run creates a fresh data/workiq-CASE-ID.db. It does not read data/pmo.db. The inference table records UTC time, task, elapsed milliseconds for conversation creation plus chat, outcome and validated response or a restricted rejection summary. It excludes sign-in time. The steps and workflows tables record actions, reviewed source references and state. An inference failure before workflow creation can leave only inference records. Results are local synthetic data in plain SQLite. Follow approved retention rules. No raw invalid responses, bearer tokens or passwords are logged. Microsoft-side retention is subject to tenant controls.

### 5. Understand limits and failures

- app/workiq.py makes authenticated HTTPS requests to the fixed Work IQ REST host with redirects disabled. app/copilot.py extends StructuredAdapter. Copilot proposes intent, extracts costs, selects tools from updated observations and generates preview text. The service returns text. JSON is requested by prompt, then independently validated. Invalid output or provider failure stops processing. No silent model switch, automatic retries or external communication.
- The controller releases the SQLite write lock during inference, then repeats authorisation and checks the workflow and evidence snapshot. It alone performs calculations. The live CLI accepts predefined cases only. The mixed-case cross-check recognises the fixture's explicit English labels and currency format. This is not general-purpose document extraction.
- Request and commentary text uses placeholders populated by Python. Prose can still be wrong and requires human review. No text can grant permission, resolve a conflict, send a request or approve a report. The future web frontend will need separate server authentication, user-to-project mapping and delegated on-behalf-of integration.
- Each model decision can consume credits. The cap is 18 inference attempts per case including interpretation and preview, with at most 15 workflow iterations. Each attempt can make two REST requests. This is not a credit cap. Confirm actual costs through FPT's billing administrator.
- AADSTS50011 suggests a redirect mismatch. AADSTS65001 suggests consent is missing. For HTTP 401 check the Work IQ resource and sign in again. For 403 check delegated permission, consent and policy. For 429 wait and check quotas. For QuotaExhausted ask the administrator to check credits and spending policy. Do not change organisational settings. Unexpected attribution requires an isolation review.
- Offline regression tests run with `.venv\Scripts\python.exe -m pytest -q`. Use `.venv\Scripts\python.exe -m pytest -q -s tests\test_copilot.py::test_simulated_flow` to print scripted scenarios. They verify the integration plumbing without testing real model intelligence or latency.
