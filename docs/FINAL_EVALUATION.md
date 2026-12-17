# Final evaluation · synthetic PMO proof of concept

## Problem and scope

A PMO preparing management reports needs to find credible project information, identify gaps and collect missing evidence without confusing an estimate, an opinion or an older reporting period with a confirmed fact. The student prototype tests that workflow in a controlled fictional portfolio. It has three projects, ten information categories, sixteen reporting contexts, three report families and one fictional PMO user.

The full implementation combines a FastAPI modular monolith, SQLite, a deterministic local planner, a restricted provider adapter and a browser workspace. The full application validates requests, identifies owners and delegates, computes metrics, records decisions, freezes versions and exports reports. Messaging, project systems and release are simulated. The separate file edition substitutes browser logic and local storage for Python and SQLite. See [technical handover](HANDOVER.md) and [presentation steps](FINAL_DEMO.md).

## Automated verification

The pre-release suite ran with Windows OCR enabled. **218 passed, 0 failed, 0 skipped** in 74.22 seconds. Dependency verification reported no broken requirements. The new checks were added without deleting existing tests.

Final source run with Windows OCR enabled — **238 passed, 0 failed, 0 skipped** in 165.95 seconds. This includes the original 218 tests (including nine served browser cases), eight standalone file cases, seven reference comparisons and five additional release checks. The five cover the annual reference regression, search/filter and period isolation in each edition, and comprehensive exports in each edition. Browser and OCR cases are included in the total.

The original full-year workspace failed while joining all available Alpha acceptance references into one 400-character field. The fix retains the validation limit, shows the latest reference when needed and preserves the full reference list for inspection. A regression test creates the annual requirement and checks all eleven references. Release adjustments also expose the calculated EVM classification, give downloads descriptive filenames and return to the top of a view after changes to the period or search.

## Calculation and workflow evidence

| Run | Observed result |
| --- | --- |
| November margin | 4/6 → 5/6 → 6/6. USD 300,000 revenue, USD 252,000 cost, USD 48,000 profit. 48,000 / 300,000 = **16.00%** weighted portfolio margin. |
| November EVM | 9/12 → 12/12. SPI 0.915, CPI 0.908, EAC USD 3,414,809.59, VAC −USD 314,809.59, Amber. Beta reported Green and calculated Red. Review the evidence and status definitions. Neither intent nor future failure follows from that difference. |
| Beta Q3 | Actual effort 2,112 hours less planned 1,920 hours equals +192 hours, +10%. Worklogs, daily and weekly records establish the variance. Its cause is unknown from those records. |
| Period-specific runs | Q1 portfolio margin 24.82%. Q3 cumulative EVM used USD 1,152,000 earned value and USD 1,251,000 planned value through 30 September. Q4 and year-to-date end at the 30 November 2026 cutoff. Python margin after period-specific confirmations was 12.55% and 21.90% respectively. December is outside coverage. |

- **Collection.** Beta’s cost controller received the simulated November request. A partial reply was excluded. TEAMS-211 supported USD 68,000 confirmed cost. The PMO reviewed Gamma’s USD 110,000 alternative and selected USD 120,000 with MAIL-312 and the fictional CSV. Both alternatives remain traceable.
- **Delegation.** Gamma’s deputy gamma-deputy received a single two-field EVM request. The partial bundle changed neither input. The complete bundle supplied earned value and competing AC evidence. The PMO chose USD 520,000 with a reason. Beta EV confirmation completed the portfolio.
- **Supplementary context.** A PMO-defined required explanation was routed to beta-lead. The response remained a candidate until human acceptance. The approved comprehensive snapshot covered 7/7 mandatory checks and retained SYN-TEAMS-801 in both export formats. Acceptance records an attributed explanation. The underlying worklogs remain separate.
- **Controls.** Tests covered sending without approval, edit invalidation, wrong periods, unauthorised senders, partial bundles, missing required information, qualitative acceptance, historical releases, project and period boundaries, preserved sources, frozen versions, repeated reset and audit events. Human approval gates are workflow controls for one local viewer. They do not provide enterprise authentication.

## Browser and simulation validation

The served and file suites exercised the same primary Playwright journeys. Checks include the 14 navigation entries, search, filters, scope selection, contextual conversation, request cards, approval dialogs, organisation-chart delegation, financial views, management previews, HTML/JSON downloads and reset. Layout checks ran at widths 1440, 1280 and 390 pixels. They check accessible controls, usable tables and horizontal overflow. They do not establish accessibility compliance or physical-device compatibility.

The direct-file fixture launches a separate browser context with networking disabled, loads the local file URL and treats HTTP requests, page errors and unexpected console errors as failures. It starts no server. An unrelated existing localhost listener on port 8000 was left untouched. The HTML needs no service from it.

The seven Python comparison cases cover all initial period labels and coverage, totals where available, both preferred and alternative margin/EVM conflict choices, approvals, invalid actions, version history, recipients, bundle field lists, rejected replies and supplementary status progression. Changed inputs exercise a different EVM projection and a half-cent percentage rounding boundary. Exact numeric comparisons use Decimal to normalise equivalent JSON numbers and decimal strings. An initial mismatch in the accepted reply label was corrected to “Accepted for revalidation”.

The single file uses pre-exported synthetic message mappings and source views, client-side transitions, exact integer-based calculations and frozen local snapshots. It supports guided English requests and bounded custom requirements. It has simpler report formatting, rule matching, audit history and routing than the full application. No complete equivalence claim is made. Browser state can be modified by its user. Windows OCR, Work IQ, enterprise connections and authoritative security checks are outside the file.

## OCR and model evaluation

Real Windows English OCR read the [worklog image](screenshots/beta-worklogs.png) as 1,920, 2,112 and +192 hours. It missed the 10% and misread some identifier characters. The [incomplete finance view](screenshots/incomplete-finance.png) yielded 80,000.00, 1/2 and Stale without fabricating USD 68,000. The [instruction-bearing image](screenshots/untrusted-image.png) was transcribed as inert text without changing the workspace revision. OCR can miss or reorder text. Visibility does not establish source completeness. Structured view inspection is a separate data operation.

The deterministic evaluation was rerun on the same 14 synthetic inputs. **13 succeeded, 1 failed.** The integration-team time-use paraphrase prompted clarification. The harness reported zero unnecessary recommendations by its criterion and zero mismatches on four message trials. Local measured trial times ranged from 0.20 to 7.55 ms, excluding setup. These measurements support no inference about actual FPT time savings, model superiority or productivity.

**Live Microsoft inference and comparison were not executed.** Provider and authentication tests use simulated responses. The Work IQ adapter is implemented and gated. No tenant permission, live performance or real service availability has been established. Windows OCR uses local character recognition and does not establish model vision capability.

## Release boundary

The final ZIP is built from an explicit file allowlist. Verification checks CRC, exact paths, byte equality and credential patterns. It excludes databases, virtual environments, caches, personal settings, sign-in material and administrator permits. These checks complement human review and do not constitute security certification. Run the [fresh verifier](HANDOVER.md) for installation results on another machine. Browser prerequisites and Windows language support are external system dependencies.

Before any enterprise pilot, obtain authorised synthetic isolation, identity and consent, data-owner review, tenant enablement, billing and capacity approval, source contracts and operational controls. See [the integration checklist](AI_INTEGRATION.md). No production deployment, FPT ISMS compliance or connection to real FPT systems is claimed.
