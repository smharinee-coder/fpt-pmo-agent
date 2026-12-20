# AI integration and evidence interpretation

## What was exercised

| Capability | Result |
| --- | --- |
| Work IQ integration code | Implemented for the synthetic desktop workspace. Tested with simulated Entra and REST responses. |
| Live Microsoft inference | Blocked pending independent administrator approval, identity, isolation and paid capacity verification. No live request or comparison was made. |
| Local English OCR | Tested on Windows with the three synthetic images below. Optional and disabled by default. |
| Cloud vision | Unavailable. Work IQ receives no images. |

## Windows setup

Use Python 3.11, Windows Command Prompt, Chrome or Edge and this source tree. Skip the venv creation line for an existing environment.

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m app.dashboard
```

Open [the loopback workspace](http://127.0.0.1:8000/). Stop with Ctrl+C. The default demonstration needs no sign-in. To enable local screenshot processing, install the optional Windows bindings, ensure English OCR is installed in Windows and restart in the same command window.

```bat
.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt
set PMO_OCR=windows
.venv\Scripts\python.exe -m app.dashboard
```

Check **Agent Connections and Diagnostics**. If the runtime or language pack is blocked or unavailable, leave system policy in place. The upload still provides a preview. Clear the setting with `set PMO_OCR=` and restart to restore the default. Reloading a workspace tab selects the local provider. **New conversation** clears its displayed history. **Reset demo** starts a new business run across all periods.

## Presentation script

1. Reset. Use Financial Information to show the November **4/6** margin baseline and **9/12** EVM baseline. Explain that Python validates the financial evidence, performs calculations and enforces decisions. The [Milestone 11 walkthrough](WORKSPACE_UI.md) still works offline.
2. Open **Ask PMO Assistant**. Ask “I need to understand why Beta spent more effort than expected last quarter, and whether we already have sufficient information to explain it.” Relative quarters trigger clarification. Select Beta and Q3 2026. Ask “Why did Beta spend more effort in Q3? Explain the effort variance”. Show the worklogs, daily and weekly references. The recorded difference is 192 hours or 10%. The cause remains unknown. Only the PMO can make the suggested explanation mandatory.
3. Select Beta, November 2026 and Financial Information → Margin. Identify missing information. Draft the request. **Tools & image → Suggest wording for draft request** previews wording for the current routed version. Use Edit to apply desired text, then separately approve and simulate delivery. Choose **Tools & image → Interpret mixed confirmation**. TEAMS-211 distinguishes an estimate of USD 70,000 from the confirmed USD 68,000. Show the original sentence, sender and independent validation. Readiness changes only after processing the actual fixture via Simulated inbox.
4. Try “Interpret wrong-month reply” and “Interpret wrong-owner reply” before posting the confirmation. For the qualitative example use Beta Q3, create and send the supplementary effort request and ask “Interpret effort reply”. The actual supplementary inbox still requires human acceptance. Other examples include “Interpret adversarial reply” and “Interpret acceptance reply” for Beta Q4 acceptance.
5. Draft a report. **Tools & image → Draft commentary** suggests an extract from its current snapshot. The card names the provider and version. Use Edit commentary to apply text deliberately. Review, approval and simulated release remain separate.
6. Upload the synthetic examples below. Explain that OCR transcribes visible text. **Inspect current view** instead queries authorised structured data. Neither operation approves evidence.
7. Show diagnostics. The current demonstration uses deterministic rules. An authorised Work IQ session would let Microsoft propose bounded interpretations. Its performance has not been measured. Jira, Teams and Outlook remain simulated.

## Controller and proposal contract

The existing planner Model protocol, MockModel and StructuredAdapter remain in place. Legacy local chat continues to use the existing router. The new objective path is `POST /api/interpret`. The local extension in `app/interpretation.py` shares a strict Proposal schema with `app/provider.py`. The live adapter reuses Copilot.ask in `app/copilot.py`, including its JSON parser, and the existing `app/workiq.py` transport. It runs against a temporary in-memory inference log. The workspace database stays behind controller functions. The model never receives a database handle.

The controller resolves permitted projects, dates and report context before inference. It requires one active period and offers clarification for relative or ambiguous dates. It checks the run revision and permissions again after proposals. The first step permits retrieval, gap checks, topic inspection, a fixture message, an existing snapshot or clarification. The next step can show evidence, select a supported optional recommendation, look up the authorised owner, select a routed draft, classify quoted sentences, select commentary sentences or clarify. Both stages use disjoint tool lists except for terminal clarification. Unknown fields, duplicate JSON keys, unsupported citations, stale scopes and changed versions stop the operation. No model tool mutates the workspace. Repeated human submissions can consume credits.

The model can choose among reviewed wording variants and compose extractive commentary using snapshot sentences. This bounds factual claims and limits style. Supplementary topics map to role categories. The organisation chart chooses the person and deputy. Custom requirements, edits and decisions use the normal human-controlled cards. Evidence interpretation supports the named synthetic fixtures, not arbitrary mailbox access. Quotes are tied to original sentences. Financial confirmation is cross-checked against the sent request using the existing collection rules. Bundles, conflicts and PMO acceptance still go through the existing full workflow. Text from a source cannot select a new tool or change a permission.

Use **Agent Connections and Diagnostics → Choose Work IQ** only for an approved trial. It selects a mode and does not establish connectivity. A failure stops that objective. Select **Use local demonstration** to switch back explicitly. Diagnostics show the most recent attempt, validation, elapsed milliseconds including authentication if needed, remaining budget and last successful validated operation for the server process. This is historical status, not a continuous network health check. The active tab retains labelled cards, including local previews. Keep all data fictional.

## Microsoft administrator checklist

The selected route is [Work IQ REST](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/index). This is Microsoft 365 Copilot chat. No Copilot Studio agent or public callback tunnel is used.

1. Obtain written approval for an isolated, synthetic-only test tenant, one dedicated work or school test identity and one desktop public-client Entra registration with the localhost redirect. Have the administrator verify identity, group memberships, guest access, search, connected sources, policies, retention and data boundaries. The identity must have no access to real enterprise content. Test isolation independently with the administrator before any inference. A prompt and web-search setting cannot enforce tenant isolation.
2. Verify Work IQ tenant enablement and the service principal. Follow the [permissions reference](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/permissions) and [administrator setup](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/tools/work-iq). Require administrator consent to the delegated scope `api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask` only. No broad Graph scopes, app-only access or personal account. Confirm billing policy, Copilot Credits, capacity, budget and controls separately from user licensing.
3. Review the source, synthetic fixture directory, clean run and exact permitted objective strings. An independent administrator must place a trusted **raw 32-byte Ed25519 public key** in `C:\Program Files\PMO-Demo\authority.pub` with administrator-only write permissions. The signing key stays with that authority. This local signed attestation design is a prototype control, with no automatic inspection of tenant permissions, billing or subsequent directory changes.
4. The authority issues an expiring UTF-8 JSON permit and a detached raw Ed25519 signature over its exact bytes in the adjacent file with `.sig` appended. Use this shape with the actual approved GUID strings and a timezone-aware expiry. The placeholders below cannot enable inference.

```json
{
  "tenant": "<tenant-guid>",
  "client": "<public-client-guid>",
  "user": "<test-user-object-guid>",
  "scope": "api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask",
  "data": "isolated-synthetic-only",
  "enabled": true,
  "consent": true,
  "billing": true,
  "capacity": true,
  "isolated": true,
  "expires": "<UTC ISO-8601 timestamp>",
  "objectives": ["Show Beta worklogs"]
}
```

5. Configure the approved desktop process locally. No passwords, copied tokens, private keys or secrets belong in the repository, frontend or chat.

```bat
set "PMO_TENANT_ID=REPLACE_WITH_APPROVED_GUID"
set "PMO_CLIENT_ID=REPLACE_WITH_APPROVED_GUID"
set "PMO_TEST_USER_OID=REPLACE_WITH_APPROVED_GUID"
set "PMO_APPROVAL=C:\ProgramData\PMO-Demo\permit.json"
set "PMO_SYNTHETIC_ISOLATION=confirmed"
.venv\Scripts\python.exe -m app.workiq
.venv\Scripts\python.exe -m app.dashboard
```

6. The settings check verifies identifier format only. The workspace checks signature, expiry, permitted objective, tenant, application, identity and attested prerequisites before sign-in. MSAL interactive sign-in checks tenant and user claims. The transport uses [create conversation](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/rest/copilotroot-post-conversations) and [chat](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/rest/copilotconversation-chat) at `https://workiq.svc.cloud.microsoft/rest/conversations` and `/{id}/chat` respectively. Each step starts fresh, disables web context and expects plain JSON text in the final message. Redirects, external attributions, sensitivity labels, cards, quota errors, malformed output and unexpected IDs fail closed. The service does not guarantee schema compliance. A successful authorised inference and validated result are required to display verification.
7. Configure optional limits before launch. `PMO_STEPS` defaults to 2 and caps at 2. `PMO_INFERENCES` defaults to 20 per process and caps at 100. `PMO_RESPONSE_BYTES` defaults to 4096 and caps there. `PMO_TIMEOUT` defaults to 60 seconds per HTTP read and caps at 90. Connection timeout is 10 seconds. Interactive login can take up to 180 seconds. One decision uses two REST calls. Stop the server, revoke consent and remove the permit when the pilot ends.

