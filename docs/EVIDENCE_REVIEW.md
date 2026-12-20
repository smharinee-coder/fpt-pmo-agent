# Milestone 16 · Evidence review

See the [v18 guide](V18.md) for current navigation, launch steps and screenshots. Earlier examples retain historical labels.

These are illustrative prototype assumptions for synthetic data. FPT has not approved them as financial policy. The assistant uses deterministic rules. No live Microsoft or language model inference is involved.

## Start and repeat

In Windows Command Prompt, use the existing project environment. For a fresh install, first follow [the environment setup](WORKSPACE_UI.md#launch-and-reset).

```bat
cd /d "%USERPROFILE%\Downloads\FPT PMO Agent"
.venv\Scripts\python.exe -c "from app.dashboard import create_app,ROOT; import uvicorn; uvicorn.run(create_app(ROOT/'data'/'milestone16'),host='127.0.0.1',port=8016)"
```

Open [the isolated preview](http://127.0.0.1:8016/) in Chrome or Edge. Use Ctrl+C to stop a foreground server. Windows OCR is optional and needs the separate OCR dependencies and `set PMO_OCR=windows` before launch. For an offline walkthrough open [the HTML file](../demo/FPT_PMO_Final_Prototype.html) directly. Choose **Reset demo** and confirm to rehearse again. Reset affects all periods within that run.

## Demonstration

1. Select November 2026 and Project Gamma in Information register → Margin. Compare Jira GAM-407 at USD 110,000 with close.csv!E6 at USD 120,000. [The assistant abstains](screenshots/m16-abstention.png). Leave the conflict open.
2. Ask **Can you ask Finance to clarify?** Choose **Draft request**, review, approve and separately confirm **Simulate delivery**. Process **Finance clarification** in the simulated inbox.
3. Ask **Which figure should I use?** [The recommendation](screenshots/m16-recommended.png) points to MAIL-312, gamma-approval.csv!E2 and the matching close record. The sign-off covers change order CO-17. **Show me the original Jira value** retrieves the competing amount. **What if I use the other figure?** compares conditional project margins of 1.82% and 10.00%. The official conflict remains open.
4. Choose **Accept recommendation**, review or edit the reason, then **Record decision**. Alternatively select the competing value and supply your own reason. Inspect Audit History. A different choice can change the resulting margin. No source is overwritten.
5. In Beta, request actual cost and process the confirmed reply. Ask **Is this confirmed or estimated?** The USD 70,000 estimate is excluded. TEAMS-211 confirms USD 68,000. With the recommended Gamma selection the portfolio reaches 6/6 and 16.00%. Report review and final approval remain separate.
6. In Earned Value Management, request Gamma’s missing inputs together. The partial reply leaves collection open. Complete the delegated bundle. TEAMS-612#2 supports USD 520,000 against GAM-AC-455 at USD 455,000. Record the PMO decision, then collect Beta’s earned value. With the supported choice the portfolio reaches 12/12, SPI 0.915 and CPI 0.908.

## How advice is produced

- The existing workflow checks viewer access, project, field, reporting period, currency, template, source kind and owner. Only validated candidates in an open conflict enter the review. An estimate cannot supply a confirmed actual. No amount, date or margin is ranked as intrinsically better.
- The default policy requires a confirmed message from an answered request with intact approval, matched request and version, matching current routing, and a matching document outside that reply. Revenue also requires agreeing attached sign-off. Valid delegation is allowed. The route includes its assessment date. The reporting period determines applicability. Receipt must follow or coincide with approval. Fixtures do not establish independent legal effective dates or signature timestamps. Receipt is a simulation timestamp.
- Configure the immutable `Policy` in `app/recommendation.py` for supporting source types, delegation and the revenue attachment requirement. Source and access validation always apply. Rebuild the standalone demo after changes.
- Conflicting authorised replies, absent corroboration or an unsupported proposal withhold advice. Documents, attachments and message text never become tool commands. The parser handles fixed confirmation wording and packaged CSVs. It cannot establish the authenticity of arbitrary documents or understand every negation.
- The model contract proposes only a reference and an allowed reason code. The backend independently checks support and derives the value and explanation from the validated records. The optional structured adapter receives limited candidate facts. Microsoft Work IQ remains separate and disabled by default.
- The existing state and workspace responses expose `summary.projects[project].advice[field]` with a typed conflict ID, scope, currency, candidates, recommendation, references, method, uncertainties, receipt time, conditional project scenarios and review fingerprint. The UI sends `review_id` with the existing resolve command. The backend verifies revision, current evidence, fingerprint, workflow state, eligible selection and reason under the existing transaction. Legacy direct decisions may omit the fingerprint and are recorded without a review acknowledgement.
- The dated resolve event keeps the reviewed advice, candidates, actor, chosen reference, reason and disposition. An abstention means the assistant withheld advice when the PMO decided. Leaving a card open makes no decision and creates no read-tracking event.
- Standalone mode embeds Python-generated advice for the packaged fixture transitions. The browser checks the selected reply and candidate identifiers, simulates decisions and audit in tab storage, and recalculates official totals after decisions. It cannot enforce server permissions, validate arbitrary imports or protect browser storage against tampering. OCR and live connections are unavailable. Use a fresh tab or reset after upgrading.

## Files changed for this milestone

| Area | Files |
| --- | --- |
| Rules, structured proposal, state and transaction | `app/recommendation.py`, `app/planner.py`, `app/dashboard.py`, `app/collection.py` |
| Review cards, help, messages and actions | `app/web/collection.js`, `app/web/base.js`, `app/web/dialogue.js`, `app/web/app.js`, `app/web/app.css` |
| Browser simulation and build | `standalone.js`, `build_demo.py`, `demo/FPT_PMO_Final_Prototype.html`, `verify_final.py` |
| Tests | `tests/test_recommendation.py`, `tests/test_evidence_ui.py` |
| Documentation | `README.md`, `docs/EVIDENCE_REVIEW.md`, `docs/screenshots/m16-abstention.png`, `docs/screenshots/m16-recommended.png` |

Run `.venv\Scripts\python.exe -B build_demo.py` to rebuild the direct file. Run `.venv\Scripts\python.exe -m pytest -q --tb=short` for regressions. Set `PMO_EVIDENCE_CAPTURES=1` to refresh the two served browser captures. Browser checks require Playwright and Chrome or Edge.
