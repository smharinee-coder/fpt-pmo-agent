# Final evaluation | November 2026 margin demonstration

**Result** The starting suite passed 100 tests. The final suite passed all 102 tests, including two real Chrome browser tests against loopback FastAPI. The original tests remain in place. The new checks cover recovery over two consecutive browser demonstrations and recalculation from different synthetic records. This measures functional behaviour with a deterministic mock. No live AI model or external enterprise service was evaluated.

| Exercise | Observed result | Repeat with |
|---|---|---|
| Start the portfolio | Alpha uses confirmed CSV evidence with no outreach. Beta lacks confirmed cost. Gamma revenue conflicts. Four fields resolved and no portfolio total. | tests/test_portfolio.py |
| Reject, revise or resend | Rejection stops delivery. Editing invalidates approval. A new version needs a fresh decision. Duplicate and premature sends are refused. | tests/test_dashboard.py and tests/test_portfolio.py |
| Process invalid Beta replies | Wrong period, unauthorised sender and partial confirmation each leave readiness at 4/6. The authorised November response supplies USD 68,000 actual cost, excluding the 70,000 estimate. Readiness becomes 5/6. | tests/test_browser.py |
| Confirm Gamma | Finance evidence and attachment leave the discrepancy open at 5/6. The PMO decision selecting MAIL-312 brings readiness to 6/6. Jira remains available as an alternative. | tests/test_browser.py and tests/test_portfolio.py |
| Approve and release | Incomplete review does not enable approval. Wrong version, unreviewed report, revoked access, changed evidence and premature release are blocked. Final review and approval persist across refresh. HTML and JSON download with 16.00%. | tests/test_reports.py and tests/test_browser.py |
| Change the inputs | In a temporary run the Beta cost becomes USD 65,000 with reference TEAMS-ALT and the PMO selects Gamma's USD 110,000 Jira record. The API returns 14.14%. The JSON export preserves TEAMS-ALT and USD 41,000 profit on USD 290,000 revenue. | tests/test_dashboard.py |
| Repeat the presentation | Two complete browser cycles reached approval. Cancel reset retained 6/6. Confirm reset returned to 4/6 and cleared the visible conversation each time. No database editing was required. | tests/test_browser.py |

## Acceptance figures

| Scope | Revenue USD | Actual cost USD | Profit USD | Margin |
|---|---:|---:|---:|---:|
| Alpha | 100,000 | 76,000 | 24,000 | 24.00% |
| Beta | 80,000 | 68,000 | 12,000 | 15.00% |
| Gamma | 120,000 | 108,000 | 12,000 | 10.00% |
| Portfolio | 300,000 | 252,000 | 48,000 | 16.00% |

## Presentation fixes

Finance confirmation now directs the presenter to resolve the conflict rather than draft a duplicate request. Both Inbox and Requests retain the selected scope when opening the conflict. The two browser cycles exercise one route each. Excluded replies remain visible without being labelled validated evidence. The senior portfolio shortcut names its scope. The report preview explains when a historical version can no longer be approved. The assistant shows the latest portfolio report status and chat selection context.

Results are for the packaged fixtures, defined English patterns and a single local PMO. Browser automation scripts decisions through the same buttons as the presenter. It does not validate actual human authorisation, regulatory compliance, production reliability or genuine language understanding.