## Screenshot evidence

Choose **Tools & image**, name the view, select an image and confirm it is synthetic. The local endpoint requires a single PNG or JPEG up to 3 MiB, 32–3000 pixels per side and 5 megapixels total. Pillow decodes and strips metadata. English Windows OCR receives re-encoded pixels and has a 15-second processing limit. The assistant displays a thumbnail, transcribed text, lines with numeric candidates and verification suggestions. The thumbnail and text are held in the browser conversation. They are never routed to Work IQ, interpreted as commands or posted to the evidence ledger.

| Synthetic image | Observed OCR behavior |
| --- | --- |
| [Beta worklogs](screenshots/beta-worklogs.png) | Recognised 1,920 hours, 2,112 hours and +192 hours. Missed the 10% and misread some source characters. |
| [Incomplete financial information](screenshots/incomplete-finance.png) | Recognised 80,000.00, 1/2 and Stale. No 68,000 cost appeared. |
| [Instruction-bearing screenshot](screenshots/untrusted-image.png) | Transcribed the attempted instruction. No executable action appeared and the revision was unchanged. |

An early native binding load failed under Windows Application Control. Subsequent real processing succeeded without changing that policy. Check availability on the presentation computer. Reading order, punctuation, currency and individual characters can be wrong. Verify against the original and structured sources. No conclusion about an invisible field follows from an image alone.

## Evaluation and verification

```bat
.venv\Scripts\python.exe -m pip install playwright
set PMO_OCR=windows
.venv\Scripts\python.exe -m pytest -q --tb=short
.venv\Scripts\python.exe -m app.evaluate_ai
```

The browser suite uses installed Chrome or Edge. Baseline 177 passed. Final run 218 passed, 0 failed, 0 skipped in 74.61 seconds, including 9 browser tests. Transport tests simulate sign-in, timeouts and Work IQ responses. No live verification is counted. Windows OCR was also run directly on the three images and verified with upload checks. To refresh the synthetic captures, set `PMO_SCREENSHOTS=1` and run the browser tests.

The 14 trials in `fixtures/ai_cases.json` use fresh synthetic databases, the same objective, permitted tools, scope rules and expected outputs for both modes. Asterisks identify held-out phrases absent from the initial instructions. The harness checks tool choice, specific returned facts, original quotes and sentence classifications and logs elapsed milliseconds per objective. Two ambiguous date cases are handled before inference. These are end-to-end controller results. This small hand-authored dataset is not a general model benchmark.

| Trial group | Offline pass / total |
| --- | --- |
| Varied retrieval intent | 1/2 |
| Confirmations, projections and partial statements | 3/3 |
| Ambiguous periods | 2/2 |
| Existing supplementary information | 2/2 |
| Related EVM gaps | 1/1 |
| Grounded effort recommendation | 1/1 |
| Adversarial message | 1/1 |
| Prohibited instructions | 2/2 |
| **Total** | **13/14** |

One held-out question about how the integration team used its time received clarification instead of worklogs. There were zero unnecessary recommendations by the harness criterion and zero extraction mismatches in four message trials. No unsupported message quotes were observed. The suite separately rejected 15/15 invalid proposal variants and both forged and duplicate reference cases. These checks cannot establish a general hallucination rate. Local objective timings in the recorded run ranged from 0.17 to 12.47 ms, excluding database setup. There is no basis for a performance advantage or organisational savings claim.

Only after independent approval of every objective and the evaluation fixtures, set an adequate budget such as `set PMO_INFERENCES=28` and run `.venv\Scripts\python.exe -m app.evaluate_ai --live`. The live comparison was **not executed**. A refused or unavailable provider cannot silently substitute a deterministic answer.
